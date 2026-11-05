# Day 5 evaluation validity report

Day 5 asked whether the Day 4 scores are trustworthy. The investigation is complete. No metric, golden, prompt, or agent code was changed, and no correction in this report has been implemented.

Supporting records:

- `DAY5_CONTROLLED_TESTS.md` and `evaluations/day5_controlled_tests.py`
- `DAY5_SEVEN_CASE_FAILURE_ANALYSIS.md`
- `DAY5_REMEDIATION_PLAN.md`
- `recovery/day5/case5_argument_verdicts.json`
- `DAY4_BASELINE_REPORT.md`
- `evaluations/day5_case5_argument_verdicts.py`
- Stage 1 artifact `.deepeval/.latest_run_full.json` and `recovery/stage2/recovery_report.json`

Labels: **verified** means a saved artifact, a local test, or source that was read. **Hypothesis** means the scores fit a mechanism whose per-case verdicts were not all saved. **Proposal** means later work from `DAY5_REMEDIATION_PLAN.md`. It is not a change that has been made.

## 1. Executive summary

The Day 4 numbers are a real record of one Stage 1 run and one recovered Stage 2 run. They are not a valid ranking of the refund agent.

**Verified.** Argument Correctness fails a legitimate zero-argument `get_today_date` call. On saved Case 5 the history call is `yes` and the date call is `no`, with the reason `No input parameter provided`. The score is 0.5. DeepEval 4.3.1 omits an empty `input_parameters` dict from `ToolCall.__repr__`, and its verdict prompt requires a "no" when no parameter is shown.

**Verified.** Tool Correctness did not judge tool selection. `available_tools` was never passed, so DeepEval inserts a fixed selection score of 1 and a fixed sentence. The calling score is separate. When a tool name matches and an argument differs, the reason calls the expected call missing. Case 1 scores 0.875 for a $23 ticket against an expected $30 ticket.

**Verified.** On the clock returned by the tool spans, 2026-11-04, Case 1's expected $30 includes a pen that is 32 days old, and Case 6's expected $45 is for a backpack that is 33 days old. The prompt forbids a refund after 30 days. The book is exactly 30 days old, and that boundary is unresolved.

**Verified.** Plan Quality 0.54 and Plan Adherence 0.46 are judge scores of extracted plans, not the library's empty-plan pass. The extracted plans were not saved. Several reasons grade a generic return process this agent does not implement, and adherence penalizes correct stops.

**Proposal, not done.** Quarantine the Case 1 and Case 6 goldens, record the day-30 decision, keep per-call verdicts, separate calling from selection, and add a deterministic policy check. Do not tune the agent to pass the current Case 1 or Case 6 targets.

## 2. Day 4 baseline integrity and methodology

Stage 1 is `.deepeval/.latest_run_full.json`, timestamp 4 November 2026, 23:52:31 +05:30. SHA-256 `df0579a6fe4a7b9451646f70cd69feba13be9e890dab4393966e2c0536606568`. The same hash is on `stage1_preserved/.latest_run_full.json`. The Case 5 live check read that file and recorded the same hash before and after. `baseline_unchanged` is true.

Stage 1 finished for seven traces in about 1956.87 seconds. It scored Task Completion, Step Efficiency, Plan Quality, and Plan Adherence. The original Stage 2 `deepeval.evaluate()` timed out and wrote no finished seven-metric file. `evaluations/recover_stage2.py` scored Argument Correctness, Tool Correctness, and Answer Correctness from the saved traces in about 248.75 seconds. It did not call the agent or `format_answer`. Its cache was `recovery/stage2/deepeval_cache/`.

Recovered Answer Correctness used the last non-empty assistant prose in `trace.llmSpans`. The formatted `Answer.answer` values were not stored. That stage is not an exact reproduction of the timed-out Stage 2.

The judge is `nvidia/nemotron-3-ultra-550b-a55b` through `evaluations/model.py`. DeepEval is 4.3.1. Thresholds are 0.8, except Tool Correctness at 0.9 with input-parameter comparison. `evaluations/eval_all.py` was not modified on Day 4 or Day 5.

| Metric | Stage | Average | Passed | Failed |
|---|---|---:|---:|---:|
| Task Completion | 1 | 0.94 | 7 | 0 |
| Step Efficiency | 1 | 0.79 | 4 | 3 |
| Plan Quality | 1 | 0.54 | 2 | 5 |
| Plan Adherence | 1 | 0.46 | 2 | 5 |
| Argument Correctness | Recovered 2 | 0.7857 | 3 | 4 |
| Tool Correctness | Recovered 2 | 0.9107 | 5 | 2 |
| Answer Correctness | Recovered 2 | 0.7143 | 5 | 2 |

| Case | TC | SE | PQ | PA | Arg | Tool | Ans |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.90 | 0.25 | 0.25 | 1.00 | 0.75 | 0.875 | 0.00 |
| 2 | 0.95 | 0.75 | 0.25 | 1.00 | 0.75 | 1.00 | 1.00 |
| 3 | 1.00 | 1.00 | 1.00 | 0.75 | 1.00 | 1.00 | 1.00 |
| 4 | 0.90 | 1.00 | 0.50 | 0.00 | 1.00 | 1.00 | 1.00 |
| 5 | 1.00 | 0.50 | 0.50 | 0.00 | 0.50 | 1.00 | 1.00 |
| 6 | 0.85 | 1.00 | 1.00 | 0.25 | 0.50 | 0.50 | 0.00 |
| 7 | 1.00 | 1.00 | 0.25 | 0.25 | 1.00 | 1.00 | 1.00 |

Plan Quality's case scores average `(0.25+0.25+1+0.5+0.5+1+0.25)/7 = 0.5357`, reported as 0.54. Plan Adherence's average `(1+1+0.75+0+0+0.25+0.25)/7 = 0.4643`, reported as 0.46.

Day 5's six local tests passed without Groq or NVIDIA. The one stub-judge call returned a fixed selection score of 0.25 and is not a Nemotron judgment. The only new live judge call was the owner's Case 5 Argument Correctness run at 2026-11-05T23:38:57+05:30. It did not execute the refund agent.

## 3. Confirmed Argument Correctness defect

`get_today_date` in `agent/tools.py` takes no arguments. Recovery stored the call as `input_parameters: {}`. `ToolCall.__repr__` in DeepEval 4.3.1 appends `input_parameters` only when the dict is non-empty. The verdict template says that if there is no input parameter, the verdict is "no" and the reason is `No input parameter provided`.

The local empty-argument test reproduced the omitted field and the prompt instruction with no model call.

The live Case 5 artifact, input "I am user126, I would like a refund for the water_bottle", contains:

| Call | Saved parameters | `repr` includes parameters | Verdict | Reason |
|---|---|---|---|---|
| `get_user_purchase_history` | `{"user": "user126"}` | yes | yes | none |
| `get_today_date` | `{}` | no | no | No input parameter provided |

Score 0.5, success false, threshold 0.8. The summary reason is "The score is 0.50 because the tool call lacked required input parameters, though the user's request for a refund was understandable." That sentence does not name the tool. The verdict list does.

**Hypothesis.** Cases 1, 2, and 6 also contain one empty date call, and their Argument Correctness scores are 0.75, 0.75, and 0.50, matching one failed call out of four, four, and two. Cases 3, 4, and 7 have no date call and score 1.00. Those per-call verdicts were not saved, so the same split is not yet verified outside Case 5.

Argument Correctness receives the user text and the called arguments. It does not receive tool outputs or the expected answer. A passing score does not mean the refund was valid.

## 4. Tool Correctness

Calling correctness compares `tools_called` with `expected_tools` from `evaluations/dataset.py`. Day 4 set `evaluation_params` to input parameters and threshold 0.9. That comparison is deterministic.

Selection correctness uses `available_tools` on the metric constructor. `evaluations/eval_all.py` and `evaluations/recover_stage2.py` do not pass it. DeepEval then sets the selection score to 1 and the reason to "No available tools were provided to assess tool selection criteria." The local no-catalog test made zero judge calls and still produced that sentence. The final published score is the minimum of the two parts, so the fallback did not change the Day 4 calling numbers. Selection was not evaluated.

The same local tests showed the reason gap:

- Case 1's saved calls score 0.875. Three calls match. `issue_refund_ticket` was called with 23, while the golden expects 30. The reason lists the expected $30 ticket as a missing tool, and the called-name list still contains `issue_refund_ticket`.
- A synthetic same-name call with `user999` instead of `user123` scores 0.0 and is also called missing.
- Case 6 scores 0.5 because `calculate_right_refund` and `issue_refund_ticket` were not called. There the word "missing" matches the trace.

`expected_tools` and `available_tools` were not confused. Expected tools are the golden's required calls. Available tools would be the four-tool catalog and were never supplied.

**Proposal.** Supply the four tool names and docstrings as `available_tools`, keep expected calls on the test case, and label a matched name with different arguments as an argument mismatch. Do not count the fallback sentence as a selection judgment. This has not been implemented.

## 5. Dataset and refund-policy findings

`get_today_date` returned `2026-11-04` in the tool spans for every case that called it. History outputs match `agent/data.py`.

| Item | Purchase date | Age on 2026-11-04 | Price |
|---|---|---:|---:|
| Book | 2026-10-05 | 30 | 23 |
| Pen | 2026-10-03 | 32 | 7 |
| Backpack | 2026-10-02 | 33 | 45 |
| Water bottle | 2026-07-25 | 102 | 18 |
| Lunch box | 2026-10-10 | 25 | 14 |

The prompt in `agent/prompts.py` says no refund can be issued after 30 days, and a purchase cannot be dated after the current day. `calculate_right_refund` sums prices. In Case 1 it returned "the value of the refund is: 30" for the book and the pen. `issue_refund_ticket` then recorded 23, the amount the agent passed. The tools do not apply the date rule.

**Verified.** Case 1's expected $30 and `refund_amount: 30` include the 32-day pen. That expectation conflicts with the prompt on this clock even if the 30-day-old book remains eligible.

**Verified.** Case 6's expected $45 backpack refund, and its expected calculate and ticket calls, conflict with the 33-day backpack date. The water-bottle half of that golden agrees with the 102-day age. The saved prose refuses both items and cites 2026-10-02, 2026-07-25, and 2026-11-04.

**Unresolved.** The book is exactly 30 days old. The prompt does not say whether that day is still eligible. Cases 1 and 2 issued $23 for the book, and Task Completion described the book as inside the window. That is what the run did. It is not a definition of the rule.

**Proposal.** For the saved clock, Case 6's required outcome should be a refusal with history and today's date, and without a ticket. Case 1 should no longer require $30 for both items. Its replacement amount waits on the day-30 decision. Cases 2, 3, 4, 5, and 7 are not proposed for an outcome rewrite. These goldens have not been edited.

## 6. Plan Quality and Plan Adherence

Both metrics extract a plan from the trace and then grade it. If the extracted list is empty, DeepEval scores 1 and stores a fixed "no plans to evaluate" sentence. Stage 1 left both metrics at the default `async_mode=True`, which is the path that sentence would have taken.

None of the 14 stored Day 4 plan reasons is that sentence. The reasons describe steps. The averages 0.54 and 0.46 are judge scores. Cases 3 and 6 at Plan Quality 1.00 are also judge scores, not the empty-plan shortcut. The October baseline's 7/7 empty-plan passes were not repeated. The empty-plan code path still exists. The agent still has no plan field.

The extracted plan lists were not saved. What the reasons show:

- Low Plan Quality reasons introduce item condition, taxes, shipping labels, return receipt, and payment processing. Those steps are not in the refund prompt or the four tools.
- Plan Adherence on Cases 4 and 5 scores 0 because later ticket steps were absent after an unknown user or an ineligible date. The traces show the lookup and the stop.
- Cases 1 and 2 score 1.00 for adherence because the reasons say every extracted step is in the trace. **Hypothesis:** the extracted plan was copied from that trace. The plan text was not stored, so this remains a hypothesis.
- Case 6 Plan Quality at 1.00 praises a plan that includes calculation and a ticket, while Plan Adherence at 0.25 says those steps were skipped. The metrics disagree about the same execution.

These scores should not be read as the agent's planning quality until the extracted plans are saved and the criteria are limited to the prompt and the four tools.

## 7. Agent behavior, dataset defects, and evaluator defects

**Dataset defects, verified.** Case 1 requires a $30 refund that includes the 32-day pen. Case 6 requires a $45 refund and ticket calls for the 33-day backpack. Answer Correctness and Tool Correctness treat those goldens as the standard, so they fail the saved agent there. Task Completion, which uses the rubric and the trace rather than the golden amount, passes both.

**Agent behavior supported by saved outputs.** Case 2 issued the book amount the calculator returned. Case 4 stopped after "there was no username found" and asked for a username. Case 5 refused the water bottle and cited its date. Case 6 refused both dated items. Case 7 refused sneakers because they are absent from the history. Case 3 listed the purchases and issued no ticket. Case 1 issued 23 after the calculator returned 30. The Case 1 prose does not mention the pen. Task Completion calls that a minor omission. That is a wording gap in the saved reply, not evidence that the pen was refunded.

**Evaluator defects, verified.** The zero-argument date failure. The missing-tool wording for a parameter mismatch. Selection reported without a catalog. Plan scores that import a return process the product does not have and that penalize a correct stop. Answer Correctness on recovered Stage 2 judged raw assistant prose, not `format_answer(...).answer`.

**Not an agent failure.** The Argument Correctness failures on cases that called `get_today_date` are not evidence that the date arguments were wrong. Case 5 shows the arguments were empty because the tool takes none.

## 8. Prioritized remediation

Nothing in this list has been implemented. The full sequence, with validation tests, is `DAY5_REMEDIATION_PLAN.md`.

Immediate, before the baseline is treated as a target:

1. Quarantine Case 1's $30 both-items outcome and Case 6's $45 outcome for 2026-11-04.
2. Record whether a purchase that is exactly 30 days old is eligible. Only then write Case 1's replacement outcome.
3. Correct Case 6's expected decision and expected tools for that frozen date: refusal, history, and today's date, no ticket.
4. Save every Argument Correctness verdict, not only the summary reason.
5. Stop publishing the tool-selection fallback as a model judgment.

Then redesign the checks: the date-call description and verdict template, a calling-reason classifier with `available_tools` kept separate from `expected_tools`, a deterministic policy check over history and the saved date, plan criteria limited to this agent, and a frozen clock before the next full run.

Do not change the agent or the tools to make the current Case 1 and Case 6 scores pass.

## 9. Unresolved questions

- Whether age equal to 30 days is eligible. The book is the only requested item on that boundary. The pen at 32 days and the backpack at 33 days are not on it.
- The Argument Correctness verdict lists for Cases 1, 2, and 6.
- The extracted Plan Quality and Plan Adherence step lists.
- The formatted `Answer.answer` strings from the original Stage 2.
- Why Step Efficiency scores a similar two-call trace at 0.50 on Case 5 and 1.00 on Case 6.
- Whether a future run without a frozen clock will still be about these same ages.

## 10. What the Day 4 scores can and cannot establish

They can establish what this DeepEval 4.3.1 configuration, this judge, and these goldens produced from the seven saved traces on 4 November 2026, with Stage 2 recovered afterward from those traces. The per-metric averages and the case table above are that record. The Stage 1 hash ties the trace file to the preservation copy.

They cannot establish that the refund agent is 94 percent successful, that its plans score 0.54 and 0.46, or that its arguments score 0.7857, until the defects above are removed. Task Completion passing all seven cases means the rubric judge accepted the traces, not that every golden amount is right. Argument Correctness and Tool Correctness passing a case does not establish that the refund was valid. Answer Correctness failing Cases 1 and 6 shows disagreement with those goldens, and those goldens conflict with the saved dates. Plan scores without the extracted plans do not establish planning quality.

The earlier October table in `AGENTEVAL_PROGRESS.md` remains a separate recorded output. Day 5 did not replace it and did not rerun the seven-case evaluation.
