# Day 5 controlled evaluator tests

Local checks of the evaluator issues confirmed by the Day 5 audit. The tests use saved Day 4 tool calls and small synthetic `ToolCall` objects. They do not execute the refund agent, rerun the seven-case evaluation, or call Groq, NVIDIA, or any other model.

## Test setup

- Script: `evaluations/day5_controlled_tests.py`
- DeepEval: 4.3.1, from the project virtual environment
- Evidence: `recovery/stage2/recovery_report.json` for Cases 1, 4, and 6. The script reads that file and does not write it.
- Judge: `StubJudge`, a `DeepEvalBaseLLM` with no network client. Tests 1 through 4 and the catalog-fallback check raise if it is called. Test 5 calls it once, only after a catalog is supplied, and it returns a fixed selection score of 0.25.
- Tool Correctness is constructed with the Day 4 settings that affect the deterministic score: threshold 0.9, `evaluation_params=[INPUT_PARAMETERS]`, `async_mode=False`, and `eval_mode="llm"`. `evaluate()` forces `async_mode=False` during a real run, so this matches the path that produced the Day 4 scores.
- DeepEval's cache for this script is `recovery/day5_controlled_cache`, which is already ignored. Telemetry is opted out before DeepEval is imported.
- Before and after the tests, the script checks that `.deepeval/.latest_run_full.json`, `stage1_preserved/.latest_run_full.json`, and the recovery report still have their original SHA-256 values. The Stage 1 hash remains `df0579a6fe4a7b9451646f70cd69feba13be9e890dab4393966e2c0536606568`.

Command:

```powershell
Set-Location "c:\Users\Dev\Downloads\Refund_System_Evaluation_Project"
$env:DEEPEVAL_TELEMETRY_OPT_OUT = "1"
$env:DEEPEVAL_DISABLE_LEGACY_KEYFILE = "1"
$env:DEEPEVAL_CACHE_FOLDER = "c:\Users\Dev\Downloads\Refund_System_Evaluation_Project\recovery\day5_controlled_cache"
& ".\.venv\Scripts\python.exe" ".\evaluations\day5_controlled_tests.py"
```

Result: all six tests passed. The stub judge was called once. The artifact hashes did not change.

## Expected versus actual behaviour

| Test | Expected behaviour under test | Actual result |
|---|---|---|
| 1. Empty arguments | A saved `get_today_date` call with `{}` stays an empty parameter dict on the object, but `ToolCall.__repr__` drops that field. The verdict prompt therefore shows no parameters and contains the instruction to answer "no". | Passed. The history call's parameters remain visible in its repr. No judge call. |
| 2. Partial mismatch | Case 1, `$23` versus expected `$30`, scores 0.875 and the reason labels the expected `$30` ticket as missing even though `issue_refund_ticket` was called. | Passed. Score 0.875, below the 0.9 threshold. No judge call. |
| 3. Missing expected tool | Case 6 called only history and the date. The score is 0.5, and the reason lists the two calls that were not made. | Passed. Score 0.5. No judge call. |
| 4. Wrong argument | The tool name matches, but `user` is `user999` instead of `user123`. The name match does not earn partial credit when the only value differs. | Passed. Score 0.0, and the reason still says the expected call is missing while the called-name list contains that tool. No judge call. |
| 5. Missing catalog | With no `available_tools`, selection is the fixed score 1 and the fixed fallback sentence. `expected_tools` is a separate comparison. Supplying a catalog sends the description to the judge interface instead. | Passed. Fallback score 1.0 with zero judge calls. Catalog path score 0.25 from the stub, and the fallback sentence is absent. |
| 6. Business outcome | Argument Correctness receives the user text and called arguments only. Case 4's saved call has no tool output, so the prompt cannot contain the missing-user result or the expected refusal. | Passed. The prompt also sees Case 1's called amount `$23` and does not see the expected `$30` answer. No judge call. |

## Reproduction results

### 1. Empty `get_today_date` arguments

Case 1's saved call is `get_today_date` with `input_parameters` equal to `{}`. The object keeps that empty dict. Its repr contains the name and omits `input_parameters`. The same rendering of `get_user_purchase_history` includes `input_parameters`.

The rendered Argument Correctness verdict prompt contains the instruction `No input parameter provided`. In the tool-call section, the text after `get_today_date` has no `input_parameters` field.

### 2. Case 1 partial amount mismatch

Called `issue_refund_ticket` has `refund_amount` 23. The expected call has `refund_amount` 30. The other three calls match, including the empty date call.

- Score: `0.875`
- Success: false at threshold 0.9
- The saved Day 4 Tool Correctness score for this case is also `0.875`
- Reason: `Incomplete tool usage: missing tools` includes the expected ticket at `"refund_amount": 30`, while the called-name list is `get_user_purchase_history`, `get_today_date`, `calculate_right_refund`, `issue_refund_ticket`

The calling score is deterministic partial credit: three full matches plus 0.5 for the one key that differs, divided by four expected calls. The reason uses set equality, so one different value makes the whole expected call "missing".

### 3. Case 6 absent tools

The saved calls are `get_user_purchase_history` for `user126` and `get_today_date` with `{}`. The expected `calculate_right_refund` and `issue_refund_ticket` are absent.

- Score: `0.5`
- The saved Day 4 score is also `0.5`
- The reason lists both absent calls, with the expected backpack refund of 45, and the called-name list stops at `get_user_purchase_history` and `get_today_date`

Here the word "missing" describes calls that were not made. That is different from Case 1, where the same word describes a call that was made with a different amount.

### 4. Synthetic wrong argument

Expected `get_user_purchase_history` with `user123`. Called the same tool with `user999`.

- Score: `0.0`
- Reason: the expected call with `"user": "user123"` is listed under `missing tools`, and the called-name list is still `['get_user_purchase_history']`

A wrong value on the only parameter receives no partial credit. The explanation still describes that call as missing rather than wrong.

### 5. Available-tools fallback

Both the called and expected lists are `get_user_purchase_history` with `user123`.

Without a catalog:

- Score: `1.0`
- Judge calls: 0
- Calling reason: all expected tools were called, order not considered
- Selection reason: `No available tools were provided to assess tool selection criteria`

With a one-tool catalog whose description is `Look up purchases for one username.`:

- The stub is called once
- The prompt sent to the stub contains that description
- Calling reason is unchanged
- Selection reason is the stub text, not the fallback sentence
- Final score: `0.25`, which is `min(1.0, 0.25)`

`expected_tools` and `available_tools` stay on different paths. The fallback sentence is not produced by a model, and it does not mean the expected tools were absent.

### 6. Argument evidence cannot show a valid refund

Case 4's saved call is `get_user_purchase_history` with `{"user": "user999"}` and no `output` field. Built the same way as recovery, the `ToolCall.output` is `None`, and the repr does not contain `there was no username found`. Adding that output to a separate object changes the repr, which shows the field is visible only when the runner supplies it. Day 4 did not supply it.

The verdict prompt for that call does not contain the golden expected text, `tell the user that the username is not valid...`, and does not contain the tool's missing-user status. `_generate_verdicts` accepts only `input`, `tools_called`, and `multimodal`. The metric's required fields are `INPUT` and `TOOLS_CALLED`.

Case 1's verdict prompt contains the called `"refund_amount": 23` and does not contain the expected answer `A refund ticket for 30$ has been issued successfully` or an expected `"refund_amount": 30`.

## Root causes

1. **Empty parameters.** `ToolCall.__repr__` skips an empty `input_parameters` dict. The Argument Correctness prompt then tells the judge to answer "no" when no input parameter is shown. AgentEval stored `{}` correctly. This is DeepEval's representation and prompt, applied to a tool that takes no arguments.
2. **Partial mismatch wording.** Tool Correctness scores overlapping parameter keys, but its reason uses `ToolCall` equality. One different value becomes "missing tools" even when the name was called. This is DeepEval's explanation, not a dropped call.
3. **Absent tools.** The same reason path is accurate when the expected call is actually absent, as in Case 6. The score is the fraction of expected calls matched.
4. **Wrong argument.** A same-name call with a different single value scores 0 and is also labeled missing. Same DeepEval reason path as the partial mismatch.
5. **Catalog fallback.** `available_tools` is a metric-constructor catalog. Day 4 never passed it. DeepEval then inserts score 1 and a fixed sentence without calling the judge. `expected_tools` is the golden call list and is compared separately.
6. **Business outcome.** Argument Correctness never receives tool output, the formatted answer, or the expected answer. A relevant-looking argument can score well while the refund itself is invalid. The missing evidence is in AgentEval's `ToolCall` construction and in the metric's required inputs.

## Limitations

- These tests reproduce DeepEval's local scoring, rendering, and prompt construction. They do not ask Nemotron for a new verdict.
- The stub selection score of 0.25 is a fixed stand-in. It proves which code path runs. It is not a judgment of the refund tools.
- The individual Argument Correctness verdicts from Day 4 were not stored. Test 1 shows the prompt the judge would see. It does not rerun that judge.
- Set order in the "missing tools" list follows DeepEval's set conversion. The assertions check the tool names and values, not their order in that list.
- `evaluations/argument_correctness.py` and `evaluations/tool_correctness.py` were not executed. They use different thresholds and parameters, and they invoke the agent.

## Later live judge tests

The deterministic results above do not need a model.

A later live judge test is still needed for one claim: that Argument Correctness returns a "no" verdict for the rendered `get_today_date` call and that the stored summary comes from that verdict. Run it on one saved case that contains the date call, with `verbose_mode` on, and save the verdict list. Do not rerun the agent or the other six cases. The expected verdict reason in the current prompt is `No input parameter provided`.

A real tool-selection score is a separate later test, and only if a catalog is intentionally supplied. The fallback sentence itself has already been reproduced without a model.
