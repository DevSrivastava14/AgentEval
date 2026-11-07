"""Graph-level Day 9 failure tests and one isolated callback check.

Run from the repository root:

    python evaluations/test_graph_failures.py

The graph is created here with a scripted chat model and mock tools.
It does not import the production agent, call a model API, or run eval_all.
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "recovery" / "day9_graph_import_cache"
CACHE.mkdir(parents=True, exist_ok=True)
os.environ["DEEPEVAL_CACHE_FOLDER"] = str(CACHE)
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "1"
os.environ["DEEPEVAL_DISABLE_LEGACY_KEYFILE"] = "1"
sys.path.insert(0, str(ROOT / "agent"))
sys.path.insert(0, str(ROOT / "evaluations"))

from langchain.agents import create_agent  # noqa: E402
from langchain_core.language_models.chat_models import BaseChatModel  # noqa: E402
from langchain_core.messages import AIMessage, ToolMessage  # noqa: E402
from langchain_core.outputs import ChatGeneration, ChatResult  # noqa: E402
from langchain_core.tools import tool  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402
from pydantic import PrivateAttr  # noqa: E402

from objects import Answer  # noqa: E402
from ticket_outcome import SUCCESS_PREFIX, bind_customer_answer  # noqa: E402
from trace_evidence import extract_trace_evidence  # noqa: E402

SUCCESS_23 = f"{SUCCESS_PREFIX}23"
CLAIM = "A refund ticket has been issued successfully with the amount of 23."


class ScriptedChatModel(BaseChatModel):
    """Return queued AIMessages. Each _generate call is one model request."""

    _responses: list = PrivateAttr()
    _call_count: int = PrivateAttr(default=0)

    def __init__(self, responses: list[AIMessage]):
        super().__init__()
        self._responses = list(responses)
        self._call_count = 0

    @property
    def call_count(self) -> int:
        return self._call_count

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self.bind(tools=tools, tool_choice=tool_choice, **kwargs)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self._call_count += 1
        index = self._call_count - 1
        if index >= len(self._responses):
            raise RuntimeError(f"scripted model received unexpected request {self._call_count}")
        return ChatResult(generations=[ChatGeneration(message=self._responses[index])])

    def _llm_type(self) -> str:
        return "day9-scripted"


def _call(name: str, call_id: str, arguments: dict) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": arguments, "id": call_id, "type": "tool_call"}],
    )


def _final(text: str) -> AIMessage:
    return AIMessage(content=text)


def _graph(model: ScriptedChatModel, tools: list, *, checkpointer=None):
    return create_agent(
        model,
        tools=tools,
        system_prompt="You are a scripted refund test model.",
        middleware=(),
        checkpointer=checkpointer,
    )


def _invoke(graph, text: str = "Refund the book."):
    return graph.invoke(
        {"messages": [{"role": "user", "content": text}]},
        config={"configurable": {"thread_id": str(uuid4())}},
    )


def _answer(messages):
    seen = []

    def stub(text: str) -> Answer:
        seen.append(text)
        return Answer(answer=text, conversation=False)

    return bind_customer_answer(messages, stub), seen


def _tool_messages(messages) -> list[ToolMessage]:
    return [message for message in messages if isinstance(message, ToolMessage)]


def _checkpoint_snapshot(graph, config) -> list[dict]:
    state = graph.get_state(config)
    messages = (getattr(state, "values", None) or {}).get("messages") or []
    snapshot = []
    for message in messages:
        tool_calls = getattr(message, "tool_calls", None) or []
        snapshot.append(
            {
                "type": getattr(message, "type", type(message).__name__),
                "names": [
                    call.get("name")
                    for call in tool_calls
                    if isinstance(call, dict)
                ],
                "status": getattr(message, "status", None) if getattr(message, "type", None) == "tool" else None,
            }
        )
    return snapshot


class GraphFailureTests(unittest.TestCase):
    def test_d9_29_malformed_ticket_output_is_not_confirmation(self):
        entered = []

        @tool
        def issue_refund_ticket(refund_amount: int) -> dict:
            """Return a payload that is not the ticket success sentence."""
            entered.append(refund_amount)
            return {"issued": True}

        model = ScriptedChatModel([
            _call("issue_refund_ticket", "call-29", {"refund_amount": 23}),
            _final(CLAIM),
        ])
        result = _invoke(_graph(model, [issue_refund_ticket]))
        answer, formatter_calls = _answer(result["messages"])
        evidence = extract_trace_evidence(result["messages"])
        tool_message = _tool_messages(result["messages"])[0]

        self.assertEqual(entered, [23])
        self.assertEqual(model.call_count, 2)
        self.assertEqual(tool_message.status, "success")
        self.assertEqual(json.loads(tool_message.content), {"issued": True})
        self.assertEqual(evidence[0]["outcome"], "returned")
        self.assertEqual(evidence[0]["status"], "success")
        self.assertEqual(formatter_calls, [])
        self.assertNotIn(SUCCESS_PREFIX, answer.answer)
        self.assertIn("did not confirm issuance", answer.answer)

    def test_d9_30_schema_error_returns_to_the_model_without_success(self):
        """A non-numeric amount string is a handled schema error.

        An all-digit string such as "23" is coerced to an int by the installed
        tool schema and does not take this error path. This case uses a string
        that cannot be coerced.
        """
        entered = []

        @tool
        def issue_refund_ticket(refund_amount: int) -> str:
            """Accept only an integer amount."""
            entered.append(refund_amount)
            return "tool body ran"

        model = ScriptedChatModel([
            _call("issue_refund_ticket", "call-30", {"refund_amount": "23 dollars"}),
            _final(CLAIM),
        ])
        result = _invoke(_graph(model, [issue_refund_ticket]))
        answer, formatter_calls = _answer(result["messages"])
        evidence = extract_trace_evidence(result["messages"])
        tool_message = _tool_messages(result["messages"])[0]

        self.assertEqual(entered, [])
        self.assertEqual(model.call_count, 2)
        self.assertEqual(tool_message.status, "error")
        self.assertEqual(tool_message.tool_call_id, "call-30")
        self.assertIn("refund_amount", tool_message.content)
        self.assertEqual(evidence[0]["outcome"], "handled_error")
        self.assertEqual(evidence[0]["content"], tool_message.content)
        self.assertEqual(formatter_calls, [])
        self.assertIn("No refund ticket was issued.", answer.answer)
        self.assertIn(tool_message.content, answer.answer)
        self.assertNotIn(SUCCESS_PREFIX, answer.answer)

    def test_d9_31_execution_exception_does_not_continue_or_confirm(self):
        @tool
        def issue_refund_ticket(refund_amount: int) -> str:
            """Raise during execution."""
            raise RuntimeError("catalog unavailable")

        model = ScriptedChatModel([
            _call("issue_refund_ticket", "call-31", {"refund_amount": 23}),
            _final(CLAIM),
        ])
        checkpointer = InMemorySaver()
        graph = _graph(model, [issue_refund_ticket], checkpointer=checkpointer)
        config = {"configurable": {"thread_id": "d9-31"}}
        answer = None
        with self.assertRaises(RuntimeError) as caught:
            result = graph.invoke(
                {"messages": [{"role": "user", "content": "Refund the book."}]},
                config=config,
            )
            answer, _formatter_calls = _answer(result["messages"])
        snapshot = _checkpoint_snapshot(graph, config)

        self.assertEqual(str(caught.exception), "catalog unavailable")
        self.assertEqual(model.call_count, 1)
        self.assertIsNone(answer)
        # Observed from this run with InMemorySaver after the tools node raised:
        # the user message and the AIMessage tool call are retained,
        # and no ToolMessage was written.
        self.assertEqual(
            snapshot,
            [
                {"type": "human", "names": [], "status": None},
                {"type": "ai", "names": ["issue_refund_ticket"], "status": None},
            ],
        )

    def test_d9_32_unknown_tool_is_not_entered_and_returns_to_the_model(self):
        entered = []

        @tool
        def issue_refund_ticket(refund_amount: int) -> str:
            """Registered tool that the scripted call does not name."""
            entered.append(refund_amount)
            return "registered tool ran"

        model = ScriptedChatModel([
            _call("not_a_refund_tool", "call-32", {"refund_amount": 23}),
            _final(CLAIM),
        ])
        result = _invoke(_graph(model, [issue_refund_ticket]))
        answer, formatter_calls = _answer(result["messages"])
        tool_message = _tool_messages(result["messages"])[0]

        self.assertEqual(entered, [])
        self.assertEqual(model.call_count, 2)
        self.assertEqual(tool_message.name, "not_a_refund_tool")
        self.assertEqual(tool_message.status, "error")
        self.assertEqual(tool_message.tool_call_id, "call-32")
        self.assertIn("not_a_refund_tool", tool_message.content)
        self.assertIn("not a valid tool", tool_message.content)
        self.assertEqual(formatter_calls, [CLAIM])
        self.assertNotIn(SUCCESS_PREFIX, answer.answer)
        self.assertNotIn("issued successfully", answer.answer.lower())

    def test_d9_33_scripted_continuation_keeps_the_error_and_the_later_message(self):
        """Scripted continuation after a handled schema error.

        The second model response is queued by this test. It does not show
        that a live model recovers on its own. The success sentence is returned
        by the mock tool and checks message binding only. It is not a refund
        authorization.
        """
        entered = []

        @tool
        def issue_refund_ticket(refund_amount: int) -> str:
            """Return a canned success sentence with no eligibility check."""
            entered.append(refund_amount)
            return SUCCESS_23

        model = ScriptedChatModel([
            _call("issue_refund_ticket", "call-33-error", {"refund_amount": "23 dollars"}),
            _call("issue_refund_ticket", "call-33-sentence", {"refund_amount": 23}),
            _final("The scripted turn is finished."),
        ])
        result = _invoke(_graph(model, [issue_refund_ticket]))
        answer, formatter_calls = _answer(result["messages"])
        evidence = extract_trace_evidence(result["messages"])

        self.assertEqual(entered, [23])
        self.assertEqual(model.call_count, 3)
        self.assertEqual([item["tool_call_id"] for item in evidence], ["call-33-error", "call-33-sentence"])
        self.assertEqual([item["outcome"] for item in evidence], ["handled_error", "success"])
        self.assertEqual([item["status"] for item in evidence], ["error", "success"])
        self.assertIn("refund_amount", evidence[0]["content"])
        self.assertEqual(evidence[1]["content"], SUCCESS_23)
        self.assertEqual(formatter_calls, [])
        self.assertIn("No refund ticket was issued.", answer.answer)
        self.assertIn(SUCCESS_23, answer.answer)
        self.assertLess(answer.answer.index("No refund ticket was issued."), answer.answer.index(SUCCESS_23))


class IsolatedCallbackTests(unittest.TestCase):
    def test_tool_error_callback_keeps_the_error_and_rewrites_span_status(self):
        """Call the installed callback methods directly.

        This does not attach the handler to the refund agent and does not
        serialize a DeepEval evaluation trace.
        """
        from deepeval.integrations.langchain.callback import CallbackHandler
        from deepeval.tracing import trace_manager
        from deepeval.tracing.context import current_trace_context
        from deepeval.tracing.types import TraceSpanStatus

        handler = CallbackHandler(name="day9-isolated-callback")
        run_id = uuid4()
        handler.on_tool_start(
            {"name": "issue_refund_ticket"},
            '{"refund_amount": "23"}',
            run_id=run_id,
            name="issue_refund_ticket",
            inputs={"refund_amount": "23"},
        )
        span = trace_manager.get_span_by_uuid(str(run_id))
        trace = current_trace_context.get()
        self.assertIsNotNone(span)
        self.assertIsNotNone(trace)
        trace.drop = True
        handler.on_tool_error(RuntimeError("catalog unavailable"), run_id=run_id)

        self.assertEqual(span.error, "catalog unavailable")
        self.assertEqual(span.status, TraceSpanStatus.SUCCESS)
        self.assertFalse(trace.tools_called)


if __name__ == "__main__":
    unittest.main(verbosity=2)
