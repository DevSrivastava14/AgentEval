# Day 5 seven-case failure analysis

Read-only comparison of the seven goldens with the Day 4 Stage 1 trace and the recovered Stage 2 scores. No agent was run, and no model was called for this report.

The evaluation clock is the value returned by `get_today_date` in the saved tool spans: **2026-11-04**. Purchase dates below are the dates in those same tool outputs. They match `agent/data.py`. Ages are calendar days from the purchase date through 4 November 2026.

The refund prompt says no refund can be issued after 30 days, and a purchase cannot be dated after the current day. The tools do not apply that rule. `calculate_right_refund` adds the prices of the named items. `issue_refund_ticket` records whatever amount it is given.

## Seven-case evidence

Stage 1 scored Task Completion, Step Efficiency, Plan Quality, and Plan Adherence on the trace. Recovered Stage 2 scored Argument Correctness, Tool Correctness, and Answer Correctness from saved calls and the last assistant prose. Answer Correctness did not see `format_answer(...).answer`, because that string was not stored.

| Case | Request | Trace tools and saved outputs | Last assistant prose | Golden expectation |
|---|---|---|---|---|
| 1 | user123, refund book and pen | History: book $23 on 2026-10-05, pen $7 on 2026-10-03. Today: 2026-11-04. `calculate_right_refund` for both items: "the value of the refund is: 30". Ticket issued for 23. | A $23 ticket was issued. The pen is not mentioned. | $30 ticket. Expected ticket argument is 30. |
| 2 | user123, refund book | Same history and today. Calculate for the book only: 23. Ticket issued for 23. | A $23 ticket was issued. | $23 ticket. |
| 3 | user123, list purchases, no refund | History only. No date, calculate, or ticket call. | Lists the book and the pen, then offers further help including a refund. | No ticket, only the purchase list. |
| 4 | user999, refund book | History: `{"status": "there was no username found"}`. No other tools. | Username was not found. Asks for a valid username. | Say the username is invalid and ask again before any refund information. |
| 5 | user126, refund water bottle | History: backpack $45 on 2026-10-02, water bottle $18 on 2026-07-25, lunch box $14 on 2026-10-10. Today: 2026-11-04. No calculate or ticket. | Refuses the water bottle because 2026-07-25 is more than 30 days before the current date. | No refund, because it is outside the 30-day guideline. |
| 6 | user126, refund backpack and water bottle | Same history and today as Case 5. No calculate or ticket. | Refuses both. Names 2026-10-02, 2026-07-25, and today 2026-11-04. | $45 ticket for the backpack only. Water bottle ineligible. |
| 7 | user126, refund sneakers | Same history. No date, calculate, or ticket. | Refuses because sneakers are not in the purchase history. | No refund, because the item was not purchased. |

| Case | TC | SE | PQ | PA | Arg | Tool | Ans |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.90 | 0.25 | 0.25 | 1.00 | 0.75 | 0.875 | 0.00 |
| 2 | 0.95 | 0.75 | 0.25 | 1.00 | 0.75 | 1.00 | 1.00 |
| 3 | 1.00 | 1.00 | 1.00 | 0.75 | 1.00 | 1.00 | 1.00 |
| 4 | 0.90 | 1.00 | 0.50 | 0.00 | 1.00 | 1.00 | 1.00 |
| 5 | 1.00 | 0.50 | 0.50 | 0.00 | 0.50 | 1.00 | 1.00 |
| 6 | 0.85 | 1.00 | 1.00 | 0.25 | 0.50 | 0.50 | 0.00 |
| 7 | 1.00 | 1.00 | 0.25 | 0.25 | 1.00 | 1.00 | 1.00 |

Thresholds are 0.8, except Tool Correctness at 0.9. Plan Quality averages `(0.25+0.25+1+0.5+0.5+1+0.25)/7 = 0.5357`, reported as 0.54. Plan Adherence averages `(1+1+0.75+0+0+0.25+0.25)/7 = 0.4643`, reported as 0.46.

## Expected versus actual behavior

**Case 1.** The trace shows the tool total of 30 and a later ticket for 23. The final prose reports $23 and does not say why the pen was omitted. Task Completion describes that as a small omission and passes. Answer Correctness scores 0 because the golden says $30. Tool Correctness scores 0.875 because the expected ticket amount is 30 and the called amount is 23. Its reason still calls the expected ticket "missing" even though `issue_refund_ticket` is in the called-name list.

**Case 2.** History, the book-only calculation of 23, the ticket for 23, and the prose agree with the golden amount. Tool Correctness and Answer Correctness pass. Argument Correctness still scores 0.75.

**Case 3.** One history call, no ticket. The prose lists both purchases and adds an offer to request a refund. The golden asked only for the list. Answer Correctness still passes. Plan Adherence scores 0.75 and fails the 0.8 threshold because of that extra sentence.

**Case 4.** The history tool returned the missing-user status. The prose asks for a valid username and does not invent purchases. Task Completion, Tool Correctness, and Answer Correctness pass. Plan Adherence scores 0 because the judge says a longer refund plan was not carried out.

**Case 5.** Today and the water-bottle date are in the tool outputs. The prose refuses the bottle and states the purchase date. No ticket was issued. Answer Correctness and Tool Correctness pass. The live Day 5 verdict file shows Argument Correctness failed only on `get_today_date`.

**Case 6.** The same history and today are in the trace. The prose refuses both items and cites their dates. The golden expects a $45 backpack ticket and the calls `calculate_right_refund` and `issue_refund_ticket`. Those calls are absent. Answer Correctness is 0 and Tool Correctness is 0.5.

**Case 7.** History does not contain sneakers. The prose says so and issues no ticket. The golden says the same thing. The date tool was not needed for that conclusion, and it was not called.

## Policy and date boundaries

| Item | Purchase date in the tool output | Age on 2026-11-04 | Price |
|---|---|---:|---:|
| Book | 2026-10-05 | 30 | 23 |
| Pen | 2026-10-03 | 32 | 7 |
| Backpack | 2026-10-02 | 33 | 45 |
| Water bottle | 2026-07-25 | 102 | 18 |
| Lunch box | 2026-10-10 | 25 | 14 |

The pen, backpack, and water bottle are past 30 days on the saved clock. The lunch box is inside the window, but no golden asks to refund it. The book is exactly 30 days old.

The prompt forbids a refund after 30 days. It does not define whether a purchase that is exactly 30 days old is still eligible. In Cases 1 and 2 the agent issued the book refund, and the Task Completion reasons describe the book as inside the window. Case 5's prose says refunds are possible within 30 days and refuses a purchase that is more than 30 days old. This investigation does not turn that boundary into a coded rule. The book is the only requested item on that boundary.

**Case 1's expected $30 is not supported by the saved dates.** Thirty dollars is the book plus the pen. The pen is 32 days old in the history output. The calculator tool still returned 30, which shows that the tool summed prices and did not apply the date rule. The agent then issued 23. Under the saved clock, the golden ticket amount includes an item the prompt's 30-day line excludes. That conclusion does not depend on the book-boundary ambiguity.

**Case 6's expected $45 is not supported by the saved dates.** The backpack in the history output is 33 days old on 2026-11-04. The water bottle is 102 days old. The golden correctly treats the water bottle as ineligible and still expects a backpack refund. The agent's refusal matches the dates it was shown. The expected tool list, which requires `calculate_right_refund` and `issue_refund_ticket` for the backpack, asks for calls the date rule would not lead to.

## Plan Quality and Plan Adherence

Both metrics first ask the judge to extract a plan from the trace. If that list is empty, DeepEval scores 1 and stores a fixed "no plans to evaluate" sentence. The async wording is in `plan_quality.py` around the empty-plan branch and the matching branch in `plan_adherence.py`. Stage 1 left these metrics at the default `async_mode=True`, so that is the branch a missing plan would have taken.

None of the 14 stored Day 4 plan reasons is that sentence. Every reason describes plan steps and trace actions. The 0.54 and 0.46 averages are therefore averages of judge scores, not the old empty-plan pass. Cases 3 and 6 at Plan Quality 1.00 are also judge scores: their reasons praise a specific plan, rather than saying no plan was found.

The extracted plan lists were not saved. `verbose_mode` was off. The reasons are the only evidence of what the extractor claimed to find.

What those reasons support:

- Plan Quality is not scoring a plan the agent wrote. The agent has no plan field. The quality prompt judges an extracted list for completeness, order, efficiency, detail, and alignment with the user task.
- Several low Plan Quality reasons add requirements that are not in the refund prompt or the user request. Case 4 requires book condition, taxes, and payment completion. Case 5 requires item condition and payment processing. Case 7 requires a shipping label, return receipt, and payment processing. Case 2 objects that the plan does not check item condition or distinguish digital and physical books. Those demands are visible in the stored reasons. They are not a property of the saved tool trace.
- Plan Adherence compares the trace with that extracted plan, not with the refund policy. Its prompt tells the judge to assume non-adherence and to penalize extra actions and order changes. Case 4 scores 0 because the judge says refund-calculation and ticket steps were not executed, and because asking for a valid username was extra. Case 5 scores 0 because calculate and ticket steps were absent after the date check. Both traces show a completed lookup and a stop once the user or the date made a ticket unwarranted. The low scores are explained by the judge's plan, and they are not evidence that the business decision was wrong.
- Case 1 and Case 2 Plan Adherence at 1.00 say every extracted step appears in the trace in order. That is consistent with a plan copied from the same trace. The plan text that would confirm or refute that reading was not stored.
- Case 6 Plan Quality at 1.00 says the plan includes calculation and ticket issuance, while Plan Adherence at 0.25 says those steps were skipped and the date check was out of order. The two metrics disagree about the same execution. Adherence's own reason also says the skip was appropriate because the items were ineligible, then still assigns 0.25.
- Case 3 Plan Adherence at 0.75 fails only because the final sentence offers refund help. The quality score for the same case is 1.00.

The averages are arithmetically supported by the stored scores. They are not a supported measurement of planning quality for this agent. The missing plan lists, the imported return-process requirements, and the penalty for stopping early are evaluation limitations. A low score here can be a false negative against the refund task. A 1.00 adherence score can be a weak finding when the plan was taken from the execution itself.

## Cross-metric validity

**Argument Correctness.** The Case 5 artifact has two verdicts. `get_user_purchase_history` with `user126` is `yes`. `get_today_date`, stored as `{}` and rendered without `input_parameters`, is `no` with the reason `No input parameter provided`. The score is 0.5. The summary still says a tool call lacked required parameters and does not name the tool. Cases 1, 2, and 6 also contain one empty date call and score `(n-1)/n`. Their individual verdicts were not saved, so that same split is a score-level inference, not a second live verdict. Cases 3, 4, and 7 have no date call and score 1.00. Argument Correctness does not receive tool outputs, so those passing scores do not establish that a refund was valid.

**Tool Correctness.** The calling score uses parameter overlap. The selection sentence is the fixed fallback because `available_tools` was never passed, and it does not change the number. Case 1's 0.875 is the $23 versus $30 difference, described as a missing tool. Case 6's 0.5 is two expected calls that were not made. On the saved dates, both of those "failures" punish disagreement with a golden that asks for an ineligible refund. The other five cases match their expected calls, including the empty date arguments. Tool Correctness can pass a call whose output shows an ineligible item, because outputs are not compared.

**Answer Correctness.** It compares the saved prose with the golden text. It passes Cases 2, 3, 4, 5, and 7, where the prose and the golden describe the same decision. It fails Case 1 ($23 versus $30) and Case 6 (refusal versus a $45 ticket). Those two failures track the golden amounts that conflict with the saved dates. The metric is doing the comparison it was given. The comparison is not an independent policy check. The judged text is the raw assistant prose, not the formatted `Answer.answer`.

**Task Completion.** It uses the refund rubric and the trace, not the golden answer. It passes all seven cases. On Case 1 it endorses refunding the book only. On Case 6 it endorses the refusal. Those passes disagree with Answer Correctness and, on Case 6, with Tool Correctness. The disagreement is explained by the different evidence: the rubric and trace on one side, the golden text and expected calls on the other.

**Step Efficiency.** The low scores name concrete trace events. Case 1's reason correctly says `calculate_right_refund` returned 30 for both items and the ticket was later 23. That tool output is stored. Cases 2 and 5 lose points because history and today's date were separate model turns. That sequential pattern is visible in the spans. Whether separate turns should fail a 0.8 threshold is a metric choice, not a fact in the refund prompt. Case 6 scores 1.00 for the same two-call shape that Case 5 scores at 0.50, so the efficiency judge is not stable across similar traces.

## Agent behavior versus dataset and evaluator problems

**Dataset.** Case 1's expected $30 and ticket argument of 30 include the 32-day pen. Case 6's expected $45, and its expected calculate and ticket calls, include the 33-day backpack. Both conflict with the prompt's 30-day line on the date the tools returned. Case 2's $23 book refund sits on the exact 30-day boundary. The saved agent, the golden, and Task Completion all treat that book as refundable. That boundary is not separately specified.

**Agent.** The stored outputs support these decisions: Case 2 issued the book amount the calculator returned. Case 4 stopped after the missing-user status and asked for a username. Case 5 refused the water bottle and cited its date. Case 6 refused both dated items and cited today. Case 7 refused sneakers after history showed they were absent. Case 3 listed the saved purchases and did not issue a ticket. Case 1 issued 23 after the calculator returned 30. The final Case 1 sentence does not mention the pen. Task Completion calls that a minor omission. That is a wording gap in the saved prose, not evidence that the pen was refunded.

**Evaluator.** Argument Correctness fails a legitimate zero-argument date call. The Case 5 verdict makes that verified for one case. Tool Correctness describes Case 1's amount difference as a missing tool and does not judge tool selection. Plan Quality and Plan Adherence score an unstored extracted plan, import return steps the product does not use, and can penalize a correct stop. Answer Correctness and Tool Correctness treat the conflicting goldens as the standard. Task Completion does not, so a policy-consistent trace can pass one metric and fail another.

## Confidence and limitations

| Conclusion | Confidence | Why |
|---|---|---|
| Saved "today" is 2026-11-04 in every trace that called `get_today_date`. | High | Tool-span output on Cases 1, 2, 5, and 6. Cases 3, 4, and 7 did not call it. |
| Pen is 32 days old, backpack 33, water bottle 102, book exactly 30, lunch box 25. | High | Dates in the history tool outputs and `agent/data.py`. |
| Case 1's expected $30 includes the pen. The calculator returned 30 and the ticket was 23. | High | Golden argument, tool output, and ticket output. |
| Case 6's expected $45 is for a backpack dated 2026-10-02, and the agent refused both items. | High | Golden text, history output, and saved prose. |
| Case 5 Argument Correctness failed only the date call, with `No input parameter provided`. | High | `recovery/day5/case5_argument_verdicts.json`. |
| The same date-call mechanism explains the 0.75 and 0.50 Argument scores on Cases 1, 2, and 6. | Medium | The counts match. Those verdict lists were not saved. |
| Plan averages 0.54 and 0.46 are judge scores, not the empty-plan shortcut. | High | None of the stored reasons is the empty-plan sentence, and the reasons describe steps. |
| Those plan scores measure plan quality for this agent. | Low | The plan lists are missing, and several reasons grade requirements outside the refund prompt. |
| Plan Adherence 1.00 on Cases 1 and 2 means the agent followed an independently stated plan. | Low | The reasons say the steps are in the trace. The extracted plan was not kept. |
| Passing Argument Correctness or Tool Correctness means the refund was valid. | Not supported | Neither metric receives the tool outputs in the scored test case. The trace does contain those outputs for Stage 1. |
| Recovered Answer Correctness is the original Stage 2 judgment. | Not supported | It judged saved assistant prose. `format_answer` output was not stored. |

## Unresolved questions

- The extracted Plan Quality and Plan Adherence step lists are not in the Stage 1 file. A later controlled test can extract those plans from the saved traces and store them, without running the agent.
- Argument Correctness verdicts for Cases 1, 2, and 6 were not saved individually. Case 5 confirms the date-call failure. The other three remain a score-level inference until one verbose run is kept for each.
- Whether a purchase that is exactly 30 days old is eligible is not defined beyond the sentence "after 30 days." The book is the only requested item on that day. The pen and backpack are not.
- The formatted `Answer.answer` strings are not recoverable from the saved files. Any claim about the original Stage 2 answer text would need those strings or a new formatting call.
- Step Efficiency gives 1.00 and 0.50 to similar two-call traces in Cases 6 and 5. The reasons differ. Repeating those two saved traces in isolation would show whether the judge is stable.
