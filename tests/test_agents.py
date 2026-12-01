import unittest

from idiot.ai import Agent, AgentStepLimitError, TextGenerationResponse, Tool
from idiot.exceptions import AgentProtocolError, AgentToolError


class ScriptedAI:
    def __init__(self, responses):
        self.responses = list(responses)

    def generate_text(self, prompt, **kwargs):
        text = self.responses.pop(0)
        return TextGenerationResponse(text=text, provider="scripted", model="test")


class AgentTests(unittest.TestCase):
    def test_agent_executes_registered_tool_and_returns_final_output(self):
        ai = ScriptedAI([
            '{"type":"tool_call","tool":"add","arguments":{"left":4,"right":5}}',
            '{"type":"final","output":"The result is 9."}',
        ])
        agent = Agent(
            "calculator",
            ai,
            tools=[Tool("add", "Add two numbers", lambda left, right: left + right, ("left", "right"), ("left", "right"))],
        )
        result = agent.run("Add four and five.")
        self.assertEqual(result.output, "The result is 9.")
        self.assertEqual(len(result.steps), 1)
        self.assertEqual(result.steps[0].result, 9)

    def test_agent_rejects_invalid_model_response(self):
        agent = Agent("invalid", ScriptedAI(["not-json"]))
        with self.assertRaises(AgentProtocolError):
            agent.run("Do a task.")

    def test_agent_rejects_unregistered_tool(self):
        agent = Agent(
            "unknown-tool",
            ScriptedAI(['{"type":"tool_call","tool":"delete_everything","arguments":{}}']),
        )
        with self.assertRaises(AgentProtocolError):
            agent.run("Do a task.")

    def test_agent_enforces_step_limit(self):
        ai = ScriptedAI([
            '{"type":"tool_call","tool":"echo","arguments":{"value":"one"}}',
            '{"type":"tool_call","tool":"echo","arguments":{"value":"two"}}',
        ])
        agent = Agent(
            "bounded",
            ai,
            tools=[Tool("echo", "Return the supplied value", lambda value: value, ("value",), ("value",))],
            max_steps=2,
        )
        with self.assertRaises(AgentStepLimitError):
            agent.run("Keep calling echo.")

    def test_tool_errors_are_wrapped(self):
        tool = Tool("fail", "Always fail", lambda: 1 / 0)
        with self.assertRaises(AgentToolError):
            tool.invoke({})

    def test_tool_rejects_unapproved_arguments_before_execution(self):
        calls = []
        tool = Tool(
            "lookup",
            "Look up a record",
            lambda record_id: calls.append(record_id),
            ("record_id",),
            ("record_id",),
        )
        with self.assertRaises(AgentProtocolError):
            tool.invoke({"record_id": "123", "admin": True})
        self.assertEqual(calls, [])

    def test_tool_requires_allowed_arguments_to_include_required_arguments(self):
        with self.assertRaises(ValueError):
            Tool("lookup", "Look up a record", lambda **kwargs: kwargs, ("id",), ("query",))

    def test_agent_rejects_tool_call_with_extra_protocol_fields(self):
        agent = Agent(
            "strict",
            ScriptedAI(['{"type":"tool_call","tool":"echo","arguments":{"value":"x"},"execute":"shell"}']),
            tools=[Tool("echo", "Echo a value", lambda value: value, ("value",), ("value",))],
        )
        with self.assertRaises(AgentProtocolError):
            agent.run("Echo.")

    def test_agent_rejects_non_object_tool_arguments(self):
        agent = Agent(
            "strict-arguments",
            ScriptedAI(['{"type":"tool_call","tool":"echo","arguments":["x"]}']),
            tools=[Tool("echo", "Echo a value", lambda value: value, ("value",), ("value",))],
        )
        with self.assertRaises(AgentProtocolError):
            agent.run("Echo.")

    def test_agent_rejects_non_positive_or_non_integer_step_limit(self):
        for value in (0, -1, 1.5, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Agent("invalid-limit", ScriptedAI([]), max_steps=value)


if __name__ == "__main__":
    unittest.main()
