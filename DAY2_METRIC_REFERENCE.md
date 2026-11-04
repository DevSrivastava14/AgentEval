# Day 2 metric reference

Read-only inspection of how the seven AgentEval metrics are constructed, what evidence they receive, and how DeepEval 4.3.1 turns that evidence into a score. No evaluation was run, and no model API was called. Application code, tests, dependencies, and configuration were not changed.

DeepEval version inspected: **4.3.1**, from the project virtual environment.

## How to read the labels

- **Verified.** The statement comes from reading the project file or the installed DeepEval / LangChain / LangGraph source named beside it.
- **Verified from a saved artifact.** The statement comes from an earlier read of `evaluations/.deepeval/.latest_run_full.json`. That file was not regenerated during this inspection.
- **Unresolved.** The code path is identified, but the live model, clock, or a future run would be needed to settle it. This inspection did not run those paths.

A score passes when `score >= threshold`. If the metric sets `error`, the case fails even when the numeric score would have passed. Source: `BaseMetric.is_successful` in `deepeval/metrics/base_metric.py`.

## Shared evaluation pipeline

`evaluations/eval_all.py` is the combined runner. `build_metrics()` creates one object for each metric. `main()` then does two different evaluations unless `--remaining-only` is set.

### Stage 1: traced iterator

`dataset.evals_iterator(..., async_config=AsyncConfig(run_async=False))` yields each golden. The loop calls `agent.invoke` with a new `deepeval.integrations.langchain.CallbackHandler`. After the invoke returns, DeepEval's synchronous iterator (`execute_agentic_test_cases_from_loop` in `deepeval/evaluate/execute/loop.py`) reads the current trace and measures the four trace metrics:

- Task Completion
- Step Efficiency
- Plan Quality
- Plan Adherence

For those metrics it builds an internal `LLMTestCase` from the span (`input`, `actual_output=str(span.output)`, `tools_called=span.tools_called`) and sets `_trace_dict` with `trace_manager.create_nested_spans_dict`. That dictionary drops `uuid`, parent and trace ids, start and end times, `status`, metadata, and metric data (`deepeval/tracing/tracing.py`, `create_nested_spans_dict`).

The synchronous iterator does **not** copy the metric objects before measuring them. `copy_metrics` appears on the asynchronous iterator path (`loop.py` around the async executor), which `eval_all.py` does not use. The same four metric objects are reused for every golden and then reused again in stage 2.

Stage 1 leaves Plan Quality, Plan Adherence, Step Efficiency, and Task Completion at their default `async_mode=True`, so their `measure()` method runs `a_measure()` even though the iterator itself is synchronous.

### Stage 2: test cases built by AgentEval

After `format_answer`, `eval_all.py` builds a new `LLMTestCase` (`eval_all.py`, the loop that starts near the invoke):

- `input`: the golden's user text
- `actual_output`: `structured_response.answer`, the field inside the formatted JSON
- `expected_output`: the golden's prose
- `tools_called`: tool **name** and **arguments** copied from `AIMessage.tool_calls`
- `expected_tools`: the golden's expected calls
- no `_trace_dict`
- no tool **output**

`deepeval.evaluate()` then measures all seven metrics on those cases. In `deepeval/evaluate/execute/e2e.py`, `execute_test_cases` sets `metric.async_mode = False` on every supplied metric, including the four that already ran in stage 1. `evaluate()` also calls `global_test_run_manager.reset()` before the run (`deepeval/evaluate/evaluate.py`) and writes the run that `evaluate()` itself produced.

`--remaining-only` skips the iterator and runs only Argument Correctness, Tool Correctness, and Answer Correctness. It still builds the same untraced test cases.

### What the saved report represents

**Verified from mechanism.** The file written at the end of a full `eval_all.py` run is the stage 2 run. Stage 1 may write an earlier file; `evaluate()` resets the run manager and replaces it.

**Verified from the saved artifact.** `evaluations/.deepeval/.latest_run_full.json` matches stage 2: tool records have names and input parameters and no outputs; Plan Quality and Plan Adherence reasons are the library's empty-plan sentence; Step Efficiency reasons say no execution trace was provided. Those reasons are judge or library text stored in the file, not a string invented by this inspection. The recorded baseline averages describe that untraced stage, not a separate traced score.

**Unresolved.** Whether a future run started from a different working directory writes `.deepeval` somewhere else. `eval_all.py` does not set a results folder.

### Judge model

`evaluations/model.py` defines `NemotronEvalModel(DeepEvalBaseLLM)`. Importing the module constructs `eval_model`, which raises if `NVIDIA_API_KEY` is missing. The client is the OpenAI SDK pointed at `https://integrate.api.nvidia.com/v1`, model `nvidia/nemotron-3-ultra-550b-a55b`, temperature `0`, `max_tokens` 4096, timeout 180 seconds, three client retries.

`langchain-nvidia-ai-endpoints` is a project dependency and is not used by this class.

## Pass, fail, and score scale

| Metric | Class | Threshold in `eval_all.py` | Score scale |
| --- | --- | --- | --- |
| Task Completion | `TaskCompletionMetric` | 0.8 | Judge verdict, used directly |
| Step Efficiency | `StepEfficiencyMetric` | 0.8 | Judge verdict, used directly |
| Plan Quality | `PlanQualityMetric` | 0.8 | `1` when the extracted plan is empty; otherwise the judge verdict |
| Plan Adherence | `PlanAdherenceMetric` | 0.8 | same empty-plan rule |
| Argument Correctness | `ArgumentCorrectnessMetric` | 0.8 | Share of tool calls judged correct |
| Tool Correctness | `ToolCorrectnessMetric` | **0.9** | Deterministic overlap, 0 to 1 |
| Answer Correctness | `GEval` named `"Answer Correctness"` | 0.8 | Judge integer on 0–10, divided by 10 |

`strict_mode` is left at the default `False` everywhere in this project. A score of exactly 0.8 passes a 0.8 threshold. Tool Correctness in the combined runner needs 0.9.

None of these metrics is a unit test of the refund tools. Five of them ask Nemotron for a judgment. Tool Correctness does not, in the configuration this project uses.

## 1. Task Completion

**What it is meant to measure.** Whether the agent accomplished the refund task described in the supplied task text.

**Implementation.** DeepEval `TaskCompletionMetric`. `requires_trace = True` (`deepeval/metrics/task_completion/task_completion.py`).

**Constructor in `eval_all.py`.** `threshold=0.8`, `model=eval_model`, `task=SUCCESSFUL_TASK_DESCRIPTION`, `include_reason=True`. Async mode stays at the library default `True` until stage 2 forces it off.

The combined-runner task text (`eval_all.py`) says: ask for a missing username; identify the customer and purchases; reject purchases older than 30 days or in the future; refund only requested items that were purchased; do not issue a ticket when the customer or item is missing; explain a refusal or report the ticket and amount; answer information-only requests without a ticket.

The standalone script `evaluations/task_completion.py` uses a longer seven-rule text and tells the judge to use the full trace, including tool results. Same class, same threshold, different rubric.

**Evidence the metric requires.** If `_trace_dict` is a dictionary, the metric extracts a task and an outcome from that trace and asks the judge for a verdict. If `_trace_dict` is missing, it falls back to `input`, `actual_output`, and `tools_called`. That fallback is the deprecated non-trace path inside the same class.

**How AgentEval supplies it.**

- Stage 1 supplies the callback trace, with tool outputs that `on_tool_end` recorded, and with `actual_output` equal to the string form of the graph state.
- Stage 2 supplies the formatted answer sentence and tool names plus arguments, and no trace. The fallback path runs.

**Score.** `_calculate_score` returns the verdict number. With `strict_mode` it would return 0 when the verdict is below the threshold. This project does not enable strict mode. Pass is `score >= 0.8` and no metric error.

**Used correctly?** The class is the right DeepEval metric, and stage 1 gives it the trace it asks for. Stage 2 measures the same object again on weaker evidence and that second result is the one that is saved. The two task texts also mean a standalone script and `eval_all.py` are not the same rubric.

**False results.**

- Stage 2 can pass a fluent answer that the trace would have contradicted, because tool outputs are absent. It can also fail a correct run because the evidence of the tool result is missing.
- The 30-day rule is in the task text. The tools do not enforce it, so the judge is scoring model behavior against a policy the code does not check.
- The verdict is one sample from Nemotron. Temperature is 0 on the judge client, but the score is still a model judgment.

## 2. Step Efficiency

**What it is meant to measure.** Whether the traced steps were an efficient way to complete the task.

**Implementation.** DeepEval `StepEfficiencyMetric`. `requires_trace = True` (`deepeval/metrics/step_efficiency/step_efficiency.py`).

**Constructor.** `threshold=0.8`, `model=eval_model`, `include_reason=True`. No custom task string. Async mode defaults to `True` until stage 2.

**Evidence.** The metric extracts a task from `_trace_dict`, then asks the judge for an efficiency verdict over that trace. There is no non-trace fallback that still scores the steps. A missing trace is sent to the judge as an empty trace, and the judge's reason in the saved run is that no execution trace was provided.

**How AgentEval supplies it.** Stage 1 supplies the callback trace. Stage 2 supplies an `LLMTestCase` with `_trace_dict` unset.

**Score.** The verdict's `score` is stored directly (strict mode would zero a below-threshold verdict; strict mode is off). Pass is `score >= 0.8`.

**Used correctly?** Only in stage 1. Stage 2 cannot see the steps, so a failing score there does not mean the agent took wasteful steps. It means the metric was asked to judge a test case that has no trace.

**False results.**

- **False failure, verified for the saved stage 2 artifact.** Every Step Efficiency reason in that file reports a missing trace, and the recorded average is 0.00. That number is not a measurement of the agent's path.
- Stage 1 can still be wrong because the judge decides efficiency, and the serialized trace omits status and timestamps. A retried or errored step can be hard to see.
- `evaluations/step_efficiency.py` does not pass `AsyncConfig`, so its iterator uses DeepEval's default `run_async=True`. That script is not the same execution mode as `eval_all.py`.

## 3. Plan Quality

**What it is meant to measure.** Whether a plan extracted from the trace is a good plan for the task.

**Implementation.** DeepEval `PlanQualityMetric`. `requires_trace = True` (`deepeval/metrics/plan_quality/plan_quality.py`).

**Constructor.** `threshold=0.8`, `model=eval_model`, `include_reason=True`. Default `async_mode=True` until stage 2.

**Evidence.** The metric asks the judge to extract a plan from the serialized trace, then, only if that plan has at least one step, asks a second time for a quality score. The extraction prompt is built with `template_class="PlanAdherenceMetric"`. That is the installed library's own template choice, not an AgentEval setting.

**How AgentEval supplies it.** Stage 1 supplies the callback trace. The agent never writes a separate plan object. Any plan must be text the judge finds inside spans. Stage 2 has no `_trace_dict`.

**Score.** Verified in both `measure` and `a_measure`:

```text
if len(agent_plan.plan) == 0:
    self.score = 1
    self.reason = "There were no plans to evaluate within the trace..."
```

The quality judge is skipped. `1 >= 0.8`, so the case **passes**. When a plan exists, the score is the quality verdict.

**Used correctly?** The class is the documented DeepEval metric, and the empty-plan branch is DeepEval's behavior, not a local patch. Using it on this agent is misleading. This agent has no planner. A perfect score here means "no plan was extracted," which includes "there was no trace to extract from."

**False results.**

- **False pass, verified in the library and in the saved stage 2 artifact.** All Plan Quality reasons in that file are the empty-plan sentence, and the recorded average is 1.00.
- Stage 1 can take the same branch if the extractor returns an empty list. Whether the stage 1 traces actually contain a plan was **not** re-run. The extractor is a model call, so a missing trace is not the only way to get an empty plan.
- A real but bad plan is the only path that can score below 1. An agent that never plans is rewarded.

## 4. Plan Adherence

**What it is meant to measure.** Whether the agent followed the plan that was extracted from the trace.

**Implementation.** DeepEval `PlanAdherenceMetric`. `requires_trace = True` (`deepeval/metrics/plan_adherence/plan_adherence.py`).

**Constructor.** `threshold=0.8`, `model=eval_model`, `include_reason=True`.

**Evidence and score.** Same two-step shape as Plan Quality. If `len(agent_plan.plan) == 0`, the score is hardcoded to `1` with the same "no plans to evaluate" reason, and the adherence judge is skipped. Otherwise the score is the adherence verdict. Pass is `score >= 0.8`.

**How AgentEval supplies it.** Stage 1 supplies the trace. Stage 2 does not. `evaluations/plan_adherence.py` sets `AsyncConfig(run_async=False)`. `evaluations/plan_quality.py` does not, so the two standalone scripts do not even share an execution mode.

**Used correctly?** Same conclusion as Plan Quality. Adherence cannot be judged when no plan was extracted, and the library scores that situation as perfect.

**False results.**

- **False pass, verified** for the empty-plan branch and for the saved stage 2 file (average 1.00, empty-plan reasons).
- An agent that ignores its own reasoning can still pass whenever extraction returns no steps.
- Stage 1 and stage 2 can disagree because they see different evidence. The saved number is stage 2.

## 5. Argument Correctness

**What it is meant to measure.** Whether each tool call's arguments were appropriate for the user request.

**Implementation.** DeepEval `ArgumentCorrectnessMetric` (`deepeval/metrics/argument_correctness/argument_correctness.py`). It does not set `requires_trace`. It does not read the callback trace.

**Constructor in `eval_all.py`.** `threshold=0.8`, `model=eval_model`, `include_reason=True`, `async_mode=False`.

**Evidence.** `input` and `tools_called`. Expected tools are not an input to this metric. Tool outputs are not compared. `eval_all.py` and `evaluations/argument_correctness.py` both pass name and arguments only.

**How AgentEval supplies it.** Only stage 2, from `AIMessage.tool_calls` after the graph returns. The standalone script does the same and also calls `dataset.add_test_case`, so it appends to the in-memory dataset. It does not pass `expected_tools`. The callback is attached, and this metric ignores it.

**Score.** If `tools_called` is empty, the score is `1.0` and the reason is `"No tool calls provided"`. Otherwise the judge writes one verdict per call, and `_calculate_score` uses `score_qag_verdicts` with a passing verdict of `YES`. The score is the fraction of calls judged correct. Pass is `score >= 0.8`. With five calls, four correct calls score 0.8 and pass; three score 0.6 and fail.

**Used correctly?** Yes, as a single-turn argument check, with two important limits. It never sees whether the tool succeeded or what it returned. A run that should have called a tool and did not call any scores 1.0. Tool Correctness is the metric that compares against `expected_tools`.

**False results.**

- **False pass** when the agent skips every tool, including a refund that should have used tools.
- **False pass** when arguments look reasonable but the tool output shows the call was useless or wrong.
- **False failure or pass** from the judge disagreeing about an optional argument such as a date.
- A call that failed schema validation still sits in `AIMessage.tool_calls`, so stage 2 can ask the judge to score arguments for a call the trace never recorded as completed.

## 6. Tool Correctness

**What it is meant to measure.** Whether the tools the agent called match the tools the golden expected.

**Implementation.** DeepEval `ToolCorrectnessMetric` (`deepeval/metrics/tool_correctness/tool_correctness.py`). Not trace-based. Not an LLM comparison in this project's configuration.

**Constructor in `eval_all.py`.** `threshold=0.9`, `model=eval_model`, `include_reason=True`, `evaluation_params=[ToolCallParams.INPUT_PARAMETERS]`.

Defaults that the combined runner does not change: `should_exact_match=False`, `should_consider_ordering=False`, `available_tools` unset. The model argument is stored, and the score path below does not call it. The reason text is generated by the metric's own string builder. The judge is used only when `available_tools` is set, for a separate tool-selection score. This project never sets `available_tools`, so selection score is fixed at 1 with the reason that no available tools were provided.

**Standalone script.** `evaluations/tool_correctness.py` uses `threshold=0.8` and does **not** pass `evaluation_params`. The library default compares tool name and type only. Arguments can be wrong and the standalone script can still pass. The combined runner is stricter, and it uses a higher threshold.

**Evidence.** `tools_called` and `expected_tools`. Goldens in `evaluations/dataset.py` supply expected name and input parameters. They do not supply expected outputs. Actual outputs are not copied into the test case.

**How AgentEval supplies it.** Stage 2 only. Each `AIMessage.tool_calls` entry becomes `ToolCall(name, input_parameters)`. Completion order in the trace is not what this metric sees; it sees calls in message order, including calls whose tool execution later failed.

**Score.** Because ordering and exact match are off, `_calculate_score` uses `_calculate_non_exact_match_score`. For each expected tool it finds an unused called tool with the same name and type, then multiplies by `_compare_dicts` on the arguments:

- equal dictionaries score 1
- otherwise the score is the fraction of the union of keys whose shared keys have equal values
- nested dictionaries are compared the same way
- extra called tools do not reduce the score
- missing expected tools reduce it
- if both lists are empty, the score is 1
- if expected tools are empty and the agent called something, the score is 0

The final score is `min(calling_score, selection_score)`. Selection is 1 here, so the calling score is the result. Pass in `eval_all.py` requires `score >= 0.9`.

`ToolCallParams.OUTPUT` is never enabled. Output mismatches cannot fail this metric.

**Used correctly?** The combined runner uses the metric in its deterministic, non-exact, parameter-aware mode. That is a real comparison of names and arguments against the goldens. It is not a check that the tool result was right, and the 0.9 threshold plus partial dictionary credit can pass a call whose arguments are only mostly the same.

**False results.**

- **False pass** when the name and arguments match the golden but the tool returned an error, returned 0, or issued a ticket the policy forbids. `issue_refund_ticket` returns a success string for any schema-valid user and integer.
- **False pass** when one extra or wrong argument shares the other keys. Partial key overlap scores above 0 and can stay at or above 0.9.
- **False failure** when the agent calls the right tool with an equivalent argument shape the golden did not spell the same way.
- Order is ignored, so a reversed but otherwise matching sequence still passes.
- The standalone script answers a different question (names only, threshold 0.8) from `eval_all.py`.

## 7. Answer Correctness

**What it is meant to measure.** Whether the user-facing answer is logically the same decision as the golden's expected answer.

**Implementation.** DeepEval `GEval`, `name="Answer Correctness"` (`deepeval/metrics/g_eval/g_eval.py`). This is a custom rubric on the generic G-Eval metric, not a class named `AnswerCorrectnessMetric`.

**Constructor in `eval_all.py`.** Threshold 0.8, `verbose_mode=True`, model `eval_model`, parameters `INPUT`, `ACTUAL_OUTPUT`, `EXPECTED_OUTPUT`, and three steps: logical equivalence, check eligibility and amounts, accept different wording when the decision matches.

`evaluations/answer_correctness.py` uses the same class and threshold and a **five-step** rubric. That rubric also mentions asking for a missing username, explaining ineligible refunds, not claiming success without evidence, and answering non-refund requests normally. A standalone answer run is not the same rubric as the combined runner. The saved single-metric file `.latest_test_run.json` uses the five-step rubric.

Because `evaluation_params` is set, `GEval.requires_trace` is false. The metric reads the three test-case fields. It does not read the trace.

**Evidence.** User text, formatted answer string, and golden expected prose. Tool calls are not an evaluation parameter.

**How AgentEval supplies it.** `format_answer` sends the last assistant text to a second Groq call with a JSON schema and no callback. `eval_all.py` then stores `structured_response.answer`, not the raw graph message and not the `conversation` flag. The standalone script does the same.

**Score.** With no rubric object, `get_score_range` returns `(0, 10)`. The judge returns an integer score and a reason. `measure` stores `(score - 0) / 10`. A judge score of 8 becomes 0.8 and passes. A judge score of 7 becomes 0.7 and fails.

Nemotron does not implement `generate_raw_response`. G-Eval first tries a log-probability-weighted score, hits `AttributeError`, and uses the schema fallback in `generate_rubric_score` (`deepeval/metrics/utils/decision.py`). **Verified:** Answer Correctness is one sampled integer, not a weighted blend of token probabilities. `no_log_prob_support` returns false for this custom class, so the code does attempt the raw-response path and then catches the missing method. That attempt is not an API call.

**Used correctly?** The metric is applied to the user-facing sentence, which matches its parameters. The second formatting call can change wording before the judge sees it, and that call is outside the trace. The three-step combined rubric is thinner than the five-step script.

**False results.**

- **False pass** when the sentence matches the golden but the tools did not do what the sentence claims. This metric never sees tool outputs.
- **False failure** when `format_answer` drops a detail the golden expected, or the judge treats equivalent wording as different.
- **False pass or failure** because the score moves in steps of 0.1 and the threshold sits on 0.8.
- The 30-day decision in the expected answer depends on the live clock in `get_today_date` and on dates stored as unpadded strings. A later calendar day can make a previously correct answer look wrong. **Unresolved for a specific future date;** the clock dependence is verified in the tool and the data.

## Four trace metrics, two stages

| | Stage 1, iterator | Stage 2, `evaluate()` |
| --- | --- | --- |
| When | After each `agent.invoke`, before `format_answer` | After every golden has a formatted answer |
| Task, Step, Plan Quality, Plan Adherence | Measured on `_trace_dict` | Measured again on the untraced `LLMTestCase` |
| Argument, Tool, Answer | Not in the iterator metric list | Measured once |
| Async mode | Trace metrics stay `async_mode=True` and call `a_measure` | `execute_test_cases` sets `async_mode=False` on the same objects |
| What is saved | Overwritten when stage 2 resets the run | This is the persisted report |

**Verified.** The four trace metrics are evaluated twice, on different evidence, whenever `eval_all.py` runs without `--remaining-only`. The counts are not two copies of the same result. Stage 2 is the file that remains.

Argument Correctness, Tool Correctness, and Answer Correctness run once in that full path. They never receive the trace.

## Callback, failed tools, and `format_answer`

`CallbackHandler` (`deepeval/integrations/langchain/callback.py`) is constructed once per invoke. The project does not pass metrics into the handler and does not call `update_current_trace`, so `Trace.expected_output` and `expected_tools` stay unset.

`on_tool_end` stores the tool output on the span and appends a `ToolCall` that includes that output to the parent span and to `trace.tools_called`. That list is what stage 1 can see. Stage 2 never copies it.

`on_tool_error` sets the span status to `ERRORED` and stores `str(error)`, then calls `exit_current_context` **without** an exception. `exit_current_context` (`deepeval/integrations/langchain/utils.py`) sets status to `SUCCESS` whenever `exc_type` is missing. **Verified:** a tool error observed by this callback can finish with status `SUCCESS` while the error string is still present. `on_tool_end` does not run, so `trace.tools_called` omits that call.

LangChain's `BaseTool.run` calls `on_tool_error` and re-raises (`langchain_core/tools/base.py`). LangGraph's `ToolNode` turns a `ValidationError` into `ToolInvocationError`, and `_default_handle_tool_errors` returns an error message for that type instead of aborting the graph (`langgraph/prebuilt/tool_node.py`). The model can then see an error string and continue. `eval_all.py` still records the original `AIMessage` tool call. The handler has `on_llm_error` and no `on_chain_error`. `eval_all.py` has no `try/except` around `agent.invoke`. An exception that leaves the graph aborts the script before `evaluate()`.

A tool that returns a normal string is recorded as a successful tool end. `issue_refund_ticket` returns a success string for a schema-valid user and integer, including a zero or negative amount, and it does not store a ticket. That looks successful in the trace because the tool said it succeeded. That is tool behavior, separate from the status overwrite.

`format_answer` (`agent/agent.py`) calls `json_model.invoke` with no callbacks after `agent.invoke` has returned. **Verified:** the formatting call is outside the callback trace. The trace output is the raw graph state. The judged answer is a later rewrite of the last assistant text. If formatting throws, the golden produces no test case and the script stops.

## Does `NemotronEvalModel` match DeepEval 4.3.1?

**Verified: the path these metrics use is implemented.**

`DeepEvalBaseLLM` requires `load_model`, `generate`, `a_generate`, and `get_model_name`. `NemotronEvalModel` implements all four. `generate(prompt, schema=None)` appends the JSON schema to the prompt, sets `response_format` to `json_object`, parses with the schema, retries once after `JSONDecodeError` or `ValidationError`, and rewrites a one-object `Verdicts` payload into `{"verdicts": [data]}`. `a_generate` follows the same shape.

`generate_with_schema` on the base class calls `generate(..., schema=schema)`. For a non-native model, `generate_with_schema_and_extract` (`deepeval/metrics/utils/generation.py`) keeps the return value. `initialize_model` treats a custom `DeepEvalBaseLLM` as non-native. Nemotron returns a validated schema instance, and the extractor accepts that instance. This is the path Task Completion, Step Efficiency, both plan metrics, Argument Correctness, and the G-Eval fallback use.

**Verified gaps, none of which were papered over by calling the API.**

- `__init__` does not call `super().__init__`. The base fields `self.name` and `self.model` are never set. Metrics in this project call `get_model_name`, which returns `self.model_name`, so the displayed judge name still works.
- `supports_json_mode`, `supports_structured_outputs`, and `supports_log_probs` stay `None` because the base implementations return `None` and this class does not override them. The class still sends `json_object` from its own `generate`.
- `batch_generate` is the base `NotImplementedError`. These metrics do not call it.
- The `Verdicts` rewrite only handles one specific shape. A different mismatch fails validation and retries once.
- G-Eval does not get log-probability weighting, as described under Answer Correctness.

**Unresolved.** Whether NVIDIA's `json_object` mode returns schema-valid JSON for every metric schema. The code retries once and then raises. That path was not executed.

## Individual scripts are not `eval_all.py`

| Script | Difference that changes the score's meaning |
| --- | --- |
| `task_completion.py` | Longer task text. Iterator only, `run_async=False`. No `format_answer`. |
| `step_efficiency.py` | Iterator only. `run_async` left at DeepEval's default `True`. |
| `plan_quality.py` | Iterator only. `run_async` default `True`. |
| `plan_adherence.py` | Iterator only. `run_async=False`. |
| `argument_correctness.py` | Builds test cases, `async_mode=False`, no `expected_tools`, appends with `add_test_case`. |
| `tool_correctness.py` | Threshold 0.8 and name-only matching. `eval_all.py` uses 0.9 and compares arguments. |
| `answer_correctness.py` | Five evaluation steps. `eval_all.py` uses three. |

The six standalone modules execute on import. Only `eval_all.py` is guarded by `if __name__ == "__main__"`.

## Weaknesses that change how a number should be read

1. Plan Quality and Plan Adherence pass at 1.0 when no plan is extracted. The saved full run took that branch. Those 1.00 averages are not evidence of a good plan or of following one.
2. The persisted full report is stage 2. Step Efficiency at 0.00 in that report means the trace was missing, not that every step was inefficient.
3. Task Completion in that same report is the no-trace fallback: user text, formatted answer, and tool names and arguments.
4. Tool outputs never reach stage 2. Argument Correctness, Tool Correctness, and Answer Correctness cannot see them. Tool Correctness also does not enable output comparison.
5. The four trace metrics are scored twice on different evidence, and only the second score is kept. Stage 1 still calls the judge.
6. A failed tool span can be marked `SUCCESS` after `on_tool_error`. The graph can continue with an error message. The stage 2 tool list still contains the call the model attempted.
7. `format_answer` is a second model call outside the trace, and the metrics judge its `answer` field.
8. Tool Correctness can pass on partial argument overlap, ignores order and extra calls, and ignores outputs. The standalone script ignores arguments entirely.
9. Argument Correctness passes at 1.0 when the agent calls no tools.
10. Answer Correctness moves in tenths, uses a shorter rubric in the combined runner, and does not see tools.
11. The refund policy used by the task text and the answer rubric is not enforced by the tools. A metric can praise or blame a decision the code did not check.
12. Goldens that depend on "today" will not mean the same thing on a later day. Judge scores are sampled model output even at temperature 0. Cache writes are off, so a rerun does not reproduce the saved file by itself.

## Unresolved questions

- What Plan Quality, Plan Adherence, Task Completion, and Step Efficiency would score if only stage 1 were saved. The code path is verified. The stage 1 numbers were not produced or read from a stage 1 file during this inspection.
- Whether a stage 1 trace for this agent ever contains text the plan extractor would turn into a non-empty plan. That extractor is a live model call and was not run.
- Whether every LangGraph failure mode emits `on_tool_error`, or whether some failures skip the callback entirely. The validation-error path above was read. Other failure modes were not executed.
- Whether `format_answer` systematically changes a decision or only the wording. That requires comparing raw and formatted text on a run.
- Whether NVIDIA always returns JSON that matches each DeepEval schema beyond the one `Verdicts` special case.
- The exact pass or fail of any particular golden on any later day. Date-sensitive expected answers and judge sampling make that a new measurement, not a fact in the source.
