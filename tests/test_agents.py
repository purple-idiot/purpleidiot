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
            tools=[Tool("add", "Add two numbers", lambda left, right: left + right, ("left", "right"))],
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
            tools=[Tool("echo", "Return the supplied value", lambda value: value, ("value",))],
            max_steps=2,
        )
        with self.assertRaises(AgentStepLimitError):
            agent.run("Keep calling echo.")

    def test_tool_errors_are_wrapped(self):
        tool = Tool("fail", "Always fail", lambda: 1 / 0)
        with self.assertRaises(AgentToolError):
            tool.invoke({})


if __name__ == "__main__":
    unittest.main()
