
import sys
import time
import argparse
from datetime import date
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv

from deepeval import evaluate
from deepeval.dataset import Golden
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
    from .eval_persistence import (
        EvaluationRun,
        aware_timestamp,
        commit_run,
        consume_until_break,
        default_store_root,
        new_run_id,
        plan_cases,
        prompt_digest,
        saved_message,
        stored_trace_from_api,
        unsaved_message,
    )
    from .observed_metric import _ObservedMetric, _stage2_progress
    from .dataset_v1_plan import V1_DATASET_ID, scoring_case_plans
    from .profiles import ensure_profile_dataset, select_profile, ProfileError
    from .execution_order import (
        LLMCallGate,
        apply_synchronous_case_timeout,
        drive_case,
        drive_stage2,
        lock_metrics_synchronous,
        require_synchronous_runner,
    )
    from .run_store import DATASET_ID, DATASET_PLANS
    from .model import eval_model
else:
    from dataset import dataset
    from eval_persistence import (
        EvaluationRun,
        aware_timestamp,
        commit_run,
        consume_until_break,
        default_store_root,
        new_run_id,
        plan_cases,
        prompt_digest,
        saved_message,
        stored_trace_from_api,
        unsaved_message,
    )
    from observed_metric import _ObservedMetric, _stage2_progress
    from dataset_v1_plan import V1_DATASET_ID, scoring_case_plans
    from profiles import ensure_profile_dataset, select_profile, ProfileError
    from execution_order import (
        LLMCallGate,
        apply_synchronous_case_timeout,
        drive_case,
        drive_stage2,
        lock_metrics_synchronous,
        require_synchronous_runner,
    )
    from run_store import DATASET_ID, DATASET_PLANS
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
            async_mode=False,
        ),
        StepEfficiencyMetric(
            threshold=0.8,
            model=eval_model,
            include_reason=True,
            async_mode=False,
        ),
        PlanQualityMetric(
            threshold=0.8,
            model=eval_model,
            include_reason=True,
            async_mode=False,
        ),
        PlanAdherenceMetric(
            threshold=0.8,
            model=eval_model,
            include_reason=True,
            async_mode=False,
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
            async_mode=False,
        ),
        GEval(
            name="Answer Correctness",
            async_mode=False,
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


def _metric_config(metric):
    record = {"name": metric.__name__, "threshold": metric.threshold}
    params = getattr(metric, "evaluation_params", None)
    if params:
        record["evaluation_params"] = [
            item.value if hasattr(item, "value") else str(item)
            for item in params
        ]
    steps = getattr(metric, "evaluation_steps", None)
    if steps:
        record["evaluation_steps"] = [str(step) for step in steps]
    return record


def _configured_temperature(chat_model):
    # ChatGroq rewrites a configured temperature of 0 to 1e-8.
    temperature = chat_model.temperature
    if temperature == 1e-8:
        return 0
    return temperature


def _agent_record(chat_model):
    return {
        "provider": "groq",
        "model": chat_model.model_name,
        "temperature": _configured_temperature(chat_model),
    }


def _formatter_record(chat_model):
    return {
        "provider": "groq",
        "model": chat_model.model_name,
        "response_format": "json_object",
    }


def _plain_number(value, fallback):
    if isinstance(value, bool):
        return fallback
    if isinstance(value, (int, float)):
        return value
    nested = getattr(value, "timeout", None)
    if isinstance(nested, (int, float)) and not isinstance(nested, bool):
        return nested
    return fallback


def _judge_record(model):
    # temperature and max_tokens are the values NemotronEvalModel._generate
    # sends. They are not stored as attributes on the client.
    client = model.client
    timeout = _plain_number(getattr(client, "timeout", None), 180)
    retries = getattr(client, "max_retries", 3)
    if isinstance(retries, bool) or not isinstance(retries, int):
        retries = 3
    return {
        "provider": "nvidia",
        "model": model.model_name,
        "temperature": 0,
        "max_tokens": 4096,
        "timeout_seconds": float(timeout),
        "max_retries": retries,
    }


def _golden_from_plan(plan):
    return Golden(
        input=plan["input"],
        expected_output=plan["expected_output"],
        expected_tools=[
            ToolCall(
                name=tool["name"],
                input_parameters=tool["arguments"],
            )
            for tool in plan["expected_tools"]
        ],
        additional_metadata={"record_id": plan["record_id"]},
    )


def _planned_golden(golden):
    return {
        "input": golden.input,
        "expected_output": golden.expected_output,
        "expected_tools": [
            {
                "name": tool.name,
                "arguments": tool.input_parameters
                if isinstance(tool.input_parameters, dict)
                else {},
            }
            for tool in (golden.expected_tools or [])
        ],
    }


def _stage2_results(evaluation):
    results = []
    for item in evaluation.test_results:
        results.append(
            {
                "index": item.index,
                "input": item.input,
                "metrics": list(item.metrics_data or []),
            }
        )
    return results


def _captured_trace(handler):
    """Read the trace the LangChain callback recorded for this agent call."""
    from deepeval.tracing import trace_manager
    from deepeval.tracing.context import current_trace_context

    trace = getattr(handler, "_trace", None) or current_trace_context.get()
    root_spans = getattr(trace, "root_spans", None)
    if trace is None or not root_spans:
        return None, None
    nested = trace_manager.create_nested_spans_dict(root_spans[0])
    api = trace_manager.create_trace_api(trace)
    stored = stored_trace_from_api(api.model_dump(by_alias=True))
    return nested, stored


def _commit(recorder, timing, pending):
    try:
        run = recorder.finish(**timing)
        path = commit_run(run, default_store_root())
    except Exception as exc:
        print(unsaved_message(exc))
        if pending is not None:
            raise exc from pending
        raise
    print(saved_message(path))
    if pending is not None:
        raise pending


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
    parser.add_argument(
        "--dataset-v1",
        action="store_true",
        help=(
            "Use dataset v1. Alone, this runs all 26 scoring records. "
            "With --profile quick or --profile standard, only that profile runs. "
            "--profile full still runs all 26 scoring records. "
            "The original seven goldens stay unchanged."
        ),
    )
    parser.add_argument(
        "--profile",
        choices=("quick", "standard", "full"),
        help=(
            "Run a dataset v1 profile. Requires --dataset-v1. "
            "full runs every scoring record and stores profile metadata."
        ),
    )
    args = parser.parse_args()
    try:
        ensure_profile_dataset(args.profile, args.dataset_v1)
    except ProfileError as exc:
        parser.error(str(exc))

    load_dotenv()

    sys.path.insert(
        0,
        str(Path(__file__).resolve().parents[1] / "agent"),
    )

    from agent import agent, customer_answer
    from clock import use_agent_clock

    trace_metrics, single_turn_metrics = build_metrics()
    lock_metrics_synchronous(trace_metrics + single_turn_metrics)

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
    require_synchronous_runner(async_config.run_async)

    test_cases = []
    profile_name = None
    if args.dataset_v1:
        if args.profile:
            plans = select_profile(args.profile)
            profile_name = args.profile
        else:
            plans = scoring_case_plans()
        source_goldens = [_golden_from_plan(plan) for plan in plans]
        record_ids = [plan["record_id"] for plan in plans]
        dataset_plan = DATASET_PLANS[V1_DATASET_ID]
        if profile_name is None:
            print(
                f"Running dataset {V1_DATASET_ID} version {dataset_plan['version']}: "
                f"{len(source_goldens)} scoring records."
            )
        else:
            print(
                f"Running profile {profile_name} on dataset {V1_DATASET_ID} "
                f"version {dataset_plan['version']}: {len(source_goldens)} cases."
            )
        print("The original seven goldens are not this run.")
    else:
        source_goldens = dataset.goldens
        record_ids = None
        dataset_plan = DATASET_PLANS[DATASET_ID]

    goldens = source_goldens
    if args.remaining_only:
        metrics_to_run = single_turn_metrics
        print(
            "Running only Argument Correctness, "
            "Tool Correctness, and Answer Correctness."
        )
    else:
        metrics_to_run = trace_metrics + single_turn_metrics
        print(
            "Running all seven evaluation metrics once."
        )

    from models import model as agent_model
    from prompts import agent_system_prompt

    started_at = aware_timestamp()
    run_started = time.perf_counter()
    recorder = EvaluationRun(
        run_id=new_run_id(),
        created_at=started_at,
        started_at=started_at,
        agent_clock_date=(
            date.today().isoformat()
            if dataset_plan["reference_date"] is None
            else dataset_plan["reference_date"]
        ),
        remaining_only=args.remaining_only,
        dataset_id=V1_DATASET_ID if args.dataset_v1 else DATASET_ID,
        dataset_version=dataset_plan["version"],
        dataset_v1_used=dataset_plan["dataset_v1_used"],
        dataset_reference_date=dataset_plan["reference_date"],
        configuration={
            "use_cache": cache_config.use_cache,
            "write_cache": cache_config.write_cache,
            "run_async": async_config.run_async,
            "inspect_after_run": display_config.inspect_after_run,
            "metrics": [_metric_config(metric) for metric in metrics_to_run],
        },
        agent=_agent_record(agent_model),
        answer_formatter=_formatter_record(agent_model),
        judge=_judge_record(eval_model),
        prompt_sha256=prompt_digest(agent_system_prompt),
        cases=plan_cases(
            [_planned_golden(golden) for golden in source_goldens],
            record_ids,
        ),
        profile_name=profile_name,
    )
    agent_error = None
    agent_started = time.perf_counter()
    llm_calls = LLMCallGate()

    def _handle_golden(index, golden):
        nonlocal agent_error
        print(
            f"\nProcessing golden {index}: {golden.input}"
        )
        thread_id = str(uuid4())

        try:
            handler = CallbackHandler()
            response, structured_response = drive_case(
                llm_calls,
                lambda: agent.invoke(
                    {
                        "messages": [
                            {"role": "user", "content": golden.input}
                        ]
                    },
                    config={
                        "configurable": {
                            "thread_id": thread_id
                        },
                        "callbacks": [handler],
                    },
                ),
                lambda agent_response: customer_answer(agent_response["messages"]),
            )
            nested_trace, stored_trace = _captured_trace(handler)

            # Capture tool calls for the tool-related metrics.
            stored_tools = []
            tools_called = []

            for message in response["messages"]:
                for tool_call in getattr(message, "tool_calls", []) or []:
                    stored_tools.append(
                        {
                            "name": tool_call["name"],
                            "arguments": tool_call["args"],
                        }
                    )
                    tools_called.append(
                        ToolCall(
                            name=tool_call["name"],
                            input_parameters=tool_call["args"],
                        )
                    )

            test_case = LLMTestCase(
                input=golden.input,
                actual_output=structured_response.answer,
                expected_output=golden.expected_output,
                tools_called=tools_called,
                expected_tools=golden.expected_tools,
            )
            if isinstance(nested_trace, dict):
                test_case._trace_dict = nested_trace
            test_cases.append(test_case)
            recorder.seal(
                index - 1,
                thread_id=thread_id,
                answer=structured_response.answer,
                conversation=structured_response.conversation,
                messages=response["messages"],
                tools_called=stored_tools,
            )
            recorder.remember_trace(index - 1, stored_trace)
        except Exception as exc:
            recorder.fail_agent(index - 1, exc)
            agent_error = exc
            return False

        # Optional pacing between agent requests.
        time.sleep(1)
        return True

    # True only after every selected golden has been handled.
    def _consume_agent():
        return consume_until_break(goldens, _handle_golden)

    iterator_error = None
    try:
        if dataset_plan["reference_date"] is None:
            iterator_finalized = _consume_agent()
        else:
            with use_agent_clock(date.fromisoformat(dataset_plan["reference_date"])):
                iterator_finalized = _consume_agent()
    except Exception as exc:
        iterator_error = exc
        iterator_finalized = False

    agent_seconds = round(time.perf_counter() - agent_started, 6)

    # An agent failure returns from the handler and stops the remaining cases.
    # Cases that already returned are still judged by the one evaluation below.
    if iterator_error is not None and not recorder.has_sealed_case():
        raise iterator_error
    if iterator_error is not None:
        recorder.fail_trace(iterator_error)

    if agent_error is None and iterator_error is None and not test_cases:
        print("No test cases found. Nothing to evaluate.")
        return

    judge_error = None
    judge_seconds = None
    if test_cases and iterator_error is None:
        print(
            f"\nStarting evaluation: {len(metrics_to_run)} metrics, "
            f"{len(test_cases)} test cases."
        )
        judge_started = time.perf_counter()
        prior_failure = recorder.failure
        apply_synchronous_case_timeout(len(metrics_to_run))
        observed = [_ObservedMetric(metric) for metric in metrics_to_run]
        try:
            evaluation = drive_stage2(
                llm_calls,
                lambda: evaluate(
                    test_cases=test_cases,
                    metrics=observed,
                    async_config=async_config,
                    cache_config=cache_config,
                    display_config=display_config,
                ),
            )
            recorder.apply_stage2(_stage2_results(evaluation))
        except Exception as exc:
            rows = _stage2_progress(observed, len(test_cases))
            if any(rows):
                recorder.record_stage2_progress(rows, exc)
            else:
                recorder.fail_judge(exc)
            judge_error = exc
            if prior_failure is not None:
                recorder.failure = prior_failure
        judge_seconds = round(time.perf_counter() - judge_started, 6)

    recorder.attach_collected_traces()

    if agent_error is None and iterator_error is None and judge_error is None:
        print(
            f"\nEvaluation completed for {len(test_cases)} test cases "
            f"across {len(metrics_to_run)} metrics."
        )

    _commit(
        recorder,
        {
            "finished_at": aware_timestamp(),
            "agent_seconds": agent_seconds,
            "judge_seconds": judge_seconds,
            "total_seconds": round(time.perf_counter() - run_started, 6),
        },
        agent_error or iterator_error or judge_error,
    )


if __name__ == "__main__":
    main()
