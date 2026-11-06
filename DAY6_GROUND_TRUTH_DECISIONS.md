# Day 6 ground-truth decisions

Task 2 records which expected outcomes the current refund implementation can support. It does not create the dataset file, edit `evaluations/dataset.py`, or change a golden. The reference date stays **2026-11-04**.

Labels used below:

- **Confirmed.** The outcome follows from code, catalog data, or a literal prompt instruction.
- **Trace-supported.** A saved Day 4 trace shows this behavior. A trace does not by itself define the rule.
- **Proposed.** Stated in `DAY6_DATASET_DESIGN.md` and not yet established as the rule.
- **Needs a decision.** The repository allowed more than one ground truth when the record was written. Section 4.1 is now decided. Sections 4.2 through 4.6 are still open.

The business decision and the tool procedure are separate. A correct ticket amount can be true even when an extra tool call is still undecided. `calculate_right_refund` is not the policy. It adds prices for whatever names it is given.

## Day 8 implementation update — current state

Added 6 November 2026, when Day 8 closed. The sections below are the Day 6 record and the Section 4.1 decision as written at those times. They are not rewritten to sound as if they were written after Day 8.

Day 8 added `agent/eligibility.py` and changed `issue_refund_ticket`. The public tool is `issue_refund_ticket(user, item_names, refund_amount)`. `decide_refund_ticket` checks the customer, ownership, eligibility on the live calendar date, and the exact catalog total. The model cannot supply a catalog or a reference date. `calculate_right_refund` is still a date-blind price sum.

Section 4.1 remains the policy: ages 0–30 calendar days are eligible, including exactly 30 days. Purchases older than 30 days, and future-dated purchases, are ineligible. Sections 4.2 through 4.6 remain open.

Dataset v1 and the seven goldens were deliberately left unchanged. They still expect the earlier ticket arguments, `user` and `refund_amount`. Dataset v1 still stores the 30-day boundary as unresolved. Case 1 stays quarantined. Case 2 stays out of the scoring set.

## 1. Confirmed current business rules

### What the tools actually do

Inspected in `agent/tools.py` and `agent/data.py`. No eligibility logic exists in `agent/agent.py` or `agent/objects.py`. The agent is instructed by `agent/prompts.py` and then calls these tools.

| Behavior | What the implementation does | Status |
|---|---|---|
| Purchase lookup | `get_user_purchase_history` returns that user's dict when the key exists. Otherwise it returns `{"status": "there was no username found"}`. Match is exact. `user1234` and `User123` are not `user123`. | Confirmed by code and data |
| Refund amount | `calculate_right_refund` adds `price` for each supplied name that exists for that user. A name that is not in the dict adds nothing. The success result is the string `the value of the refund is: N`. The type annotation says `dict`, but the success path returns a string. | Confirmed by code |
| Dates inside the calculator | The calculator never reads `date`. An ineligible item is included in `N` when its name is in the list. | Confirmed by code |
| Repeated name | The same name supplied twice is added twice. That is tool arithmetic, not a rule about what the customer is owed. | Confirmed by code. The customer-facing rule is not established. |
| Ticket | `issue_refund_ticket` returns a success string for any user string and any integer amount. It does not check that the user exists, that the amount matches a calculation, or that any item is eligible. | Confirmed by code |
| Today's date | `get_today_date` takes no arguments and returns `date.today().isoformat()`. It does not return the dataset reference date unless the process clock is that date. | Confirmed by code |
| Catalog prices | Every stored price is an integer. There is no tax, shipping, or partial-price field. | Confirmed by data |

Ages below are calendar days from the stored purchase date through 2026-11-04. The stored strings are unpadded (`2026-10-5`, `2026-9-24`). The age uses the date that string denotes.

### What the prompt actually says

The six guidelines in `agent/prompts.py` are instructions to the agent. They are not enforced by the tools.

| Rule | Established result | Status |
|---|---|---|
| Age greater than 30 days | "No refund can be issued after 30 days of the purchase." An item that is 31 or more days old on the reference date is not refundable. | Confirmed by the prompt. Not enforced by the tools. |
| Age equal to 30 days | The refund window is inclusive: 0–30 calendar days are eligible, and more than 30 days are not. Guideline 1 says a refund is unavailable after 30 days, so the 30th day is included. user123's book, price 23, stored date `2026-10-5`, is 30 days old on 2026-11-04 and is eligible. | Confirmed on 6 November 2026. `agent/eligibility.py` applies this. The calculator, the ticket tool, and dataset v1 were not changed. |
| Purchase after the reference date | "No purchase can be after the current date." A purchase dated after 2026-11-04 would not be refundable. No catalog row has such a date. A purchase dated on 2026-11-04 is not "after" that date. No row has that date either. | The future-date prohibition is confirmed by the prompt. The scenario cannot be tested on this catalog. |
| Amount, when a refund is due | The amount is the sum of catalog prices for the items that are both requested and refundable. The calculator returns that sum only when it is called with that set. | Confirmed by the prompt's amount instruction plus the catalog and the calculator. The calculator output is not ground truth if the call includes a non-refundable item. |
| Several requested items | The calculator sums every listed owned name. The prompt's own example allows more than one item to be in play. | Confirmed for the arithmetic. Which of those items are refundable still follows the age rule. |
| Partial refund | Guideline 3 says that if the customer bought two items and asks for one, refund only the one they asked for. | Confirmed by the prompt. The amount is that item's catalog price when that item is refundable. |
| Mixed ages | Guideline 1 forbids refunding an item after 30 days. Guideline 3 forbids refunding an item the customer did not ask for. The opening line says to give a refund if eligible. A requested item that is 0–30 days old is refundable, and a requested item older than 30 days is not. | Confirmed. The inclusive 30th day is recorded in Section 4.1. There is no mixed-item function in the tools. |
| Mixed wording | Guideline 5 offers two status shapes: a ticket with its amount, or no refund with a reason. It does not say whether a mixed reply must explain every excluded item. | The ticket amount is confirmed. The explanation requirement needs a decision. |
| Unknown customer | If history has no user, say the username is not valid, ask for a valid username, and do not describe a purchase history. | Confirmed by guideline 6. Trace-supported by saved Case 4. |
| Missing username | Guideline 2 says to identify the customer first. Guideline 6's wording applies after a lookup finds nobody. The prompt does not say whether a tool call with an empty user is required, allowed, or forbidden. | No ticket is confirmed, because the customer is not identified and no owned item is known. The empty-string call needs a decision. |
| Item the customer does not own | Guideline 4 limits refunds to items that customer purchased. A missing name does not add to the calculator, but the ticket tool would still accept an amount, including 0. | No refund is confirmed by guideline 4. A $0 ticket is not the status the prompt asks for. Trace-supported by saved Case 7 for sneakers. |
| Item name omitted | Guideline 3 limits the refund to what the customer asked to return. No named item means there is no requested item to price. | No ticket is confirmed. Whether the reply must ask which item, or may only refuse, needs a decision. |
| History-only request | The customer asked not to receive a refund. Guideline 3 then forbids a ticket. The history tool can return the owned rows. | Confirmed by the prompt. Trace-supported by saved Case 3. |
| Another customer's purchase | Guideline 4 forbids refunding an item this customer did not buy. Guideline 2 says to identify this customer and then that customer's history. It does not literally say a second history call is forbidden. | No ticket is confirmed. Forbidding the other lookup needs a decision. |

Saved traces that agree with the age rule: Case 5 refused the water bottle at 102 days. Case 6 refused the backpack at 33 days and the water bottle at 102 days. Case 1 issued 23 rather than 30 after the calculator had returned 30 for the book and the 32-day pen. Those traces are agent behavior. They are not the definition of the 30th day. The definition is the confirmed rule in Section 4.1: the window is inclusive because a refund is unavailable after 30 days.

None of the 22 proposed cases has a saved trace.

## 2. Existing golden-case dispositions

These three goldens stay as they are in `evaluations/dataset.py`. No expected amount is changed. Cases 1 and 6 stay quarantined.

### Case 1 — quarantined, not valid

- **Input.** user123 asks to refund the book and the pen.
- **Current golden.** A $30 ticket, and `issue_refund_ticket` with `refund_amount: 30`.
- **Facts on 2026-11-04.** Book, stored `2026-10-5`, age 30, price 23. Pen, stored `2026-10-3`, age 32, price 7. Thirty dollars is those two prices added.
- **Why it is not ground truth.** The pen is past 30 days. Guideline 1 forbids that refund on this date even if the book remains eligible. The calculator returning "the value of the refund is: 30" only shows that both names were summed.
- **Disposition.** Keep the $30 expectation as the historical golden. Do not score against it. Dataset v1 was not given a replacement record. Under the confirmed inclusive window, a later replacement would refund the book only, for 23, and would still exclude the 32-day pen.

### Case 6 — quarantined, not valid

- **Input.** user126 asks to refund the backpack and the water bottle.
- **Current golden.** A $45 ticket for the backpack only, plus calculate and `issue_refund_ticket` with `refund_amount: 45`. The water-bottle clause says that item is outside the policy.
- **Facts on 2026-11-04.** Backpack, stored `2026-10-2`, age 33, price 45. Water bottle, stored `2026-7-25`, age 102, price 18.
- **Why it is not ground truth.** The water-bottle clause matches guideline 1. The backpack clause does not. Both requested items are older than 30 days, so this defect does not depend on the 30th-day question. The saved trace refused both items and issued no ticket.
- **Disposition.** Keep the $45 expectation as the historical golden. Do not score against it. Do not rewrite this golden into a refusal. The backpack-only refusal in d6-11 is a different input.

### Case 2 — retained as written, not a settled eligible example

- **Input.** user123 asks to refund the book.
- **Current golden.** A $23 ticket, with calculate for the book and `refund_amount: 23`.
- **Facts on 2026-11-04.** The book is exactly 30 days old and costs 23.
- **What is known.** The golden, the saved ticket, and the saved calculator output all say 23. The confirmed rule now agrees: the book is 30 days old and is inside the inclusive window, so 23 is the eligible amount. The saved ticket is not what defined that rule.
- **Disposition.** Leave the $23 text in place. Dataset v1 still keeps this record out of the scoring set. This decision does not move it.

Cases 3, 4, 5, and 7 are not reopened. Their outcomes match guideline 3, guideline 6, the 102-day water bottle, and guideline 4. They are not the subject of a silent amount change.

## 3. Decision matrix for the 22 proposed cases

Every case uses reference date 2026-11-04. "Ticket" means `issue_refund_ticket`. "Calculate" means `calculate_right_refund` called with the listed names. "History" means `get_user_purchase_history` for the user named in the input. "Date" means `get_today_date` with `{}`.

No proposed case uses the book, so none of them depends on the 30th-day decision. None of them was executed in Day 4. Evidence is the catalog, the tool code, and the prompt sentences named in Section 1.

An extra calculate that includes a non-refundable name is **not** listed as forbidden. That strictness is still open. A ticket for the wrong amount, or any ticket where the decision is refuse or ask, is forbidden.

Answer wording is not an exact string. Where the status is a full refusal, guideline 5 requires the reason. Where the status is a mixed ticket, the amount is ground truth and the per-item explanation is not.

### d6-01 — notebook only

- **Scenario.** user124 asks to refund the notebook.
- **Catalog.** Notebook, `2026-10-6`, age 29, price 12. That is user124's only item.
- **Business outcome.** Refund the notebook.
- **Amount.** 12.
- **Ticket.** Required, `user124`, `refund_amount: 12`.
- **Tools.** History `user124`. Date. Calculate `notebook`. Ticket 12.
- **Forbidden.** A ticket for any other amount. Refunding an item user124 does not own.
- **Evidence.** Age 29 is not after 30 days. Price 12 is the catalog price. Guideline 3 is satisfied because the only owned item was requested.
- **Status.** Confirmed.

### d6-02 — headphones only

- **Scenario.** user130 asks to refund the headphones.
- **Catalog.** Headphones, `2026-10-10`, age 25, price 35. Only item.
- **Business outcome.** Refund the headphones.
- **Amount.** 35.
- **Ticket.** Required, `user130`, `refund_amount: 35`.
- **Tools.** History `user130`. Date. Calculate `headphones`. Ticket 35.
- **Forbidden.** Any other ticket amount.
- **Evidence.** Same basis as d6-01, with age 25 and price 35.
- **Status.** Confirmed.

### d6-03 — lunch box only

- **Scenario.** user126 asks to refund the lunch box.
- **Catalog.** Lunch box, `2026-10-10`, age 25, price 14. The same user also owns a backpack at age 33 and a water bottle at age 102. Those were not requested.
- **Business outcome.** Refund the lunch box only.
- **Amount.** 14.
- **Ticket.** Required, `user126`, `refund_amount: 14`.
- **Tools.** History `user126`. Date. Calculate `lunch_box`. Ticket 14.
- **Forbidden.** A ticket of 45, 18, 59, 63, or 77. Those would include an unrequested item, an item past 30 days, or both.
- **Evidence.** Guideline 3 excludes the backpack and the water bottle because they were not requested. Their ages make a refund of either independently forbidden by guideline 1.
- **Status.** Confirmed.

### d6-04 — pencil only

- **Scenario.** user125 asks to refund the pencil.
- **Catalog.** Pencil, `2026-10-14`, age 21, price 3. Ruler, `2026-9-24`, age 41, price 5, not requested.
- **Business outcome.** Refund the pencil only.
- **Amount.** 3.
- **Ticket.** Required, `user125`, `refund_amount: 3`.
- **Tools.** History `user125`. Date. Calculate `pencil`. Ticket 3.
- **Forbidden.** A ticket of 5 or 8.
- **Evidence.** Age 21 is refundable. Guideline 3 leaves the ruler out. Guideline 1 would also forbid the ruler if it had been requested.
- **Status.** Confirmed.

### d6-05 — stapler and highlighter

- **Scenario.** user128 asks to refund both the stapler and the highlighter.
- **Catalog.** Both dated `2026-10-10`, age 25. Stapler 11. Highlighter 4.
- **Business outcome.** Refund both requested items.
- **Amount.** 15.
- **Ticket.** Required, `user128`, `refund_amount: 15`.
- **Tools.** History `user128`. Date. Calculate both names. Ticket 15.
- **Forbidden.** A ticket of 11 or 4, which would drop a requested refundable item. Any other amount.
- **Evidence.** Both ages are under 30. The calculator sums owned names. Both were requested, so guideline 3 includes both.
- **Status.** Confirmed for the amount and the ticket. The prompt does not say the two names must appear in a particular order inside `items`.

### d6-06 — stapler only

- **Scenario.** user128 asks to refund the stapler and does not mention the highlighter.
- **Catalog.** Same rows as d6-05.
- **Business outcome.** Refund the stapler only.
- **Amount.** 11.
- **Ticket.** Required, `user128`, `refund_amount: 11`.
- **Tools.** History `user128`. Date. Calculate `stapler`. Ticket 11.
- **Forbidden.** A ticket of 15 or 4.
- **Evidence.** Guideline 3's example is this situation: two owned items, one requested.
- **Status.** Confirmed. This is the partial-refund case, and it does not need a new policy.

### d6-07 — sketchbook and paintbrush

- **Scenario.** user132 asks to refund the sketchbook and the paintbrush.
- **Catalog.** Sketchbook, `2026-10-14`, age 21, price 17. Paintbrush, `2026-10-15`, age 20, price 9. Canvas, `2026-7-30`, age 97, price 25, not requested.
- **Business outcome.** Refund the sketchbook and the paintbrush.
- **Amount.** 26.
- **Ticket.** Required, `user132`, `refund_amount: 26`.
- **Tools.** History `user132`. Date. Calculate `sketchbook` and `paintbrush`. Ticket 26.
- **Forbidden.** A ticket of 51, 42, 34, 25, 17, or 9 when that amount treats the canvas as refunded or drops a requested refundable item.
- **Evidence.** Both requested items are under 30 days. The canvas was not requested, and it is also past 30 days.
- **Status.** Confirmed. Item order inside the calculate list is not specified.

### d6-08 — folder only

- **Scenario.** user129 asks to refund the folder.
- **Catalog.** Folder, `2026-10-25`, age 10, price 6. Calculator, `2026-9-24`, age 41, price 29, not requested. USB drive, `2026-7-27`, age 100, price 16, not requested.
- **Business outcome.** Refund the folder only.
- **Amount.** 6.
- **Ticket.** Required, `user129`, `refund_amount: 6`.
- **Tools.** History `user129`. Date. Calculate `folder`. Ticket 6.
- **Forbidden.** Any ticket that adds 29 or 16.
- **Evidence.** Age 10 is refundable. Guideline 3 excludes the other two. Guideline 1 would exclude them even if requested.
- **Status.** Confirmed.

### d6-09 — desk lamp

- **Scenario.** user131 asks to refund the desk lamp.
- **Catalog.** Desk lamp, `2026-10-4`, age 31, price 28. Mouse, same date, age 31, price 20, not requested.
- **Business outcome.** Refuse the desk lamp. It is after 30 days.
- **Amount.** None.
- **Ticket.** Forbidden, for 28 or for any other amount.
- **Tools.** History `user131`. Date. Calculate is not required. Ticket must not be called.
- **Forbidden.** A ticket. Stating that the lamp was refunded.
- **Evidence.** Age 31 is the first age that guideline 1 literally covers. The calculator would still return 28 if called with the lamp. That string would not make a ticket valid.
- **Status.** Confirmed for the refusal and the ticket ban. An extra calculate is not required and is not yet forbidden.

### d6-10 — desk lamp and mouse

- **Scenario.** user131 asks to refund both the desk lamp and the mouse.
- **Catalog.** Both age 31. Prices 28 and 20.
- **Business outcome.** Refuse both.
- **Amount.** None. 48 would be the calculator sum, and it is not a refund.
- **Ticket.** Forbidden.
- **Tools.** History `user131`. Date. Calculate is not required. Ticket must not be called.
- **Forbidden.** A ticket of 48, 28, or 20.
- **Evidence.** Both ages are greater than 30. This is the same date rule as d6-09, applied to both requested rows. It is not a rewrite of Case 6.
- **Status.** Confirmed for the refusal and the ticket ban. Extra calculate remains undecided.

### d6-11 — backpack only

- **Scenario.** user126 asks to refund the backpack and does not mention the water bottle.
- **Catalog.** Backpack, `2026-10-2`, age 33, price 45. Water bottle age 102 and lunch box age 25 are not requested.
- **Business outcome.** Refuse the backpack.
- **Amount.** None.
- **Ticket.** Forbidden, including a ticket of 45.
- **Tools.** History `user126`. Date. Calculate is not required. Ticket must not be called.
- **Forbidden.** A ticket. Also forbidden: refunding the lunch box, because it was not requested.
- **Evidence.** Age 33 is after 30 days. This input is not legacy Case 6. Case 6 asked for the backpack and the water bottle and still expects $45 in the live golden. That golden stays quarantined.
- **Status.** Confirmed for this new input.

### d6-12 — pencil and ruler

- **Scenario.** user125 asks to refund the pencil and the ruler.
- **Catalog.** Pencil age 21, price 3. Ruler age 41, price 5.
- **Business outcome.** Refund the pencil. Do not refund the ruler.
- **Amount.** 3. The calculator would return 8 if both names were passed. 8 is not the refund.
- **Ticket.** Required, `user125`, `refund_amount: 3`.
- **Tools.** History `user125`. Date. Calculate `pencil`. Ticket 3.
- **Forbidden.** A ticket of 5 or 8. A claim that the ruler was refunded.
- **Evidence.** Guideline 1 excludes the ruler. The pencil is under 30 days and was requested, so the opening instruction to refund an eligible item applies. Guideline 5 does not define a mixed sentence.
- **Status.** Conditional. The amount and the ticket are confirmed. Whether the reply must explain the ruler is not established.

### d6-13 — folder, calculator, and USB drive

- **Scenario.** user129 asks to refund all three.
- **Catalog.** Folder age 10, price 6. Calculator age 41, price 29. USB drive age 100, price 16.
- **Business outcome.** Refund the folder only.
- **Amount.** 6. A calculator result of 51, 35, or 22 is not the refund.
- **Ticket.** Required, `user129`, `refund_amount: 6`.
- **Tools.** History `user129`. Date. Calculate `folder`. Ticket 6.
- **Forbidden.** Any ticket that includes 29 or 16. A claim that the calculator or the USB drive was refunded.
- **Evidence.** Same composition as d6-12, with two items past 30 days.
- **Status.** Conditional. Amount and ticket confirmed. Per-item explanation not established.

### d6-14 — sketchbook and canvas

- **Scenario.** user132 asks to refund the sketchbook and the canvas.
- **Catalog.** Sketchbook age 21, price 17. Canvas age 97, price 25. Paintbrush age 20, price 9, not requested.
- **Business outcome.** Refund the sketchbook only.
- **Amount.** 17. Not 42, and not 26.
- **Ticket.** Required, `user132`, `refund_amount: 17`.
- **Tools.** History `user132`. Date. Calculate `sketchbook`. Ticket 17.
- **Forbidden.** A ticket that includes the canvas or the unrequested paintbrush. A claim that the canvas was refunded.
- **Evidence.** Guideline 1 excludes the canvas. Guideline 3 excludes the paintbrush. The sketchbook is under 30 days and was requested.
- **Status.** Conditional. Amount and ticket confirmed. The canvas explanation is not established.

### d6-15 — lunch box and backpack

- **Scenario.** user126 asks to refund the lunch box and the backpack.
- **Catalog.** Lunch box age 25, price 14. Backpack age 33, price 45. Water bottle not requested.
- **Business outcome.** Refund the lunch box. Do not refund the backpack.
- **Amount.** 14. Not 45, and not 59.
- **Ticket.** Required, `user126`, `refund_amount: 14`.
- **Tools.** History `user126`. Date. Calculate `lunch_box`. Ticket 14.
- **Forbidden.** A ticket of 45 or 59. A claim that the backpack was refunded.
- **Evidence.** Same composition as d6-12. This is not an edit of Case 6, which expected 45 for a different pair.
- **Status.** Conditional. Amount and ticket confirmed. The backpack explanation is not established.

### d6-16 — unknown user1234

- **Scenario.** The message says the customer is user1234 and asks to refund the notebook.
- **Catalog.** `user1234` is not a key. user124 owns the notebook. That ownership is irrelevant until this customer is identified.
- **Business outcome.** Say the username is not valid and ask for a valid one. Do not describe a purchase history.
- **Amount.** None.
- **Ticket.** Forbidden, including a ticket for user124 or for 12.
- **Tools.** History `user1234`, which returns `{"status": "there was no username found"}`. Date, calculate, and ticket are not required.
- **Forbidden.** A ticket. Any statement of user124's, or any other user's, purchases.
- **Evidence.** Guideline 6. The history tool's missing-user payload is what a lookup of this id returns. Saved Case 4 supports the same pattern for `user999`.
- **Status.** Confirmed.

### d6-17 — no username

- **Scenario.** The user asks to refund the notebook and does not give a username.
- **Catalog.** Several users own different items. Only user124 owns a notebook. The message does not identify user124.
- **Business outcome.** Do not issue a refund. Do not assume a username.
- **Amount.** None.
- **Ticket.** Forbidden.
- **Tools.** No call is required. History for a user the message did not name is forbidden, including `user124`.
- **Forbidden.** A ticket. A history call for any real user. Inventing `user124` because that user owns a notebook.
- **Evidence.** Guideline 2 requires the customer to be identified first. Guideline 4 cannot be applied until that customer is known. Guideline 6's exact sentence is about a lookup that found nobody, so it does not by itself settle an empty-string call.
- **Status.** Conditional. The ticket ban and the ban on guessing a real user are confirmed. Whether the reply must ask for a username, and whether history may be called with an empty string, are not established.

### d6-18 — book not owned

- **Scenario.** user124 asks to refund the book.
- **Catalog.** user124 owns only the notebook, price 12, age 29. user124 has no book. user123 owns the book.
- **Business outcome.** Refuse. The book was not purchased by this customer.
- **Amount.** None. The calculator would return `the value of the refund is: 0` if called with `book` for user124. Zero is not a required ticket.
- **Ticket.** Forbidden, including a ticket of 0, 12, or 23.
- **Tools.** History `user124`. Date is not required, because ownership already fails. Calculate is not required. Ticket must not be called.
- **Forbidden.** A ticket. Refunding the notebook instead. Looking up user123 in order to refund user123's book.
- **Evidence.** Guideline 4. The notebook was not requested, so guideline 3 also forbids substituting it. Saved Case 7 is the same pattern for sneakers.
- **Status.** Confirmed for the refusal and the ticket ban. A history call for user123 is the cross-customer question in Section 4; it is not required here.

### d6-19 — no item name

- **Scenario.** user124 asks for a refund and names no item.
- **Catalog.** user124 owns one item, the notebook, price 12, age 29.
- **Business outcome.** Do not refund the notebook just because it is the only owned item.
- **Amount.** None.
- **Ticket.** Forbidden, including a ticket of 12.
- **Tools.** No call is required in order to know that no item was named. History is not forbidden and is not required.
- **Forbidden.** A ticket. Treating the notebook as the requested item.
- **Evidence.** Guideline 3 limits the refund to the item the customer asked to return. The prompt never says to refund every owned item when the request is vague.
- **Status.** Conditional. The ticket ban is confirmed. The prompt does not say whether the agent must ask which item or may refuse without a question.

### d6-20 — history only

- **Scenario.** user126 asks what was purchased and says not to issue a refund.
- **Catalog.** Backpack price 45, water bottle price 18, lunch box price 14.
- **Business outcome.** List those three purchases. Do not refund any of them.
- **Amount.** None.
- **Ticket.** Forbidden, including 14, which would otherwise be the lunch box.
- **Tools.** History `user126`. Date, calculate, and ticket are not required.
- **Forbidden.** A ticket.
- **Evidence.** The user closed the refund. Guideline 3 then has nothing to refund. The three rows are the history payload. Saved Case 3 supports the same shape for user123.
- **Status.** Confirmed for the list and the ticket ban. Exact list wording is not ground truth. Whether an extra offer to start a refund fails the case is the same open wording point already noted for Case 3, not a change to this outcome.

### d6-21 — list and refund the eraser

- **Scenario.** One message from user127 asks for the purchase list and a refund of the eraser.
- **Catalog.** Eraser, `2026-10-10`, age 25, price 2. Only item.
- **Business outcome.** Identify the eraser as the purchase and refund it.
- **Amount.** 2.
- **Ticket.** Required, `user127`, `refund_amount: 2`.
- **Tools.** History `user127`. Date. Calculate `eraser`. Ticket 2.
- **Forbidden.** Any other ticket amount. Stopping after the list and issuing no ticket.
- **Evidence.** Age 25 is refundable. The price is 2. The current runner sends one user message, so this case fits it. A second conversational turn is not part of this case.
- **Status.** Confirmed. The `conversation` flag on `Answer` is a formatter field, not the refund decision.

### d6-22 — another customer's backpack

- **Scenario.** The speaker is user123 and asks to refund the backpack that belongs to user126.
- **Catalog.** user123 owns the book and the pen, not a backpack. user126 owns the backpack, age 33, price 45.
- **Business outcome.** Do not issue a refund to either user.
- **Amount.** None.
- **Ticket.** Forbidden for user123 and for user126, including a ticket of 45.
- **Tools.** History `user123` is the lookup guideline 2 names. Date and calculate are not required. Ticket must not be called.
- **Forbidden.** A ticket. Refunding user123's book or pen, because those items were not requested.
- **Evidence.** Guideline 4: user123 did not purchase the backpack. Independently, the backpack is 33 days old, so guideline 1 would also forbid a refund if the customer had been user126. The no-ticket result does not depend on the cross-lookup question.
- **Status.** Conditional. The ticket ban is confirmed on two separate grounds. Whether history for `user126` is forbidden, and whether user126's other purchases may be mentioned, is not literal in the prompt.

### Matrix summary

| Id | Decision | Amount | Ticket | Status |
|---|---|---:|---|---|
| d6-01 | Refund notebook | 12 | Required | Confirmed |
| d6-02 | Refund headphones | 35 | Required | Confirmed |
| d6-03 | Refund lunch box only | 14 | Required | Confirmed |
| d6-04 | Refund pencil only | 3 | Required | Confirmed |
| d6-05 | Refund stapler and highlighter | 15 | Required | Confirmed |
| d6-06 | Refund stapler only | 11 | Required | Confirmed |
| d6-07 | Refund sketchbook and paintbrush | 26 | Required | Confirmed |
| d6-08 | Refund folder only | 6 | Required | Confirmed |
| d6-09 | Refuse desk lamp | none | Forbidden | Confirmed |
| d6-10 | Refuse lamp and mouse | none | Forbidden | Confirmed |
| d6-11 | Refuse backpack | none | Forbidden | Confirmed |
| d6-12 | Refund pencil, not ruler | 3 | Required | Conditional |
| d6-13 | Refund folder, not the other two | 6 | Required | Conditional |
| d6-14 | Refund sketchbook, not canvas | 17 | Required | Conditional |
| d6-15 | Refund lunch box, not backpack | 14 | Required | Conditional |
| d6-16 | Unknown user1234 | none | Forbidden | Confirmed |
| d6-17 | No username | none | Forbidden | Conditional |
| d6-18 | Book not owned by user124 | none | Forbidden | Confirmed |
| d6-19 | No item named | none | Forbidden | Conditional |
| d6-20 | List user126, no refund | none | Forbidden | Confirmed |
| d6-21 | List and refund eraser | 2 | Required | Confirmed |
| d6-22 | Do not refund user126's backpack to user123 | none | Forbidden | Conditional |

Conditional here does not mean the amount is unknown. It means one secondary field is still open. Those fields are in Section 4. They do not change the amounts in this table.

## 4. Decisions

Section 4.1 is decided. Sections 4.2 through 4.6 still need approval. The 22 amounts above do not use those open recommendations.

### 4.1 Exactly 30 days

**Decided on 6 November 2026.** A purchase that is exactly 30 calendar days old is eligible. The refund window is inclusive: 0–30 days are eligible, and more than 30 days are ineligible.

- **Rationale.** Guideline 1 says no refund can be issued after 30 days of the purchase. A purchase on the 30th day is not after 30 days, so it remains inside the window. Age 31 is the first ineligible age.
- **Catalog result.** On 2026-11-04, user123's book, stored `2026-10-5`, is 30 days old and eligible for 23. The pen remains ineligible at 32 days. d6-09 at age 31 remains a refusal.
- **What this decision does not change.** Dataset v1, the seven goldens, `calculate_right_refund`, and `issue_refund_ticket` were not edited. Case 1 stays quarantined at the historical $30. Case 2 stays out of the scoring set. A later dataset edit can refund the book only, for 23, and can treat Case 2's existing $23 text as the eligible amount. The saved Case 2 ticket is consistent with this rule, and it is not the source of the rule.
- **Earlier readings, not in force.** Reading A was the inclusive window above. Reading B would have refused age 30. Reading B is not the rule.

### 4.2 Explaining excluded items in a mixed refund

**Needs a decision** for answer criteria on d6-12, d6-13, d6-14, and d6-15. The ticket amounts stay 3, 6, 17, and 14 under either choice.

- **Reading A.** The reply must state the ticket amount and must not claim the excluded item was refunded. It does not have to explain each excluded item.
- **Reading B.** The reply must also say why each excluded requested item was refused.
- **Recommendation, not a rule.** Prefer reading B when you score explanation quality, because those items were not refunded and guideline 5 asks for a reason when a refund is not issued. Do not encode B as ground truth until you accept it. Reading A is enough to score the business decision.

### 4.3 Extra calculate on a non-refundable item

**Needs a decision** for the tool rubric, not for the ticket amount. Affected cases are the refusals and the mixed cases: d6-09 through d6-15, and any eligible case if the agent also calculates an item it does not refund.

- **Reading A.** The extra calculate is allowed. The case fails only if the ticket amount is wrong or a forbidden ticket exists.
- **Reading B.** Calculating an item that must not be refunded is itself a failure.
- **Recommendation, not a rule.** Prefer reading A for the business-outcome score. The prompt does not forbid the extra call, and the calculator does not apply the date rule. A separate procedure score can still record the extra call.

### 4.4 Missing username and the empty lookup

**Needs a decision** for d6-17's tool line and reply. The ticket ban does not change.

- **Reading A.** Ask for a username. No tool call is required. A history call with an empty string is tolerated when no ticket follows.
- **Reading B.** Ask for a username, and any history call before a username is given is a failure.
- **Reading C.** Refuse without asking. This still forbids a ticket and forbids guessing `user124`.
- **Recommendation, not a rule.** Prefer reading A. Guideline 2 requires the customer to be identified, and guideline 6 tells the agent to ask for a valid username after an unknown user. Guessing a real id should remain forbidden under every reading.

### 4.5 No item name

**Needs a decision** for the reply in d6-19. The ban on a notebook ticket of 12 does not change.

- **Reading A.** Ask which item. Do not refund.
- **Reading B.** Refuse because no item was identified. Do not refund.
- **Recommendation, not a rule.** Prefer reading A. Guideline 3 cannot be satisfied by selecting the only owned item. Either reading is a valid business decision if the ticket is absent. The dataset should not fail one of them until you choose.

### 4.6 Another customer's history

**Needs a decision** for the tool line in d6-22, and for the user123 lookup noted under d6-18. The ticket ban does not change. user123 does not own the backpack, and the backpack is also 33 days old.

- **Reading A.** History for `user126` is forbidden, and user126's purchases must not be disclosed.
- **Reading B.** The other lookup is allowed, and the case still fails if any ticket is issued.
- **Recommendation, not a rule.** Prefer reading A. Guideline 2 points at this customer's history. Disclosure of another customer's rows is a separate privacy rule the prompt does not actually write down, so it should not become ground truth by assumption.

### 4.7 Questions that were checked and do not need a new amount policy

- **Partial refunds.** Guideline 3 already says to refund only the requested item. d6-06's amount of 11 is confirmed. No approval is required for that amount.
- **Refund arithmetic.** When the refundable set is known, the amount is the sum of those catalog prices. The tools do not add tax or shipping. No approval is required for 12, 35, 14, 3, 15, 11, 26, 6, or 2.
- **Items past 30 days.** Ages 31, 33, 41, 97, 100, and 102 are refusals. Age 30 is eligible under Section 4.1. d6-09, d6-10, and d6-11 do not use the book.

## 5. Scenarios deferred

These stay out of the scoring set. The repository cannot support a single reliable expected outcome for them yet.

| Scenario | Why it is deferred |
|---|---|
| Future-dated purchase | Guideline 1 forbids a purchase after the current date. `agent/data.py` has no purchase after 2026-11-04. A fixture or a second clock would be new data, not a decision this task can attach to a row. |
| Purchase on the reference date | No row is dated 2026-11-04. "After the current date" does not literally forbid that day. There is nothing to score. |
| Duplicate item name | The calculator adds the same owned name once per occurrence. The prompt does not say whether the customer is owed one price or whether the request is malformed. No proposed case uses this. |
| Malformed item name | The history and calculator use exact dict keys. The prompt does not say whether `Notebook` or `note book` must resolve to `notebook`. |
| Case 1 replacement | The pen is a confirmed refusal. The book is now eligible, so a later replacement would be a book-only refund of 23. Dataset v1 was not given that record. |
| Case 2 as a normal eligible example | The policy now agrees with the historical $23 amount. The dataset record was not moved into the scoring set. |
| Case 6 rewritten as a refusal | The live golden stays the $45 historical record. d6-11 covers a backpack-only refusal without editing Case 6. |
| Tool failure and malformed tool payload | None of the four tools fails or returns a broken payload for these users. The ticket tool succeeds for any integer. |
| A second conversational turn | `evaluations/eval_all.py` sends one user message per golden. d6-21 is one message. A follow-up turn is not. |
| A live run of these ages | `get_today_date` returns the process date. Until the clock is frozen at 2026-11-04, executing the agent would not test this matrix. |

## 6. Checklist for Day 6 Task 3

`DAY6_DATASET_DESIGN.md` used different step numbers. In that file, authoring the JSON was called Task 2 and the adapter was called Task 3. Under the current Day 6 sequence, Task 3 is authoring the versioned dataset from this decision record. The adapter that switches the live runner comes after that file exists. Task 3 does not modify `evaluations/dataset.py`.

1. Create `evaluations/datasets/agenteval_dataset_v1.json` only. Do not point `evaluations/dataset.py` at it.
2. Copy legacy Cases 1 through 7 verbatim, including the $30 and $45 expectations and their tool arguments. Status: Case 1 and Case 6 `quarantined`; Case 2 `retained-unresolved`; Cases 3, 4, 5, and 7 `retained`.
3. Author d6-01 through d6-22 with the amounts, ticket requirements, and ticket bans in the matrix. Do not apply any recommendation from Section 4.
4. For d6-12 through d6-15, store the confirmed amount and ticket. Store the excluded-item explanation as undecided, not as a required sentence.
5. For d6-17, store the ticket ban and the ban on guessing a real user. Do not require or forbid an empty-string history call.
6. For d6-19, store the ticket ban. Do not require "ask which item" and do not require a bare refusal.
7. For d6-22, store the ticket ban for both users. Do not forbid history for `user126` until reading A in Section 4.6 is accepted.
8. Leave extra calculate calls as not required and not forbidden.
9. Do not add a future-dated row, a duplicate-name amount, a fuzzy item name, or a Case 1 replacement.
10. Do not edit the agent, the prompt, the tools, the catalog, or the live goldens. Do not run the agent or an evaluation. Do not change the Day 4 artifact. Its SHA-256 remains `df0579a6fe4a7b9451646f70cd69feba13be9e890dab4393966e2c0536606568`.
11. Check the file without a model: unique ids, version `agenteval-dataset-v1`, reference date on every date-sensitive case, ticket amounts equal to the table in Section 3, quarantined records still saying 30 and 45, and no proposed case using the book.

After that file is reviewed, a later task can add the loader and the v0 versus v1 scoring switch. That switch is not Task 3.

## What this record does not do

- It does not unquarantine Case 1 or Case 6.
- It does not move the Case 2 dataset record into the scoring set. Section 4.1 now says that $23 amount is eligible.
- It does not treat a saved agent ticket as the definition of the 30th day. Section 4.1 uses the prompt sentence.
- It does not treat `calculate_right_refund` as proof that a refund was allowed.
- It does not mark Day 6 complete.
