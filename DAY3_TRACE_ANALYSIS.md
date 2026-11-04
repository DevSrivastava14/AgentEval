# Day 3 trace analysis

Read-only inspection of how a refund-agent run is traced and which of that evidence each metric receives. No evaluation was run, the agent was not executed, and no model API was called. Application code, tests, dependencies, configuration, and the existing progress and metric documents were not changed. Day 3 is not marked complete.

Sources: `agent/agent.py`, `agent/tools.py`, `agent/prompts.py`, `evaluations/eval_all.py`, and the installed DeepEval 4.3.1, LangChain, and LangGraph packages. The Day 2 metric reference describes how each metric scores. This document describes the evidence those scores are allowed to see.

## How to read the labels

- **Verified.** Read from the named function in this checkout.
- **Unresolved.** The code path is identified. A live run would be required to see the concrete text, and no run was made.

## 1. Execution lifecycle

`eval_all.py` is the path that both invokes the agent and grades it. One golden goes through the steps below. The project does not install a second tracing framework.

1. **Golden is selected.** The full path uses `dataset.evals_iterator(..., async_config=AsyncConfig(run_async=False))`. `--remaining-only` iterates `dataset.goldens` and never asks that iterator to grade a trace. `evaluations/eval_all.py`, `main`.

2. **A new conversation thread is created.** `agent.invoke` receives `configurable.thread_id` set to a new UUID and `callbacks: [CallbackHandler()]`. The handler is constructed with no name, tags, metrics, or `thread_id`. The LangGraph checkpoint id and DeepEval's trace `thread_id` are different fields. The checkpoint id is not copied onto the trace. `CallbackHandler.__init__` and `_ensure_trace` in `deepeval/integrations/langchain/callback.py`.

3. **The compiled graph runs.** `create_agent` in `agent/agent.py` builds a LangGraph graph: a model node, a tools node, and `InMemorySaver`. The system prompt in `agent/prompts.py` is supplied to `create_agent`. It is not a span of its own. It is prepended to model calls by the graph. The graph loops: model, then tools if the model requested any, then model again, until the latest `AIMessage` has no tool calls. `langchain/agents/factory.py`, `_make_model_to_tools_edge`.

4. **Several tool calls in one model turn can run at the same time.** Pending tool calls become `Send("tools", [tool_call])` entries. `ToolNode._func` maps those calls through `get_executor_for_config`, which yields a `ContextThreadPoolExecutor`. `langgraph/prebuilt/tool_node.py` and `langchain_core/runnables/config.py`.

5. **DeepEval spans are opened from LangChain callbacks.** `CallbackHandler` does not create a trace in `__init__`. The first callback calls `_ensure_trace`. The outermost chain becomes an agent span. Nested LangGraph nodes become custom spans. A chat-model call becomes an LLM span. A tool execution becomes a tool span. Parentage follows LangChain's `parent_run_id`, not whichever span happens to sit in the context variable. `callback.py`, `on_chain_start`, `_ctx`.

6. **The root chain ends.** `on_chain_end` stores the graph return value on the root span and on `trace.output`. That value is the graph state, including the message list. It is not the later formatted answer.

7. **`format_answer` runs outside the trace.** `agent/agent.py` calls `json_model.invoke` with no callbacks. It returns an `Answer` with `answer` and `conversation`. `eval_all.py` keeps `structured_response.answer` and discards `conversation`.

8. **Stage 1 grades the trace after the loop body returns.** This ordering comes from the generator, not from a line placed before `format_answer`. `execute_agentic_test_cases_from_loop` yields the golden, and the code that reads `current_trace_context` runs when `eval_all.py` asks for the next golden (`deepeval/evaluate/execute/loop.py`, the `yield golden` inside the sync iterator). By then `format_answer` has already run, but it did not receive the callback, so it does not add a span. The four trace metrics are then measured. Because `format_answer` is after the invoke and before the generator resumes, a formatting exception prevents that golden's stage 1 measurement and stops the runner. `eval_all.py` has no `try/except`.

9. **Stage 2 builds a new test case and grades all seven metrics.** The case has the golden input, the formatted answer, the golden expected prose, and tool name plus arguments taken from `AIMessage.tool_calls`. It has no `_trace_dict` and no tool output. `deepeval.evaluate()` resets the run manager, so the file that remains is this untraced stage. Verified in Day 2 from `deepeval/evaluate/evaluate.py` and left unchanged here.

10. **`--remaining-only` still attaches the callback, and nothing reads the trace.** The handler records spans during `agent.invoke`. The iterator that would measure them is skipped.

`run_conversation()` in `agent/agent.py` uses the same graph and `format_answer`, and it passes no `CallbackHandler`. An interactive run produces no DeepEval trace.

## 2. What the callback records

| Event | Callback | What is stored |
| --- | --- | --- |
| Outermost graph start | `on_chain_start` with `parent_run_id is None` | Agent span. `input` is the invoke payload. `trace.input` is that same payload. |
| Nested LangGraph node | `on_chain_start` with a parent | Custom `BaseSpan`. `input` is that node's inputs. |
| Chat model start | `on_chat_model_start` | LLM span. `input` is the converted message list. Model and provider are taken from metadata when present. A second start for the same `run_id` is ignored. |
| Chat model end | `on_llm_end` or `on_chat_model_end` | `LlmOutput(role="AI", content, tool_calls)`. Each tool call keeps `name`, `args`, and `id`. Token counts are stored when the response metadata has them. A second end is ignored once `end_time` is set. |
| Model error | `on_llm_error`, `on_chat_model_error` | Sets `status=ERRORED` and `error`. Then calls `exit_current_context` without the exception. |
| Tool start | `on_tool_start` | Tool span. `input` is LangChain's `inputs` dict. The tool docstring is not copied. `description` stays unset. |
| Tool end | `on_tool_end` | Span `output` is the tool return value. A `ToolCall` with name, output, and input parameters is appended to the parent span and to `trace.tools_called`. |
| Tool error | `on_tool_error` | Sets `status=ERRORED` and `error`, then calls `exit_current_context` without the exception. `on_tool_end` does not run, so this call is not appended to `trace.tools_called`. |
| Chain end | `on_chain_end` | Span `output`, and for the root also `trace.output`. |
| Chain error | none | `CallbackHandler` defines no `on_chain_error`. |

`enter_current_context` (`deepeval/integrations/langchain/utils.py`) creates every span with `status=SUCCESS` before the work finishes. `exit_current_context` sets `SUCCESS` again whenever it is called without `exc_type`. Both error callbacks forget to pass the exception into that exit, so the status written by the error callback is replaced.

There is no callback field for an HTTP retry. A Groq retry that stays inside one model invocation is not a separate span. A later graph turn is a new model span, which is another agent step, not a record that the previous call was retried.

Streaming tokens would be stored on `llm_span.token_intervals` by `on_llm_new_token`. This project uses a normal invoke, not a token stream. Whether Groq emits that callback during `invoke` was not executed.

## 3. Span and trace fields

`deepeval/tracing/types.py`

**Trace.** `uuid`, `status`, `root_spans`, `start_time`, `end_time`, `name`, `tags`, `metadata`, `thread_id`, `user_id`, `input`, `output`, `metrics`, `tools_called`, `expected_tools`, `expected_output`, `context`.

For this project the handler leaves `name`, `tags`, `metadata`, `thread_id`, and `user_id` empty, because `CallbackHandler()` is called with none of them. `expected_output` and `expected_tools` stay `None` because nothing calls `update_current_trace`. `tools_called` contains only tools that reached `on_tool_end`.

**Agent span.** The root. `available_tools` and `agent_handoffs` stay empty. The callback never copies the four refund tools onto the agent span.

**Custom span.** One per nested chain, including the model node and the tools node. Fields are the base fields: name, input, output, status, error, children.

**LLM span.** `model`, `provider`, `input` messages, `output` as `LlmOutput`, token counts. Prompt alias, version, and commit are unset. The commented fields in `LlmSpan` for input tools and invocation parameters are not populated.

**Tool span.** `name`, `input`, `output`, `description` (unset), `error`.

**DeepEval `ToolCall`.** `name`, `type` (default function), `description`, `reasoning`, `output`, `input_parameters`. The callback fills name, output, and input parameters. `reasoning` stays empty. Stage 2 builds a smaller `ToolCall` with only name and `input_parameters`.

### Serialization used by the trace metrics

Stage 1 does not hand the live span objects to the judge. `execute_agentic_test_cases_from_loop` sets `_trace_dict` from `create_nested_spans_dict(current_trace.root_spans[0])` (`loop.py`). Only the first root span is included.

`create_nested_spans_dict` (`deepeval/tracing/tracing.py`) copies the API span and then removes `uuid`, `trace_uuid`, `parent_uuid`, `start_time`, `end_time`, `status`, `llm_test_case`, `metrics_data`, `metric_collection`, and `metadata`. It also drops every field whose value is `None`. Children are nested under `children`.

What remains for a normal run: span name, type, input, output, tool calls that were appended, model and provider on LLM spans, the child tree, and `error` when that field is not `None`. Status and timestamps do not remain.

A tool error is a verified example of `error` surviving. `on_tool_error` sets `tool_span.error = str(error)` and then calls `exit_current_context` with no `exc_type` (`callback.py`). The no-exception branch of `exit_current_context` (`utils.py`) replaces `status` with `SUCCESS` and does not assign `error`, so the string stays on the same span object. `remove_span` only deletes that object from `active_spans`. The object remains in its parent's `children`. `create_nested_spans_dict` copies `BaseApiSpan.error` (`tracing/api.py`) and its removal list does not include `error`. It drops keys whose value is `None`. A non-empty `str(error)` is not `None`, so the serialized tool span still contains the error string and does not contain the status.

## 4. The tree this agent can produce

This agent has no planner and no plan object. `create_agent` does not add a planning node. A "plan" can only be prose inside a model message. The plan metrics ask a judge to find plan steps anywhere in the serialized tree (`PlanQualityMetric._extract_plan_from_trace`). If that list is empty, the score is `1` and the real judge is skipped. That rule is in the metric, not in the tracer. The tracer's contribution is that it never stores a plan attribute for the extractor to find.

A completed tool-using turn has this shape:

```text
agent span                         invoke input, graph-state output
  custom span                      model node
    llm span                       messages in, AIMessage content and tool_calls out
  custom span                      tools node
    tool span                      one per tool that started
    tool span
  custom span                      model node again
    llm span                       final assistant message, no tool_calls
```

The exact node names LangGraph emits were not captured from a live trace. The parent rules that produce this shape are verified.

The root output is the checkpoint state. Its `messages` list is the most complete record the process already has: user message, each `AIMessage` with `tool_calls`, each `ToolMessage` with `tool_call_id`, `name`, `content`, and `status`, and the final assistant message. Stage 1 stringifies that state into `actual_output` and also nests it on the root span. Stage 2 does not pass it to any metric. It reads `tool_calls` off the AI messages and ignores `ToolMessage`.

## 5. Metric-to-evidence mapping

Stage 1 measures the four trace metrics on one test case built in `loop.py`:

- `input`: the golden's user text
- `actual_output`: `str(current_trace.output)`, the graph state
- `tools_called`: `current_trace.tools_called`, completed tools only, with outputs
- `expected_output`: `None`
- `expected_tools`: `None`
- `_trace_dict`: serialized first root span

The golden's expected answer and expected tools are not copied onto that trace. Span-level metrics are not set, so the depth-first walk does not grade child spans. The four metrics run once, at trace level.

Stage 2 measures all seven metrics, or only the last three with `--remaining-only`, on the `LLMTestCase` built in `eval_all.py`.

| Metric | Stage 1 evidence | Stage 2 evidence | Can it see a failed tool? | Can it see that a refund was valid? |
| --- | --- | --- | --- | --- |
| Task Completion | See "Stage 1 Task Completion, argument by argument" below. The verdict uses the constructor rubric and an outcome extracted from the serialized trace only. | No trace. Fallback extraction uses user text, formatted `answer`, and tool name plus arguments. Tool outputs are absent. | Stage 1's trace JSON includes a failed tool span's `error` string. It does not include span status. The graph state is inside that same JSON as the root span output. Stage 2 cannot see the tool result. | Only if the judge infers it from text. No validity field exists. |
| Step Efficiency | Serialized trace. | No trace. The saved stage 2 reasons say the trace was missing. | Same limit as Task Completion for stage 1. Stage 2 has no steps to judge. | No. |
| Plan Quality | The judge searches the serialized trace for plan steps. There is no plan field. | No trace, so extraction has nothing to read. An empty plan scores `1`. | Not as a status. A plan is not required to mention tool failure. | No. |
| Plan Adherence | Same trace and the same empty-plan rule. | Same empty-plan pass. | Same as Plan Quality. | No. |
| Argument Correctness | Not measured. | User text and tool name plus arguments from `AIMessage.tool_calls`, including a call whose execution failed. No outputs. | No. A failed call is still an argument list. | No. |
| Tool Correctness | Not measured. | Those same name and argument pairs, compared with `golden.expected_tools`. `INPUT_PARAMETERS` is on. Output comparison is off. Threshold 0.9. | No. A call that never ran still counts if the model requested that name and those arguments. | No. Matching arguments are not a valid refund. |
| Answer Correctness | Not measured. | User text, formatted `answer`, and `golden.expected_output`. | No. | Only by comparing sentences. The formatting call can change the sentence before the judge sees it. |

### Stage 1 Task Completion, argument by argument

`build_metrics` constructs `TaskCompletionMetric(threshold=0.8, model=eval_model, task=SUCCESSFUL_TASK_DESCRIPTION, include_reason=True)` (`evaluations/eval_all.py`). It does not pass `eval_mode`. DeepEval's default is `llm` (`deepeval/config/eval_mode.py`, `DEFAULT_EVAL_MODE`). It also leaves `async_mode` at its default `True`, so stage 1 calls `a_measure`, not the synchronous `measure` (`task_completion.py`).

The iterator then calls `_execute_metric` with one `LLMTestCase` (`loop.py`, the trace-level case built just before `_execute_metric`):

| Test-case field | Value stage 1 assigns | What Task Completion does with it on the trace path |
| --- | --- | --- |
| `input` | `golden.input`, the user text | Not passed to either prompt. The user text can still sit inside `_trace_dict`, because the root span input is the invoke payload. |
| `actual_output` | `str(current_trace.output)`, the graph state, when the trace has output | Not passed to either prompt. That same graph state is the root span's `output` inside `_trace_dict`, so the extraction prompt can see it as part of the trace JSON. |
| `expected_output` | `current_trace.expected_output`, which stays `None` | Not read. `task_completion.py` never references `expected_output`. This is not the golden's expected answer. |
| `tools_called` | `current_trace.tools_called`, completed tools only | Not passed to either prompt. Those calls are also nested in the trace JSON. |
| `expected_tools` | `None` | Not read. |
| `_trace_dict` | `create_nested_spans_dict(current_trace.root_spans[0])` | This is the only case payload the trace path sends to the judge. |

`a_measure` then does two judge steps.

1. `_a_extract_task_and_outcome` sees a dict in `_trace_dict`, so it calls the prompt `extract_task_and_outcome_from_trace` with `trace_json` only. The non-trace prompt `extract_goal_and_outcome`, which receives `input`, `actual_output`, and `tools_called`, is not used. The returned pair is an extracted task and an extracted outcome.

2. Because `task=` was provided, `_is_task_provided` is true and `self.task` is `SUCCESSFUL_TASK_DESCRIPTION`. The condition `self.task is None or not self._is_task_provided` fails, so the extracted task is discarded. `_a_generate_verdicts` calls `generate_verdict` with `task=self.task` and `actual_outcome=self.outcome`. The score is that verdict (`_calculate_score`). `strict_mode` is false, so the verdict is not forced to 0.

The task argument is the refund rubric in `SUCCESSFUL_TASK_DESCRIPTION`. The golden expected answer is `golden.expected_output`, and stage 1 never assigns it to this metric. Answer Correctness is the metric that receives that golden text, and only in stage 2.

## 6. What each tool outcome looks like in source

These are the shapes the code produces. They are not captured samples.

### Completed tool

`on_tool_start` opens a tool span. The tool returns. `on_tool_end` sets `output` and appends a `ToolCall` with that output to `trace.tools_called`. `exit_current_context` sets status `SUCCESS`. The graph also appends a `ToolMessage` whose `status` is the tool's own status, normally success.

`get_user_purchase_history` returns either the user's item dict or `{"status": "there was no username found"}`. Both are normal returns. A missing user is a completed tool with a status string, not a callback error.

`calculate_right_refund` returns a sentence, `the value of the refund is: <total>`, or the same missing-user dict. A total of `0` is still a completed return. The annotation says `dict`. The success path returns a string.

`get_today_date` returns `date.today().isoformat()`. That is a completed tool whose value changes with the clock.

### Failed inside the tool, then swallowed by the graph

`BaseTool.run` calls `on_tool_error` and re-raises (`langchain_core/tools/base.py`). For a schema `ValidationError`, `ToolNode._execute_tool_sync` wraps it in `ToolInvocationError`. The default handler returns a `ToolMessage` with `status="error"` and does not fail the graph (`tool_node.py`, `_default_handle_tool_errors` and the `except` that builds the error `ToolMessage`).

The trace then has a tool span whose `error` is `str(error)`, whose status was put back to `SUCCESS`, and whose output is empty. Exit does not clear `error`. Serialization removes `status` and keeps that string, as traced in Section 3. The call is absent from `trace.tools_called`. The graph message list still has the error `ToolMessage`, and the model's `AIMessage.tool_calls` still has the attempt. Stage 2 records the attempt. Stage 1's `tools_called` list does not, but the stage 1 trace JSON does include the tool span and its `error` field.

### Tool name that does not exist

`ToolNode._validate_tool_call` returns an error `ToolMessage` without invoking the tool. No `on_tool_start` runs. There is no tool span. The attempt exists on the `AIMessage` and as an error `ToolMessage` in the graph state.

### Exception that leaves the graph

If the exception is not a handled tool error, `_execute_tool_sync` re-raises. There is no `on_chain_error`. Spans that already started stay at the `SUCCESS` they were given on entry if exit never runs. `eval_all.py` does not catch the exception, so stage 1 does not measure that golden and stage 2 does not start.

### Business operation "succeeded"

`issue_refund_ticket` returns `a refund ticket has been issued successfully with the amount of <refund_amount>` for any schema-valid user and integer. It does not read the 30-day rule, does not check that `calculate_right_refund` was called, and does not store a ticket. The trace records a completed tool and that sentence. It has no field that means "the refund was allowed."

The four distinctions the trace can and cannot make:

| Question | Where the answer is | Where it is lost |
| --- | --- | --- |
| Tool call attempted | `LlmOutput.tool_calls` on the LLM span, and `AIMessage.tool_calls` in the graph messages. Both keep an id. | Stage 2 keeps name and arguments and drops the id. |
| Tool execution completed | Tool span `output`, plus an entry in `trace.tools_called`, plus a `ToolMessage`. | A handled failure has the `ToolMessage` but no `tools_called` entry. |
| Tool execution failed | `error` on the tool span, kept in the serialized tree, and `ToolMessage.status == "error"` in the graph state. | The span's `status` is rewritten to `SUCCESS` and then removed. The error string is not removed. Stage 2 does not read `ToolMessage` or the trace. |
| Business operation succeeded | Not represented. A success sentence from `issue_refund_ticket` is tool output, not a policy result. | The 30-day rule is only in `agent/prompts.py` and in the metric text. |

## 7. Information that is dropped or never captured

- Plan steps. Nothing writes them. The plan metrics treat "none found" as a pass.
- Refund validity, ticket storage, and the 30-day decision. The tools do not compute them.
- Tool outputs, tool-call ids, and `ToolMessage.status` on the stage 2 test case.
- Golden expected output and expected tools on the stage 1 test case. Task Completion never reads `expected_output`. Its trace path also does not receive the test-case `input` or `actual_output` as prompt arguments. The golden expected answer is a stage 2 Answer Correctness input, not a Task Completion input.
- Span status and start and end times, once the trace is serialized for the judge.
- The error status, because exit overwrites it and serialization then drops `status`. The error string is a separate field and is still serialized.
- `format_answer`'s request, response, and `conversation` flag.
- The callback's `thread_id`. Checkpoint thread ids are new per golden and are not on the trace.
- The catalog of available tools on the agent span, and the tool docstrings.
- HTTP retries inside one model call.
- Which of several concurrent tool calls finished first. Completion order is append order on `tools_called`. Timestamps that could order them are removed before the judge sees the tree. The graph message list has ids that can pair a call with its result, and stage 2 throws those ids away.
- The stage 1 scores themselves, once `evaluate()` resets the run and writes stage 2.

`create_nested_spans_dict` also keeps only `root_spans[0]`. A second root would not be graded. This invoke is built as one outermost chain, so one root is the expected shape. A live trace was not captured to confirm the count.

## 8. Concurrency and lifecycle risks supported by the source

- **Parallel tools.** One model message with several tool calls is mapped on a `ContextThreadPoolExecutor`. `_ctx` re-parents each callback from `parent_run_id`, which is the intended protection against a lost context variable. The handler's `_run_id_to_span_uuid` dictionary, and the `tools_called` lists on the parent span and the trace, are updated without a lock. Two tools finishing together can interleave those updates. This was not executed, so this is a race the source allows, not a race observed in a run.

- **Status overwrite.** Verified for both `on_tool_error` and the LLM error callbacks. They set `ERRORED`, then exit without `exc_type`, and exit sets `SUCCESS`.

- **Generator timing.** Stage 1 reads the trace only after the consumer finishes the loop body. `format_answer` therefore runs first. It is invisible to the trace unless it throws, in which case the trace is never graded.

- **Shared metric objects.** The sync iterator does not copy the four metric objects before measuring them. Stage 2 then sets `async_mode = False` on those same objects. Day 2 verified the scoring consequence. The lifecycle consequence is that stage 1 and stage 2 are not isolated measurements.

- **Context after the root ends.** `_restore_observe_parent` is a no-op here because there is no `@observe` parent. The next golden uses a new `CallbackHandler` and, on its first callback, `_ensure_trace` starts a new trace if the previous one is no longer active. Whether the previous trace is always inactive before the next invoke was not executed.

- **Checkpoint versus trace.** `InMemorySaver` keeps the thread. The evaluation uses a new thread id per golden, so goldens do not share checkpoint history. The trace does not record that id, so a saved trace cannot be joined back to a checkpoint.

## 9. A minimum trustworthy trace for this architecture

No new tracing product is required. The graph return value and the existing callback already contain the useful pieces. They are split across two places, and stage 2 keeps the weaker one. A trustworthy record for one golden is the join of those two places, stored with the golden, without replacing DeepEval's callback.

Each golden record should keep:

1. **Identity.** Golden input, expected answer, expected tool calls, and the checkpoint `thread_id`. These already exist at the `agent.invoke` call.

2. **Model turns, in order.** For each `AIMessage`: its text, and each tool call's `id`, `name`, and `args`. The LLM span already stores this as `LlmOutput`. The graph message stores it again.

3. **Tool results, paired by `tool_call_id`.** For each `ToolMessage`: `tool_call_id`, `name`, `content`, and `status`. This is the graph's own distinction between a completed tool and a handled failure. Copy it from `response["messages"]`. Do not infer it from the callback status, which exit can overwrite.

4. **Calls with no `ToolMessage`.** If an `AIMessage` tool call id has no matching tool message, record it as attempted and not completed. That is the case the callback misses when the graph raises, and the case stage 2 currently reports as an ordinary call.

5. **Final agent message, separate from the formatted answer.** Keep the last assistant text that the graph produced, then keep `format_answer`'s `answer` and `conversation` and mark that second call as outside the agent trace. Answer Correctness can then be read as a judgment of the formatted sentence, not of the graph.

6. **No synthesized plan.** Leave plan empty unless a model message literally contains steps the reviewer chooses to quote. Do not let an empty plan become a pass. The plan metrics' score of `1` is a metric rule. The trace should say "no plan attribute was written."

7. **No synthesized business result.** Record tool outputs as outputs. A later deterministic check can decide whether the amount and the date were eligible. The trace should not treat `issue_refund_ticket`'s sentence as that decision.

The serialized judge view should keep status, error, start and end, and tool-call ids if a judge is still asked to read the tree. Those fields already exist on the span before `create_nested_spans_dict` removes the first three. Keeping them is a change to what the judge is shown, not a new collector.

Stage 1 should be the run that is saved if the trace metrics are the result being reported. Today `evaluate()` replaces it. That is a reporting choice in `eval_all.py`, not a missing tracer.

## 10. Verified findings

- The only tracer in this path is DeepEval's `CallbackHandler`, attached per `agent.invoke` in `eval_all.py`.
- The root span output and `trace.output` are the graph state. `format_answer` is a later Groq call with no callback.
- Completed tools are appended to `trace.tools_called` with their output. Failed tools that go through `on_tool_error` are not appended. Their span status is then set to `SUCCESS`.
- An unknown tool name never starts a tool span. The graph still emits an error `ToolMessage`.
- `issue_refund_ticket` can look complete while no refund rule was checked.
- Stage 1's four metrics see the serialized first root span, completed tool calls, and the stringified graph state. They do not see the golden's expected answer or expected tools.
- Stage 2's seven metrics see the formatted answer and attempted tool names and arguments. They do not see the trace, tool outputs, tool-call ids, or `ToolMessage.status`.
- The iterator measures stage 1 after `format_answer` returns, because measurement is the code after `yield`. The formatting call is still outside the trace.
- Serialization removes status and timestamps and keeps only `root_spans[0]`. It keeps a tool span's `error` string after exit has replaced the status with `SUCCESS`.
- Stage 1 Task Completion scores `SUCCESSFUL_TASK_DESCRIPTION` against an outcome extracted from the serialized trace. It does not score the golden expected answer, and it does not pass the test case's `input`, `actual_output`, or `expected_output` into its trace prompts.
- This agent writes no plan attribute.
- Parallel tool execution is in the LangGraph tool node, and the callback's shared maps are unlocked.

## 11. Unresolved questions

- The literal span names and message JSON from a real golden. No trace was generated.
- Whether a Groq `invoke` emits `on_llm_new_token` or hides retries inside one LLM span.
- Whether two tools finishing in the same thread pool have already lost an append on `tools_called`. The missing lock is verified. A lost update was not observed.
- Whether `current_trace_context` is still the agent trace after `format_answer`, given that the formatting invoke has no callback. The source does not show it replacing the trace. It was not executed.
- How many root spans one `agent.invoke` produces. The callback creates an agent span only for the outermost chain.
