import unittest
from dataclasses import FrozenInstanceError

from idiot.ai import (
    Agent, AgentOrchestrator, AgentRegistry, AgentResult, OrchestrationPlan,
    OrchestrationPlanError, OrchestrationTask, OrchestrationTaskResult,
    OrchestrationResult, TextGenerationResponse, validate_plan,
)


class ScriptedAI:
    def generate_text(self, prompt, **kwargs):
        return TextGenerationResponse(
            text='{"type":"final","output":"ok"}',
            provider="test",
            model="test-model",
        )


class RecordingAI:
    def __init__(self, label, events):
        self.label = label
        self.events = events

    def generate_text(self, prompt, **kwargs):
        self.events.append(self.label)
        return TextGenerationResponse(
            text='{"type":"final","output":"%s"}' % self.label,
            provider="test",
            model="test-model",
        )


class OrchestrationContractTests(unittest.TestCase):
    def setUp(self):
        self.agent = Agent("worker", ScriptedAI())
        self.registry = AgentRegistry()
        self.registry.register("worker", self.agent)

    def test_registry_requires_explicit_agent_instances_and_unique_aliases(self):
        self.assertIs(self.registry.get("worker"), self.agent)
        with self.assertRaises(ValueError):
            self.registry.register("worker", self.agent)
        with self.assertRaises(TypeError):
            self.registry.register("other", object())
        with self.assertRaises(ValueError):
            self.registry.register("", self.agent)

    def test_registry_preserves_registration_order(self):
        second = Agent("second", ScriptedAI())
        self.registry.register("second", second)
        self.assertEqual(self.registry.names(), ("worker", "second"))

    def test_task_and_plan_are_immutable(self):
        task = OrchestrationTask("a", "worker", "Do work")
        plan = OrchestrationPlan((task,))
        with self.assertRaises(FrozenInstanceError):
            task.task_id = "changed"
        with self.assertRaises(FrozenInstanceError):
            plan.max_tasks = 10
        with self.assertRaises(AttributeError):
            plan.tasks.append(task)

    def test_plan_rejects_empty_and_over_budget_task_sets(self):
        with self.assertRaises(OrchestrationPlanError):
            OrchestrationPlan(())
        tasks = (
            OrchestrationTask("a", "worker", "A"),
            OrchestrationTask("b", "worker", "B"),
        )
        with self.assertRaises(OrchestrationPlanError):
            OrchestrationPlan(tasks, max_tasks=1)

    def test_plan_rejects_invalid_budgets(self):
        for value in (0, -1, 1.5, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    OrchestrationPlan(
                        (OrchestrationTask("a", "worker", "A"),),
                        max_tasks=value,
                    )

    def test_task_rejects_invalid_fields_and_duplicate_dependencies(self):
        with self.assertRaises(ValueError):
            OrchestrationTask("", "worker", "Do work")
        with self.assertRaises(ValueError):
            OrchestrationTask("a", "worker", "Do work", ("b", "b"))
        with self.assertRaises(TypeError):
            OrchestrationTask("a", "worker", "Do work", "dependency")
        with self.assertRaises(OrchestrationPlanError):
            OrchestrationTask("a", "worker", "Do work", ("a",))

    def test_plan_rejects_duplicate_task_ids(self):
        tasks = (
            OrchestrationTask("same", "worker", "First"),
            OrchestrationTask("same", "worker", "Second"),
        )
        with self.assertRaises(OrchestrationPlanError):
            OrchestrationPlan(tasks)

    def test_plan_rejects_unknown_agents_and_dependencies(self):
        with self.assertRaises(OrchestrationPlanError):
            validate_plan(
                OrchestrationPlan((OrchestrationTask("a", "missing", "A"),)),
                self.registry,
            )
        with self.assertRaises(OrchestrationPlanError):
            OrchestrationPlan((
                OrchestrationTask("a", "worker", "A", ("missing",)),
            ))

    def test_plan_rejects_cycles(self):
        with self.assertRaises(OrchestrationPlanError):
            OrchestrationPlan((
                OrchestrationTask("a", "worker", "A", ("b",)),
                OrchestrationTask("b", "worker", "B", ("a",)),
            ))

    def test_topological_order_is_stable_and_respects_dependencies(self):
        plan = OrchestrationPlan((
            OrchestrationTask("later", "worker", "Later", ("first",)),
            OrchestrationTask("independent", "worker", "Independent"),
            OrchestrationTask("first", "worker", "First"),
            OrchestrationTask("last", "worker", "Last", ("later", "independent")),
        ))
        self.assertEqual(
            [task.task_id for task in validate_plan(plan, self.registry)],
            ["independent", "first", "later", "last"],
        )

    def test_plan_enforces_instruction_character_budget(self):
        with self.assertRaises(OrchestrationPlanError):
            OrchestrationPlan(
                (OrchestrationTask("a", "worker", "long instruction"),),
                max_instruction_chars=4,
            )

    def test_orchestrator_executes_stable_topological_order_sequentially(self):
        events = []
        registry = AgentRegistry()
        for alias in ("later", "independent", "first"):
            registry.register(alias, Agent(alias, RecordingAI(alias, events)))
        plan = OrchestrationPlan((
            OrchestrationTask("later-task", "later", "Later", ("first-task",)),
            OrchestrationTask("independent-task", "independent", "Independent"),
            OrchestrationTask("first-task", "first", "First"),
        ))

        result = AgentOrchestrator(registry).run(plan)

        self.assertEqual(events, ["independent", "first", "later"])
        self.assertEqual(
            [item.task_id for item in result.task_results],
            ["independent-task", "first-task", "later-task"],
        )
        self.assertEqual(
            [item.result.output for item in result.task_results],
            ["independent", "first", "later"],
        )

    def test_orchestrator_validates_entire_plan_before_execution(self):
        events = []
        registry = AgentRegistry()
        registry.register("worker", Agent("worker", RecordingAI("worker", events)))
        invalid_plan = OrchestrationPlan((
            OrchestrationTask("a", "missing", "First"),
        ))
        with self.assertRaises(OrchestrationPlanError):
            AgentOrchestrator(registry).run(invalid_plan)
        self.assertEqual(events, [])

    def test_orchestrator_stops_after_agent_failure(self):
        events = []
        class FailingAI(RecordingAI):
            def generate_text(self, prompt, **kwargs):
                self.events.append(self.label)
                raise RuntimeError("agent failed")

        registry = AgentRegistry()
        registry.register("failing", Agent("failing", FailingAI("failing", events)))
        registry.register("later", Agent("later", RecordingAI("later", events)))
        plan = OrchestrationPlan((
            OrchestrationTask("first", "failing", "Fail"),
            OrchestrationTask("second", "later", "Do not run", ("first",)),
        ))
        with self.assertRaisesRegex(RuntimeError, "agent failed"):
            AgentOrchestrator(registry).run(plan)
        self.assertEqual(events, ["failing"])

    def test_result_contracts_are_immutable_and_validate_values(self):
        result = AgentResult("done", (), "test", "model")
        task_result = OrchestrationTaskResult("a", "worker", result)
        workflow = OrchestrationResult((task_result,))
        self.assertEqual(workflow.task_results, (task_result,))
        with self.assertRaises(FrozenInstanceError):
            task_result.task_id = "changed"
        with self.assertRaises(ValueError):
            OrchestrationResult((task_result, task_result))


if __name__ == "__main__":
    unittest.main()
