
import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "agent")
)

from agent import agent, format_answer
from dataset import dataset
from model import eval_model

from langchain.messages import HumanMessage
from deepeval.metrics import GEval
from deepeval.test_case import LLMTestCase, SingleTurnParams
from deepeval.integrations.langchain import CallbackHandler
from deepeval.evaluate import AsyncConfig
from deepeval import evaluate
from dotenv import load_dotenv

load_dotenv()


metrics = [
    GEval(
        name="Answer Correctness",
        evaluation_params=[
            SingleTurnParams.INPUT,
            SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.EXPECTED_OUTPUT,
        ],
        evaluation_steps=[
            "Compare the actual and expected outputs for logical equivalence, "
            "not identical wording.",
            "Verify that only requested, purchased items eligible under the "
            "30-day refund policy are refunded, with the correct amount.",
            "Check that the agent asks for a username when missing, explains "
            "ineligible refunds, and does not claim success without evidence.",
            "For non-refund requests, verify that the agent responds normally.",
            "Penalize genuine policy violations or materially different "
            "refund decisions; accept semantically equivalent answers."
        ],
        threshold=0.8,
        model=eval_model,
        verbose_mode=True,
    )
]

async_config = AsyncConfig(run_async=False)

test_cases = []

for golden in dataset.goldens:
    response = agent.invoke(
        {
            "messages": [
                HumanMessage(content=golden.input)
            ]
        },
        config={
            "configurable": {
                "thread_id": str(uuid4())
            },
            "callbacks": [CallbackHandler()],
        },
    )

    # Extract the final assistant message from the agent response.
    final_message = response["messages"][-1]
    actual_text = final_message.text

    # Convert the response into your Answer schema.
    structured_response = format_answer(actual_text)

    # Evaluate the user-facing answer, not the JSON wrapper.
    actual_output = structured_response.answer

    test_case = LLMTestCase(
        input=golden.input,
        actual_output=actual_output,
        expected_output=golden.expected_output,
    )

    test_cases.append(test_case)

    # Optional: store the test case in your dataset.
    dataset.add_test_case(test_case)

# Run evaluation sequentially.
evaluate(
    test_cases=test_cases,
    metrics=metrics,
    async_config=async_config,
)
