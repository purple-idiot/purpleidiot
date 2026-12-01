import json
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Callable, Mapping, Optional, Tuple

from ..exceptions import (
    AgentProtocolError,
    AgentStepLimitError,
    AgentToolError,
)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    handler: Callable[..., Any]
    required_arguments: Tuple[str, ...] = ()

    def __post_init__(self):
        if not self.name or not self.name.strip():
            raise ValueError("tool name must not be empty")
        if not self.description or not self.description.strip():
            raise ValueError("tool description must not be empty")
        if not callable(self.handler):
            raise TypeError("tool handler must be callable")
        object.__setattr__(self, "required_arguments", tuple(self.required_arguments))

    def invoke(self, arguments: Mapping[str, Any]):
        if not isinstance(arguments, Mapping):
            raise AgentProtocolError("tool arguments must be a JSON object")
        missing = set(self.required_arguments).difference(arguments)
        if missing:
            raise AgentProtocolError(
                "missing required tool arguments: " + ", ".join(sorted(missing))
            )
        try:
            return self.handler(**dict(arguments))
        except Exception as exc:
            raise AgentToolError(f"tool '{self.name}' failed") from exc


class ToolRegistry:
    def __init__(self):
        self._tools = {}

    def register(self, tool: Tool):
        if not isinstance(tool, Tool):
            raise TypeError("tool must be a Tool instance")
        if tool.name in self._tools:
            raise ValueError(f"tool '{tool.name}' is already registered")
        self._tools[tool.name] = tool
        return tool

    def get(self, name: str):
        try:
            return self._tools[name]
        except KeyError as exc:
            raise AgentProtocolError(f"agent requested unknown tool '{name}'") from exc

    def describe(self):
        return tuple(
            {
                "name": tool.name,
                "description": tool.description,
                "required_arguments": tool.required_arguments,
            }
            for tool in self._tools.values()
        )


@dataclass(frozen=True)
class AgentStep:
    tool_name: str
    arguments: Mapping[str, Any]
    result: Any

    def __post_init__(self):
        object.__setattr__(self, "arguments", MappingProxyType(dict(self.arguments)))


@dataclass(frozen=True)
class AgentResult:
    output: str
    steps: Tuple[AgentStep, ...]
    provider: str
    model: Optional[str] = None


class Agent:
    def __init__(
        self,
        name: str,
        ai_service,
        *,
        tools=(),
        max_steps=5,
        instructions="Complete the user's task accurately. Use registered tools when needed.",
    ):
        if not name or not name.strip():
            raise ValueError("agent name must not be empty")
        if max_steps < 1:
            raise ValueError("max_steps must be positive")
        self.name = name
        self.ai = ai_service
        self.max_steps = max_steps
        self.instructions = instructions
        self.tools = ToolRegistry()
        for tool in tools:
            self.tools.register(tool)

    def register_tool(self, tool: Tool):
        return self.tools.register(tool)

    def run(self, task: str) -> AgentResult:
        if not task or not task.strip():
            raise ValueError("agent task must not be empty")
        history = []
        last_response = None
        for step_number in range(1, self.max_steps + 1):
            prompt = self._build_prompt(task, history)
            last_response = self.ai.generate_text(
                prompt,
                system_prompt=self.instructions,
                temperature=0.0,
                metadata={"agent": self.name, "step": step_number},
            )
            decision = self._parse_decision(last_response.text)
            decision_type = decision.get("type")
            if decision_type == "final":
                output = decision.get("output")
                if not isinstance(output, str) or not output.strip():
                    raise AgentProtocolError("final decision requires a non-empty output")
                return AgentResult(
                    output=output,
                    steps=tuple(history),
                    provider=last_response.provider,
                    model=last_response.model,
                )
            if decision_type != "tool_call":
                raise AgentProtocolError("decision type must be 'tool_call' or 'final'")
            tool_name = decision.get("tool")
            arguments = decision.get("arguments", {})
            if not isinstance(tool_name, str) or not tool_name:
                raise AgentProtocolError("tool_call requires a tool name")
            tool = self.tools.get(tool_name)
            result = tool.invoke(arguments)
            history.append(AgentStep(tool_name, arguments, result))
        raise AgentStepLimitError(
            f"agent '{self.name}' reached its {self.max_steps}-step execution limit"
        )

    def _build_prompt(self, task, history):
        history_payload = [
            {
                "tool": step.tool_name,
                "arguments": dict(step.arguments),
                "result": step.result,
            }
            for step in history
        ]
        return (
            f"Task:\n{task}\n\n"
            f"Available tools:\n{json.dumps(self.tools.describe(), default=str)}\n\n"
            f"Previous tool executions:\n{json.dumps(history_payload, default=str)}\n\n"
            "Return exactly one JSON object. For a tool call use "
            '{"type":"tool_call","tool":"tool_name","arguments":{}}. '
            'When the task is complete use {"type":"final","output":"result"}.'
        )

    @staticmethod
    def _parse_decision(text):
        try:
            decision = json.loads(text)
        except (TypeError, ValueError) as exc:
            raise AgentProtocolError("agent response must be valid JSON") from exc
        if not isinstance(decision, dict):
            raise AgentProtocolError("agent response must be a JSON object")
        return decision
