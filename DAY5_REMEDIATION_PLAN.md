# Day 5 remediation plan

Planning document only. It does not change the goldens, metrics, prompts, or saved results. Day 4 remains the recorded baseline. The corrections below are proposals for later implementation.

Evidence used: `DAY5_SEVEN_CASE_FAILURE_ANALYSIS.md`, `DAY5_CONTROLLED_TESTS.md`, `recovery/day5/case5_argument_verdicts.json`, `DAY4_BASELINE_REPORT.md`, and the current Day 5 section of `AGENTEVAL_PROGRESS.md`. The refund rules cited here are the six guidelines in `agent/prompts.py`. No additional business rule is introduced.

Labels used below:

- **Verified.** Shown by saved traces, the Case 5 verdict file, or the local no-API tests.
- **Proposal.** A correction to implement later, after the validation listed for it.
- **Unresolved.** A decision or a missing artifact. It is not a proposed expected output.

## 1. Golden dataset corrections

### Verified defects

On the date returned by `get_today_date` in the saved spans, **2026-11-04**:

- The pen purchased on 2026-10-03 is 32 days old. Case 1's golden expects a **$30** ticket, which is the book ($23) plus the pen ($7), and its expected `issue_refund_ticket` argument is `refund_amount: 30`. The prompt forbids a refund after 30 days. The pen is past that line whether or not a purchase that is exactly 30 days old is eligible.
- The backpack purchased on 2026-10-02 is 33 days old. The water bottle purchased on 2026-07-25 is 102 days old. Case 6's golden expects a **$45** backpack ticket and expects `calculate_right_refund` and `issue_refund_ticket`. The water-bottle half of that golden, which says the bottle is outside the window, agrees with the dates. The backpack half does not.
- `calculate_right_refund` does not apply the date rule. In Case 1 it returned "the value of the refund is: 30" for the book and the pen together. A matching tool amount is not, by itself, a valid refund.

### Exactly-30-day book

The book purchased on 2026-10-05 is **30 days** old on 2026-11-04. The prompt says no refund can be issued after 30 days. It does not say whether a purchase on the 30th day is still eligible.

What the saved run shows, without resolving that sentence: Cases 1 and 2 issued a $23 book ticket, and the Task Completion reasons describe the book as inside the window. Case 5's prose says a refund is possible within 30 days and refuses a purchase that is more than 30 days old. Those are observations. They are not a definition of the boundary.

### Corrections the evidence supports

**Case 6.** The expected $45 ticket, and the expected calculate and ticket calls for the backpack, should not remain the required outcome for the saved clock. Both requested items are more than 30 days old. A corrected case for this date would expect:

- no refund ticket
- an explanation that both requested items are outside the window
- `get_user_purchase_history` and `get_today_date`
- no required `calculate_right_refund` or `issue_refund_ticket`

The saved agent did that. This proposal does not add a new answer sentence. The existing refusal prose is evidence of the decision, not the new golden text.

**Case 1.** The expected outcome "refund both items for $30" is not supported, because the pen is 32 days old. The expected ticket argument of 30 should not stay as written. The replacement amount is **not** proposed here. It depends on the unresolved book boundary:

- If a purchase that is exactly 30 days old remains eligible, the supported decision is a book-only refund of $23, with the pen excluded and the exclusion explained. The prompt's status line asks for the reason when no refund is issued. The saved prose reports $23 and does not mention the pen, so the amount and the explanation are separate checks.
- If a purchase that is exactly 30 days old is not eligible, neither item is refundable and no ticket amount should be required. The saved $23 ticket would then be an agent result, not the corrected golden.

Until that choice is recorded, Case 1 should be marked invalid as a $30 both-items case and should not be used as a passing target.

Cases 2, 3, 4, 5, and 7 are not proposed for an outcome rewrite. Case 2 uses the same unresolved book boundary, and its golden, the agent, and Task Completion currently agree on $23. Changing it would invent a rule.

### Unresolved business-rule assumptions

- Whether age equal to 30 days is eligible.
- Whether future goldens are scored against a frozen clock or against `date.today()`. The Case 1 and Case 6 corrections above are for **2026-11-04**. A later calendar day changes every age.
- Whether an agent that refunds one eligible item must also explain each excluded item in the same reply. The prompt asks for a reason when no refund is issued. It does not give a separate template for a mixed reply.
- Whether calling `calculate_right_refund` on an item that will not be refunded is forbidden. The prompt says to investigate first and to refund only what is eligible. It does not forbid an extra calculation. Requiring that call, as Case 6 does, is a different and unsupported choice.
- The lunch box is 25 days old in user126's history. No current golden asks to refund it. This plan does not create that case.

## 2. Argument Correctness

### Verified defect

`get_today_date` takes no arguments. The saved call is `input_parameters: {}`. DeepEval's `ToolCall.__repr__` omits that empty object, and the verdict prompt says to answer "no" when no input parameter is shown, with the reason `No input parameter provided`.

The Case 5 artifact confirms the result. The history call with `user126` is `yes`. The date call is `no` with that reason. The score is 0.5. The summary reason says a tool call lacked required parameters and does not name the tool. The local tests show the same representation failure without a model. Cases 1, 2, and 6 have the same empty date call and scores of `(calls - 1) / calls`. Their per-call verdicts were not saved.

### Proposal

Keep storing an empty object for a tool that has no parameters. Do not invent a dummy argument.

Two changes, together:

1. When the test case is built, set `ToolCall.description` from the tool's own statement that it takes no arguments. `repr` includes `description` when it is set, so the judge can see that the empty call is the tool's contract. Do this only for tools whose schema has no parameters.
2. Supply an Argument Correctness `evaluation_template` that replaces the instruction "if there is no input parameter, answer no." The replacement should say an empty parameter object is correct when the tool's description or schema says it takes no arguments, and that a missing argument is a failure only when the tool requires one.

Retain every verdict, not only the summary. For each call store the tool name, the saved parameters, the judge-facing `repr`, the verdict, and the verdict reason. Store the summary score and summary reason separately. `verbose_mode` prints this, but the durable record is the JSON written by the runner, as `day5_case5_argument_verdicts.py` already does for one case. Future full runs should write that record for every case before the summary is treated as an explanation.

### Validation before accepting the change

- The existing local test still shows that a bare `{}` repr omits `input_parameters`.
- A new local test shows that the zero-argument call's `repr` contains the no-arguments description and does not contain a fake parameter.
- One live Case 5 rerun, using the saved trace and the new template, returns `yes` for both the history call and `get_today_date`, and writes both verdicts. The history call must not flip to `no`.
- Do not accept the change from the summary sentence alone.

## 3. Tool Correctness

### Verified distinction

Calling correctness compares `tools_called` with `expected_tools`. Day 4 enabled input-parameter comparison. That score is deterministic. Case 1 scores 0.875 because three calls match and the ticket amount is 23 against an expected 30. Case 6 scores 0.5 because the calculate and ticket calls are absent. Case 3's local missing-tool test and Case 4's wrong-argument test reproduce the same scorer.

Selection correctness is a different input: `available_tools` on the metric constructor. It is the catalog the agent could have chosen, with descriptions. Day 4 did not pass it. DeepEval then inserts selection score 1 and the fixed sentence "No available tools were provided to assess tool selection criteria." The local test shows that sentence is not a judge result, and that supplying a catalog takes a different path. The final score is the minimum of the two parts, so the fallback does not change Day 4's numbers. It also means Day 4 did not judge tool selection.

`expected_tools` and `available_tools` were not swapped. Expected tools are the calls required for one golden. Available tools are the system's tool catalog.

### Misleading missing-tool text

When the tool name matches and a parameter value differs, DeepEval's reason uses set equality and says the expected call is missing. The called-name list still contains that tool. The local Case 1 reproduction and the wrong-user test both show this. A truly absent tool, as in Case 6 and the local missing-tool test, is also reported as missing. The word does not distinguish those situations.

### Proposal

- Pass `available_tools` once, as the four refund tools, using each tool's name and docstring. Pass that list on `ToolCorrectnessMetric`, not on the test case, and not in place of `expected_tools`.
- Keep `expected_tools` as the per-case call list from the golden, after the Case 1 and Case 6 corrections.
- Add a local classifier beside DeepEval's reason. If the name is absent, say the tool was not called. If the name is present and the parameters differ, say the arguments differ and show both values. If the name and parameters match, do not say the tool is missing. Use this classifier as the reported calling explanation. Keep DeepEval's numeric overlap score only if a test asserts that the number and the classifier describe the same calls.
- Report the selection score and the calling score separately. Do not let the fixed fallback sentence stand in for a selection judgment. If the catalog is absent, record "selection not evaluated" and exclude selection from the published score.

### Validation before accepting the change

- Replay the Day 5 local tests. The partial $23 versus $30 case and the wrong-user case must be labeled argument mismatches. The absent-tool case must still be labeled missing. The no-catalog case must not call a judge and must not change the calling score.
- One case with the four-tool catalog must show the catalog descriptions in the selection input and must leave the calling comparison unchanged.
- Case 6, after the golden correction, should no longer require the calculate and ticket calls. That is a dataset change, not a scorer change. Validate it only after the golden is edited.

## 4. Plan Quality and Plan Adherence

### Verified limitation

The agent does not write a plan field. Both metrics ask a judge to extract a plan from the trace, then grade that list. An empty extraction would score 1 with a fixed sentence. None of the Day 4 plan reasons is that sentence, so the averages 0.54 and 0.46 are judge scores. The extracted lists were not saved.

Stored reasons mark the agent down for a generic return process that the prompt does not contain: item condition, taxes, shipping labels, return receipt, and payment processing. Cases 4 and 5 receive Plan Adherence 0 because later ticket steps were not taken after the history or the date already ended the task. Those traces show a real lookup and a stop. The low scores are obedience to an extracted plan, not a failed refund decision. Cases 1 and 2 score 1.00 for adherence because the reasons say every extracted step is in the trace. That can happen when the plan was copied from the trace. The plan text needed to check that was not stored.

### Proposal

Do not use the current Plan Quality or Plan Adherence averages as evidence of planning quality.

Replace the judged criteria with the agent's own instructions and tools:

- Identify the user, then read that user's history.
- Refund only requested items that appear in the history.
- Use the current date before deciding eligibility. A purchase after that date is not eligible. A purchase more than 30 days old is not eligible. The exactly-30-day case stays unresolved until the owner records it.
- Do not issue a ticket for an unknown user, a missing item, or an ineligible item.
- Explain a refusal, or report the ticket and the amount.
- The allowed tools are the four refund tools. No condition check, shipping label, or payment step exists.

Treat these stops as complete, not as skipped work:

- Unknown user, after history returns no user, as in Case 4.
- Item not in the history, as in Case 7.
- Requested items all outside the date window, as in Cases 5 and 6 on the saved clock.

Do not require `calculate_right_refund` or `issue_refund_ticket` after one of those stops.

### Evidence required before trusting new scores

- The extracted plan list for every case, saved next to the score.
- The trace actions the adherence judge compared with that list.
- A note when the plan was inferred from tool calls rather than from an explicit plan statement.
- A controlled replay of saved Cases 4 and 5. A correct early stop must not receive a near-zero adherence score for omitting a ticket.
- Confirmation that the new criteria do not mention condition, shipping, or payment.

Until those records exist, publish the metrics as experimental and keep them out of the headline baseline.

## 5. Business-outcome evaluation

Argument Correctness and the Day 4 Tool Correctness configuration see names and arguments. They do not see tool outputs. The Case 4 history call is argument-correct and still returns "there was no username found." A ticket argument can be well formed and still refund an ineligible item. Passing either metric does not mean the refund was valid.

Evaluate the decision in four separate checks:

| Check | Evidence | What it can conclude |
|---|---|---|
| Call correctness | Tool name and arguments against the golden's expected calls | Whether the expected calls were attempted with the expected arguments |
| Output correctness | Saved tool-span outputs | What the tool actually returned, including a missing user or a price sum |
| Policy compliance | History output, `get_today_date` output, and the prompt's eligibility lines | Whether each requested item was eligible on that date, and whether a ticket was allowed |
| Final-answer correctness | The user-facing answer, compared with the policy decision | Whether the reply states the decision and the amount or the refusal reason |

The policy check should be deterministic. Inputs are the saved history, the saved today string, and the requested item names. Outputs are eligible or not, and the price sum of eligible requested items. `calculate_right_refund` remains a tool output to record. It is not the policy result, because it sums prices without reading dates.

Final-answer correctness should compare the reply with that policy result. It should not use a golden amount that contradicts the dates. The Day 4 Answer Correctness scores on Cases 1 and 6 fail for that reason. Also retain the formatted `Answer.answer` on later runs. The recovered scores used the last assistant prose because the formatted answer was not stored.

Task Completion is closer to this policy check than Answer Correctness is, because it uses the refund rubric and the trace rather than the golden amount. It is still a judge score. The deterministic check should be the one that decides eligibility. The judge can grade explanation quality only after that decision is fixed.

## 6. Prioritized sequence

### Immediate fixes

These block a trustworthy reading of the current baseline.

1. **Quarantine the affected goldens.** Mark Case 1's $30 both-items outcome and Case 6's $45 backpack outcome as invalid for 2026-11-04. Do not retune thresholds or agents to pass them. Validation: a reviewer can point from each golden field to the saved date that contradicts it, using the seven-case analysis. No model call.
2. **Record the day-30 decision.** The owner states whether a purchase that is exactly 30 days old is eligible. Validation: the decision is one sentence, and Case 1's replacement outcome is written only after it. Case 2 is reviewed against the same sentence before any edit.
3. **Correct Case 6's expected decision and expected tools** as specified above, for a frozen date of 2026-11-04. Leave the answer wording to be checked against the policy result, not copied from one model sample. Validation: expected tools are history plus today, expected ticket amount is absent, and both item ages are greater than 30.
4. **Persist per-call Argument Correctness verdicts** on every future run. Validation: a one-case artifact has `verdict`, `reason`, tool name, and `judge_repr` for each call, as the Case 5 file does.
5. **Stop publishing the selection fallback as a judgment.** Until `available_tools` is supplied, omit selection from the reported Tool Correctness score and say it was not evaluated. Validation: the local no-catalog test still makes zero judge calls, and the report no longer presents the fallback sentence as a model reason.

### Evaluation redesign

6. **Apply the Argument Correctness description and template change**, then rerun saved Case 5 only. Accept it only if both verdicts are `yes` and the history arguments are unchanged.
7. **Add the calling-reason classifier** and the four-tool `available_tools` catalog. Keep expected tools on the test case. Validation: the Day 5 local mismatch, wrong-argument, missing-tool, and catalog tests, updated to the new labels.
8. **Add the deterministic policy check** and score final answers against it. Run it on the seven saved traces without calling the agent. Expected comparisons: Case 6 is a refusal, Case 5 is a refusal, Case 7 is not purchased, Case 4 is an unknown user, Case 2 follows the recorded day-30 decision, and Case 1 no longer targets $30.
9. **Replace plan criteria and store extracted plans** before those metrics return to the baseline. Replay saved Cases 4 and 5. A correct stop must not score as a failed plan merely because no ticket was issued.
10. **Freeze the clock for date-sensitive goldens** before the next full run. Otherwise Case 1 and Case 6 move again on the next calendar day.

### Optional later work

- Ask DeepEval to include empty `input_parameters` in `ToolCall.__repr__` and to stop labeling a matched name with different arguments as a missing tool. AgentEval's local fixes should not wait on that.
- Check Step Efficiency stability. Saved Cases 5 and 6 have a similar two-call shape and scores of 0.50 and 1.00.
- Keep `format_answer` output beside the raw assistant prose so Answer Correctness can be reproduced.
- After the catalog exists, inspect one real selection score. The stub score of 0.25 was only a path test.

## What not to do next

- Do not edit the agent or the tools in order to make Day 4's Case 1 and Case 6 scores pass.
- Do not replace the Day 4 baseline tables with a new run until the quarantined goldens and the Argument Correctness check are accepted.
- Do not treat a passing Argument Correctness or Tool Correctness score as proof that the refund was valid.
