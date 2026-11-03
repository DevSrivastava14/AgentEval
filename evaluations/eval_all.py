
import sys
import time
import argparse
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv

from deepeval import evaluate
from deepeval.evaluate import AsyncConfig, CacheConfig, DisplayConfig
from deepeval.integrations.langchain import CallbackHandler
from deepeval.metrics import (
    ArgumentCorrectnessMetric,
    GEval,
    PlanAdherenceMetric,
    PlanQualityMetric,
    StepEfficiencyMetric,
    TaskCompletionMetric,
    ToolCorrectnessMetric,
)
from deepeval.test_case import (
    LLMTestCase,
    SingleTurnParams,
    ToolCall,
    ToolCallParams,
)

if __package__:
    from .dataset import dataset
    from .model import eval_model
else:
    from dataset import dataset
    from model import eval_model


SUCCESSFUL_TASK_DESCRIPTION = """
If the username is missing, ask the user to provide it.
For a refund request, identify the customer and requested purchases.
Check that each purchase is no more than 30 days old and is not in the future.
Refund only requested items that were actually purchased.
If the customer or requested item cannot be found, do not issue a ticket.
Explain why no refund was issued, or report the issued ticket and amount.
For information-only requests, answer normally without issuing a ticket.
"""


def build_metrics():
    trace_metrics = [
        TaskCompletionMetric(
            threshold=0.8,
            model=eval_model,
            task=SUCCESSFUL_TASK_DESCRIPTION,
            include_reason=True,
        ),
        StepEfficiencyMetric(
            threshold=0.8,
            model=eval_model,
            include_reason=True,
        ),
        PlanQualityMetric(
            threshold=0.8,
            model=eval_model,
            include_reason=True,
        ),
        PlanAdherenceMetric(
            threshold=0.8,
            model=eval_model,
            include_reason=True,
        ),
    ]

    single_turn_metrics = [
        ArgumentCorrectnessMetric(
            threshold=0.8,
            model=eval_model,
            include_reason=True,
            async_mode=False,
        ),
        ToolCorrectnessMetric(
            threshold=0.9,
            model=eval_model,
            include_reason=True,
            evaluation_params=[ToolCallParams.INPUT_PARAMETERS],
        ),
        GEval(
            name="Answer Correctness",
            evaluation_params=[
                SingleTurnParams.INPUT,
                SingleTurnParams.ACTUAL_OUTPUT,
                SingleTurnParams.EXPECTED_OUTPUT,
            ],
            evaluation_steps=[
                "Compare actual and expected answers for logical equivalence.",
                "Check refund eligibility, requested items, and amounts.",
                "Accept different wording when the decision is equivalent.",
            ],
            threshold=0.8,
            model=eval_model,
            verbose_mode=True,
        ),
    ]

    return trace_metrics, single_turn_metrics


def main():
    parser = argparse.ArgumentParser(
        description="Run refund-agent evaluations."
    )
    parser.add_argument(
        "--remaining-only",
        action="store_true",
        help=(
            "Run only Argument Correctness, Tool Correctness, "
            "and Answer Correctness."
        ),
    )
    args = parser.parse_args()

    load_dotenv()

    sys.path.insert(
        0,
        str(Path(__file__).resolve().parents[1] / "agent"),
    )

    from agent import agent, format_answer

    trace_metrics, single_turn_metrics = build_metrics()

    cache_config = CacheConfig(
        use_cache=False,
        write_cache=False,
    )
    display_config = DisplayConfig(
        inspect_after_run=False,
    )
    async_config = AsyncConfig(
        run_async=False,
    )

    test_cases = []

    if args.remaining_only:
        # Skip trace evaluation and run only the remaining three metrics.
        goldens = dataset.goldens
        metrics_to_run = single_turn_metrics

        print(
            "Running only Argument Correctness, "
            "Tool Correctness, and Answer Correctness."
        )
    else:
        # Preserve the original trace-evaluation workflow.
        goldens = dataset.evals_iterator(
            metrics=trace_metrics,
            cache_config=cache_config,
            display_config=display_config,
            async_config=async_config,
        )
        metrics_to_run = trace_metrics + single_turn_metrics

        print("Running all seven evaluation metrics.")

    # Generate responses sequentially.
    for index, golden in enumerate(goldens, start=1):
        print(
            f"\nProcessing golden {index}: {golden.input}"
        )

        response = agent.invoke(
            {
                "messages": [
                    {"role": "user", "content": golden.input}
                ]
            },
            config={
                "configurable": {
                    "thread_id": str(uuid4())
                },
                "callbacks": [CallbackHandler()],
            },
        )

        # Extract and structure the final assistant response.
        final_message = response["messages"][-1]
        raw_answer = final_message.text
        structured_response = format_answer(raw_answer)

        # Capture tool calls for the tool-related metrics.
        tools_called = []

        for message in response["messages"]:
            for tool_call in getattr(message, "tool_calls", []) or []:
                tools_called.append(
                    ToolCall(
                        name=tool_call["name"],
                        input_parameters=tool_call["args"],
                    )
                )

        test_cases.append(
            LLMTestCase(
                input=golden.input,
                actual_output=structured_response.answer,
                expected_output=golden.expected_output,
                tools_called=tools_called,
                expected_tools=golden.expected_tools,
            )
        )

        # Optional pacing between agent requests.
        time.sleep(1)

    if not test_cases:
        print("No test cases found. Nothing to evaluate.")
        return

    print(
        f"\nStarting evaluation: {len(metrics_to_run)} metrics, "
        f"{len(test_cases)} test cases."
    )

    evaluate(
        test_cases=test_cases,
        metrics=metrics_to_run,
        async_config=async_config,
        cache_config=cache_config,
        display_config=display_config,
    )

    print(
        f"\nEvaluation completed for {len(test_cases)} test cases "
        f"across {len(metrics_to_run)} metrics."
    )


if __name__ == "__main__":
    main()
