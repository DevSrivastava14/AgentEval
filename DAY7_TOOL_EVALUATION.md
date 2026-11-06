# Day 7 deterministic tool evaluation

Day 7 adds a deterministic checker for dataset v1 tool calls. It does not replace DeepEval, and it is not wired into `evaluations/eval_all.py`. The refund agent was not run. No model API was called. The original seven goldens, prompts, tools, and dataset records were not changed. The progress log marks this scoped checker complete. Output use and refund business outcomes are not complete.

Git state before the change: `main` at `81f3f4a`, `Complete Day 6 dataset expansion and ground truth`, clean working tree.

## Architecture

`evaluations/tool_evaluation.py` exposes `evaluate_tool_calls(record, observed_calls, expected_outputs=None)`.

An observed call is `{name, arguments}` or `{name, input_parameters}`. An `output` field is read only when explicit output ground truth is supplied. The function returns `verdict` and a list of named checks. Each check is `pass`, `fail`, `inconclusive`, or `not_applicable`.

| Check | What it decides |
|---|---|
| `required_calls` | Every `expected_tools` entry is present with its required arguments. |
| `arguments` | A same-name call with different arguments is an argument mismatch. |
| `order` | When `tool_order_established` is true, the matched required calls occur in that order. Other calls are ignored for order. |
| `forbidden_calls` | A call that matches `forbidden_tool_calls` fails. |
| `non_failing_calls` | A call that matches `non_failing_tool_calls` is recorded and does not fail. |
| `unlisted_calls` | A call that was not matched as required, forbidden, or non-failing is reported and does not fail. A repeated exact required call stays here. |
| `outputs` | Compared only against explicit expected outputs. |

The verdict is `fail` if any check fails. It is `inconclusive` if no check fails and any check is inconclusive. It is `pass` only when every check is `pass` or `not_applicable`. It is `not_scored` when `scoring_status` is not `scored`.

A malformed observed entry is an `evidence` check with status `inconclusive`. The valid calls are still judged, so a forbidden call or an argument mismatch in the same list still fails. An empty observed list has no evidence check and fails the missing required calls. A required tool with the wrong arguments is an argument mismatch. It is not also an `unlisted_calls` pass. A tool name that is absent from the required, forbidden, and non-failing lists remains an unlisted pass.

## Decisions

`expected_tools` is the required-call list. `absence_means_forbidden` must be false. If that flag is missing or true, the result is inconclusive. The checker does not invent a ban for an unlisted call.

Argument comparison is exact. For `calculate_right_refund`, the item list is a multiset because the dataset says item order is not established. A swapped stapler and highlighter list still matches. A different item does not.

Order applies only to the required calls. An extra call between them does not break order. If a required call is missing, order is inconclusive rather than a pass.

`issue_refund_ticket` with arguments `any` fails when that call appears. That is the explicit ticket ban on refusal cases.

The one prose constraint that is executed is the recorded d6-17 rule: history for a customer the message did not name, including `user124`. A non-empty `user` that does not appear in the case input matches it. `user: ""` does not. That empty call stays on the non-failing list. Any other prose constraint is inconclusive. It is not turned into a new pass or fail.

An additional `calculate_right_refund` on a mixed case stays non-failing, including one whose items differ from the required call. The required calculate arguments are still checked.

Quarantined and unresolved records, including legacy Case 1 and Case 2, return `not_scored`. Matching their historical tool lists is not a pass.

No LLM judge is called. DeepEval Tool Correctness is unchanged and can still be used later as a supplement. It does not decide this result.

## Tests

Command:

```text
python evaluations/test_tool_evaluation.py
```

Result: 18 tests, all passed, in about 0.007 seconds, on 6 November 2026.

The tests cover a faithful required-call list, a wrong tool name, a wrong argument, a missing required call, a forbidden ticket, an incorrect required-call order, an unlisted call, an additional calculate on d6-12, the d6-17 empty-user and guessed-user cases, the d6-22 lookup of user126, a quarantined historical trace, a missing observation, output mismatch, and a missing observed output. They also cover a forbidden call followed by a malformed string, a call with no arguments key, an empty call list, `get_today_date` and `get_user_purchase_history` with incorrect arguments, a genuinely unlisted tool, and a repeated exact required call. Item order inside a calculate call is not treated as an order failure. A repeated exact call does not fail.

These tests do not import DeepEval and do not read the Day 4 baseline.

## Limitations

Dataset v1 has no `expected_tool_outputs`. A trace that satisfies every call rule is still `inconclusive` on outputs. That is deliberate. Output correctness is not a silent pass.

The checker does not judge whether the agent used a tool output correctly. It does not apply the 30-day rule, and it does not decide the open Day 6 questions. Those remain: exactly 30 days, mixed-item explanations, whether an ineligible calculate is itself a failure, whether a missing username must come before any tool call, the reply when no item is named, and whether another customer's history lookup is forbidden.

"Unnecessary" calls are reported as unlisted or non-failing. They do not fail, because Day 6 says absence from `expected_tools` is not a ban. Detecting them is not the same as a settled unnecessary-call penalty. A second exact copy of a required call uses that same unlisted result. Its finding text still says the tool is not listed in `expected_tools`.

When explicit output ground truth is supplied, only the first matched call for that spec is compared. A mismatch fails. A missing output on another spec in the same list is not also reported once a mismatch exists. Equality with a supplied output is not a refund decision. The checker never reads `business_outcome`.

The live runner still scores the original seven goldens with DeepEval. This module is not on that path. `get_today_date()` still uses the live clock, so a live trace is not evidence about the 2026-11-04 ages.

The d6-17 username rule treats any non-empty user absent from the input text as the recorded "customer the message did not name" constraint. It does not decide the empty-string question.

## Remaining work

- Add explicit expected tool outputs to a dataset version before an output pass can be claimed.
- Decide the open Day 6 tool questions before turning non-failing calls into failures.
- Call this checker from a future evaluation path without replacing the Day 4 baseline run.
- Keep an LLM judge, if one is used, beside these checks rather than instead of them.

## Acceptance

The scoped Day 7 checker is complete for required names, exact arguments, established order, missing calls, and forbidden calls. The two review bugs are covered: malformed entries do not hide a definite failure, and a required tool with incorrect arguments is not classified as unlisted. Eighteen offline tests passed.

Output comparison works only when ground truth is supplied, and no v1 record supplies it. Interpretation of tool outputs is not implemented. Business outcomes are not scored. The checker is not integrated into the live evaluation. Those limits remain for the next stage. The progress log marks this scoped day complete and does not treat them as finished.
