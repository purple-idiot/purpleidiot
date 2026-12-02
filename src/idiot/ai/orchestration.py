"""Immutable contracts and validation for host-authored agent workflows."""

from dataclasses import dataclass
from typing import Tuple

from .agents import Agent, AgentResult


class OrchestrationPlanError(ValueError):
    """Raised when a host-authored orchestration plan is invalid."""


@dataclass(frozen=True)
class OrchestrationTask:
    """One named invocation of a host-registered agent."""

    task_id: str
    agent_name: str
    instruction: str
    depends_on: Tuple[str, ...] = ()

    def __post_init__(self):
        for field_name in ("task_id", "agent_name", "instruction"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(field_name))
        if isinstance(self.depends_on, (str, bytes)):
            raise TypeError("depends_on must be an iterable of dependency IDs, not a string")
        dependencies = tuple(self.depends_on)
        if any(not isinstance(item, str) or not item.strip() for item in dependencies):
            raise ValueError("dependency IDs must be non-empty strings")
        if len(set(dependencies)) != len(dependencies):
            raise ValueError("task dependencies must be unique")
        if self.task_id in dependencies:
            raise OrchestrationPlanError("a task cannot depend on itself")
        object.__setattr__(self, "depends_on", dependencies)


@dataclass(frozen=True)
class OrchestrationPlan:
    """A bounded, immutable DAG authored by the host application."""

    tasks: Tuple[OrchestrationTask, ...]
    max_tasks: int = 32
    max_instruction_chars: int = 4000
    max_dependency_chars: int = 4000

    def __post_init__(self):
        tasks = tuple(self.tasks)
        if any(not isinstance(task, OrchestrationTask) for task in tasks):
            raise TypeError("plan tasks must be OrchestrationTask instances")
        object.__setattr__(self, "tasks", tasks)
        for field_name in ("max_tasks", "max_instruction_chars", "max_dependency_chars"):
            value = getattr(self, field_name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError("{} must be a positive integer".format(field_name))
        if not tasks:
            raise OrchestrationPlanError("an orchestration plan must contain at least one task")
        if len(tasks) > self.max_tasks:
            raise OrchestrationPlanError("orchestration plan exceeds max_tasks")
        for task in tasks:
            if len(task.instruction) > self.max_instruction_chars:
                raise OrchestrationPlanError(
                    "task '{}' instruction exceeds max_instruction_chars".format(task.task_id)
                )
        validate_plan(self)


class AgentRegistry:
    """Explicit registry of already-constructed Agent instances."""

    def __init__(self, agents=()):
        self._agents = {}
        for name, agent in agents:
            self.register(name, agent)

    def register(self, name, agent):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("agent alias must be a non-empty string")
        if not isinstance(agent, Agent):
            raise TypeError("registered value must be an Agent instance")
        if name in self._agents:
            raise ValueError("agent alias '{}' is already registered".format(name))
        self._agents[name] = agent
        return agent

    def get(self, name):
        try:
            return self._agents[name]
        except KeyError as exc:
            raise KeyError("agent alias '{}' is not registered".format(name)) from exc

    def names(self):
        return tuple(self._agents.keys())

    def __len__(self):
        return len(self._agents)


@dataclass(frozen=True)
class OrchestrationTaskResult:
    task_id: str
    agent_name: str
    result: AgentResult

    def __post_init__(self):
        if not isinstance(self.task_id, str) or not self.task_id.strip():
            raise ValueError("task_id must be a non-empty string")
        if not isinstance(self.agent_name, str) or not self.agent_name.strip():
            raise ValueError("agent_name must be a non-empty string")
        if not isinstance(self.result, AgentResult):
            raise TypeError("result must be an AgentResult")


@dataclass(frozen=True)
class OrchestrationResult:
    task_results: Tuple[OrchestrationTaskResult, ...]

    def __post_init__(self):
        results = tuple(self.task_results)
        if any(not isinstance(item, OrchestrationTaskResult) for item in results):
            raise TypeError("task_results must contain OrchestrationTaskResult values")
        ids = [item.task_id for item in results]
        if len(ids) != len(set(ids)):
            raise ValueError("task result IDs must be unique")
        object.__setattr__(self, "task_results", results)


def validate_plan(plan, agent_registry=None):
    """Validate plan references and return a deterministic topological task order.

    Declaration order is used as the stable tie-breaker between ready tasks.
    This function performs no agent execution.
    """
    if not isinstance(plan, OrchestrationPlan):
        raise TypeError("plan must be an OrchestrationPlan")
    by_id = {}
    for task in plan.tasks:
        if not isinstance(task, OrchestrationTask):
            raise TypeError("plan tasks must be OrchestrationTask instances")
        if task.task_id in by_id:
            raise OrchestrationPlanError(
                "duplicate task ID '{}'".format(task.task_id)
            )
        by_id[task.task_id] = task

    declaration_index = {task.task_id: index for index, task in enumerate(plan.tasks)}
    for task in plan.tasks:
        if agent_registry is not None:
            if not isinstance(agent_registry, AgentRegistry):
                raise TypeError("agent_registry must be an AgentRegistry")
            if task.agent_name not in agent_registry.names():
                raise OrchestrationPlanError(
                    "task '{}' references unknown agent '{}'".format(
                        task.task_id, task.agent_name
                    )
                )
        for dependency in task.depends_on:
            if dependency not in by_id:
                raise OrchestrationPlanError(
                    "task '{}' references unknown dependency '{}'".format(
                        task.task_id, dependency
                    )
                )

    pending = {task.task_id: set(task.depends_on) for task in plan.tasks}
    ordered = []
    while pending:
        ready = [
            task_id for task_id, dependencies in pending.items()
            if not dependencies
        ]
        if not ready:
            raise OrchestrationPlanError("orchestration plan contains a dependency cycle")
        task_id = min(ready, key=lambda item: declaration_index[item])
        ordered.append(by_id[task_id])
        del pending[task_id]
        for dependencies in pending.values():
            dependencies.discard(task_id)
    return tuple(ordered)


class AgentOrchestrator:
    """Execute a validated host-authored plan sequentially.

    Tasks run in deterministic topological order. In this milestone each
    agent receives only its own instruction; dependency output handoff and
    typed partial-failure reporting are added by the next milestone.
    """

    def __init__(self, agent_registry):
        if not isinstance(agent_registry, AgentRegistry):
            raise TypeError("agent_registry must be an AgentRegistry")
        self.agent_registry = agent_registry

    def run(self, plan):
        """Run every task in stable dependency order and return its results.

        Plan and registry validation completes before the first agent call.
        Agent exceptions propagate unchanged; completed work is never replayed.
        """
        ordered_tasks = validate_plan(plan, self.agent_registry)
        task_results = []
        for task in ordered_tasks:
            agent = self.agent_registry.get(task.agent_name)
            result = agent.run(task.instruction)
            task_results.append(
                OrchestrationTaskResult(task.task_id, task.agent_name, result)
            )
        return OrchestrationResult(tuple(task_results))
