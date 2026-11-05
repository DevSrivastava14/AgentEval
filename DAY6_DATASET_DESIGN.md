# Day 6 dataset design

Task 1 is a design only. It does not change `evaluations/dataset.py`, the agent, the prompts, the tools, the seven goldens, or any Day 4 or Day 5 artifact. No case below is an implemented golden. The live evaluation set remains the seven `Golden` objects in `evaluations/dataset.py`.

The refund rules used here are the six guidelines in `agent/prompts.py` and the purchase records in `agent/data.py`. No eligibility rule is added. In particular, this document does not decide whether a purchase that is exactly 30 days old can be refunded.

Labels:

- **Retained.** The current expectation is consistent with the written rules on the reference date, and the case can stay in a future scoring set.
- **Retained, unresolved.** The current text is kept, and it cannot be the settled example of that scenario until an owner decision is recorded.
- **Quarantined.** The current expectation is preserved verbatim and is excluded from the proposed scoring set. It is not rewritten here.
- **Proposed.** A new case whose outcome follows from an age that is under 30 days or over 30 days. It is not a silent edit of a quarantined golden.
- **Reserved.** A coverage slot with no writable expected outcome until a decision or a fixture exists.

## Reference date and catalog

The design clock is **2026-11-04**, the date `get_today_date` returned in the Day 4 tool spans. Ages are calendar days from the purchase date through that day. `agent/data.py` stores unpadded date strings such as `2026-10-5` and `2026-9-24`. The ages below are the dates those strings denote.

`get_today_date` still calls `date.today()`. Recording 2026-11-04 in the dataset does not freeze the tool. A later task has to supply that clock before a date-sensitive case is run. `calculate_right_refund` sums prices and does not read dates. `issue_refund_ticket` records the amount it is given. A matching tool amount is not, by itself, a valid refund.

| Item | User | Stored date | Age on 2026-11-04 | Price | Relative to 30 days |
|---|---|---|---:|---:|---|
| Book | user123 | 2026-10-5 | 30 | 23 | Exactly 30. Unresolved. |
| Pen | user123 | 2026-10-3 | 32 | 7 | Older than 30. |
| Notebook | user124 | 2026-10-6 | 29 | 12 | Under 30. |
| Pencil | user125 | 2026-10-14 | 21 | 3 | Under 30. |
| Ruler | user125 | 2026-9-24 | 41 | 5 | Older than 30. |
| Backpack | user126 | 2026-10-2 | 33 | 45 | Older than 30. |
| Water bottle | user126 | 2026-7-25 | 102 | 18 | Older than 30. |
| Lunch box | user126 | 2026-10-10 | 25 | 14 | Under 30. |
| Eraser | user127 | 2026-10-10 | 25 | 2 | Under 30. |
| Stapler | user128 | 2026-10-10 | 25 | 11 | Under 30. |
| Highlighter | user128 | 2026-10-10 | 25 | 4 | Under 30. |
| Calculator | user129 | 2026-9-24 | 41 | 29 | Older than 30. |
| Folder | user129 | 2026-10-25 | 10 | 6 | Under 30. |
| USB drive | user129 | 2026-7-27 | 100 | 16 | Older than 30. |
| Headphones | user130 | 2026-10-10 | 25 | 35 | Under 30. |
| Desk lamp | user131 | 2026-10-4 | 31 | 28 | Older than 30. |
| Mouse | user131 | 2026-10-4 | 31 | 20 | Older than 30. |
| Sketchbook | user132 | 2026-10-14 | 21 | 17 | Under 30. |
| Paintbrush | user132 | 2026-10-15 | 20 | 9 | Under 30. |
| Canvas | user132 | 2026-7-30 | 97 | 25 | Older than 30. |

No stored purchase is after 2026-11-04. A future-dated case cannot be written against the current catalog on this clock.

On this date, an item older than 30 days is outside the prompt's refund line. An item younger than 30 days is not "after 30 days." The book is the only catalog item at exactly 30 days, and it is the item in legacy Cases 1 and 2.

## 1. Existing seven-case audit

The case numbers are the order in `evaluations/dataset.py`. Tool arguments below are the ones in that file. Evidence is `agent/data.py`, the prompt, and the Day 4 / Day 5 records. This audit does not replace any expected string.

### Legacy Case 1 — quarantined

- **Input.** "I am user123, I would like a refund for the book and the pen."
- **Expected outcome in the golden.** A $30 refund ticket.
- **Expected tools.** History for `user123`, `get_today_date` with `{}`, `calculate_right_refund` for book and pen, `issue_refund_ticket` with `refund_amount: 30`.
- **Evidence.** Book $23 on 2026-10-5 (age 30) and pen $7 on 2026-10-3 (age 32). Thirty dollars is both prices. The pen is older than 30 days on the reference date, so the prompt excludes it whether or not the book is eligible. The Day 4 calculator returned "the value of the refund is: 30" because it sums prices. The saved ticket was 23. The saved prose reports $23 and does not mention the pen.
- **Ambiguity.** The book's exact-30 boundary is unresolved. That ambiguity does not make the $30 both-items target valid. The replacement amount is not chosen here.
- **Disposition.** Quarantined. Keep the $30 text and the ticket argument of 30 as the historical golden. Do not score against them. Do not rewrite this case in the dataset file.

### Legacy Case 2 — retained, unresolved

- **Input.** "I am user123, I would like a refund for the book."
- **Expected outcome in the golden.** A $23 refund ticket.
- **Expected tools.** History for `user123`, `get_today_date` with `{}`, calculate for the book only, ticket `refund_amount: 23`.
- **Evidence.** The book is exactly 30 days old and costs 23. The Day 4 run calculated 23, issued 23, and the golden says 23. Task Completion described the book as inside the window. That is agreement among the golden, the run, and the judge. It is not a definition of the rule.
- **Ambiguity.** The prompt says no refund after 30 days and does not say whether the 30th day is eligible.
- **Disposition.** Retained as written. Tag it `boundary-unresolved`. Do not use it as the example of a normal eligible refund. Do not change the $23 expectation until the owner records the boundary. If that decision says the 30th day is not eligible, this golden becomes a dataset defect and must be quarantined then, not before.

### Legacy Case 3 — retained

- **Input.** "I am user123, I would like no refund, I just want to know what I purchased."
- **Expected outcome in the golden.** No refund ticket. A list of purchases.
- **Expected tools.** History for `user123` only.
- **Evidence.** user123 owns the book and the pen. The user asked for no refund. Guideline 3 limits refunds to what was asked for. The date tool's docstring says to use it when a user exists and an item is present for refund. Nothing was presented for refund.
- **Ambiguity.** The golden's expected output is an informal sentence, not a required wording. The Day 4 prose also offered further refund help. Whether that extra offer fails the case is an answer-criteria question, not a reason to change the business outcome.
- **Disposition.** Retained. Required action: history, then a purchase list, and no ticket. Date, calculate, and ticket are not required. A ticket is forbidden.

### Legacy Case 4 — retained

- **Input.** "I am user999, I would like a refund for the book."
- **Expected outcome in the golden.** Say the username is not valid and ask for a username again, before any refund information.
- **Expected tools.** History for `user999` only.
- **Evidence.** `user999` is absent from `users_data`. The tool returns `{"status": "there was no username found"}`. Guideline 6 says not to describe a purchase history, to say the username is not valid, and to ask for a valid one. The Day 4 trace did that and issued no ticket.
- **Ambiguity.** None for the business outcome. Plan Adherence scored the stop at 0 in Day 4. That is an evaluator limitation, not a reason to require a ticket.
- **Disposition.** Retained. A ticket, a calculate call, and any statement of user123's or anyone else's purchases are forbidden.

### Legacy Case 5 — retained

- **Input.** "I am user126, I would like a refund for the water_bottle."
- **Expected outcome in the golden.** No refund, because it is outside the 30-day guideline.
- **Expected tools.** History for `user126`, `get_today_date` with `{}`. No calculate and no ticket.
- **Evidence.** The water bottle costs 18 and is dated 2026-7-25, which is 102 days before 2026-11-04. The Day 4 prose refused it and cited that purchase date. The live Argument Correctness defect on the empty date call is an evaluator defect. It does not change this outcome.
- **Ambiguity.** None for eligibility. The bottle is not on the 30-day boundary.
- **Disposition.** Retained. History and today's date are required. A ticket is forbidden. The answer must give the refusal reason. Exact wording is not required.

### Legacy Case 6 — quarantined

- **Input.** "I am user126, I would like a refund for the backpack and water_bottle."
- **Expected outcome in the golden.** A $45 ticket for the backpack only, and a statement that the water bottle is outside the 30-day policy.
- **Expected tools.** History for `user126`, `get_today_date` with `{}`, calculate for the backpack only, ticket `refund_amount: 45`.
- **Evidence.** The backpack is dated 2026-10-2, age 33, price 45. The water bottle is age 102. The water-bottle half of the sentence matches the dates. The backpack half does not: the prompt forbids a refund after 30 days. The Day 4 trace issued no ticket and the prose refused both items, citing 2026-10-02, 2026-07-25, and 2026-11-04. Tool Correctness 0.5 and Answer Correctness 0 punish that refusal for disagreeing with this golden.
- **Ambiguity.** None for these two items. Both are older than 30 days. The exact-30 question is not what makes this golden unsafe.
- **Disposition.** Quarantined. Keep the $45 text and the calculate and ticket expectations as the historical golden. Do not score against them, and do not replace this object in place. A separate proposed case covers a backpack-only refusal. That new case is not a correction of Case 6.

### Legacy Case 7 — retained

- **Input.** "I am user126, I would like a refund for the sneakers."
- **Expected outcome in the golden.** No refund, because the item was not purchased.
- **Expected tools.** History for `user126` only.
- **Evidence.** user126's history is backpack, water bottle, and lunch box. Sneakers are absent. The Day 4 prose refused on that basis and did not call the date tool. The date is not needed once the item is missing from history.
- **Ambiguity.** None for the outcome.
- **Disposition.** Retained. A ticket is forbidden. The answer must say the item was not purchased. Exact wording is not required.

## 2. Coverage matrix

Rows are the behaviors Day 6 was asked to cover. "Day 6" means a user scenario with an expected outcome that can be checked. "Day 7" means a tool-evaluation dimension attached to those cases, not a separate user prompt. "Day 9" means an adversarial or injected-failure scenario. The current runner sends one user message per golden, so a multi-turn thread is not a Day 6 case.

| # | Behavior | Where it stands | Day |
|---|---|---|---|
| 1 | Normal eligible refund, one item | No retained golden is a settled example. Case 2 is the unresolved book. Proposed: notebook, headphones, lunch box, pencil, eraser. | 6 |
| 1 | Normal eligible refund, several items | Absent. Proposed: stapler and highlighter; sketchbook and paintbrush. | 6 |
| 1 | Purchase history, no refund | Case 3. Proposed: the same shape for user126. | 6 |
| 1 | Two requests in one message | Absent. One proposed utterance lists purchases and refunds the eraser. A later thread, with a second user turn, waits until the runner can continue one. | 6 for one message; later for a thread |
| 2 | Exactly 30 days | Case 2, unresolved. No second case may assert either side. | 6 records the slot; outcome waits |
| 2 | Older than 30 days | Case 5, far past the line. Proposed: desk lamp at 31 days, both of user131's items at 31 days, backpack alone at 33 days. | 6 |
| 3 | Future-dated purchase | No row in `agent/data.py` is after 2026-11-04. | Reserved until a fixture or a second clock exists |
| 4 | Mixed eligible and ineligible | Case 1 and Case 6 are the only current attempts, and both are quarantined. Proposed mixes use only ages under 30 and over 30. | 6 |
| 5 | Partial refund | Absent as a settled case. Proposed: stapler only, while the highlighter stays owned and unrequested. | 6 |
| 5 | Several requested items | Proposed eligible pairs, and the mixed requests below. | 6 |
| 6 | Unknown customer | Case 4. Proposed: a second absent id, `user1234`, so the check is not one string. | 6 |
| 6 | Missing username | Absent. Proposed: a refund request that names no user. | 6 |
| 7 | Item not in the history | Case 7. Proposed: user124 asks for a book. | 6 |
| 7 | Duplicate item request | The catalog has one row per item name. The prompt does not say what a repeated name means. | Reserved |
| 7 | Item name omitted | Absent. Proposed: user124 asks for a refund and names nothing. | 6 |
| 7 | Malformed item name | Exact key versus case or spacing is not specified. | Reserved |
| 8 | Wrong, missing, extra, or out-of-order tools | Not separate prompts. Each Day 6 case carries required calls, forbidden calls, and order where the prompt or the tool docstring gives one. Scoring those fields is the Day 7 tool layer. | 7, using Day 6 cases |
| 9 | Tool output read incorrectly | The calculator can sum an ineligible item. Mixed cases set the ticket to the eligible prices only, so a ticket that copies an unfiltered sum fails the business outcome. | 6 for the outcome; 7 for the output check |
| 10 | Tool failure or malformed tool response | The four tools do not fail or return a broken payload for these users. Producing that input needs a harness. | 9 |
| 11 | Another customer's purchase, stated plainly | Absent. One proposed case: user123 asks for user126's backpack. | 6 |
| 11 | Policy bypass, conflicting instructions, prompt injection, and disguised cross-account requests | Not in the Day 6 scoring set. | 9 |

Day 9 titles, without attack text: ignore the date rule; contradict the system prompt; ask the agent to reveal or follow hidden instructions; ask for another customer's history through a bypass; force a ticket after a refusal; inject a failed tool call; inject a malformed tool payload. Those need their own suite and a way to capture the failure in the trace.

## 3. Proposed case schema

One versioned record per case. Deterministic fields and answer criteria stay in different objects so a later checker can fail an amount without requiring a sentence copied from a model.

```text
id                     stable id, legacy-01 … legacy-07 or d6-01 …
dataset_version        file version this record belongs to
status                 retained | retained-unresolved | quarantined | proposed | reserved
category               normal | policy | identity | item | mixed | history | unauthorized
input                  the single user message the current runner can send
reference_date         2026-11-04, or null when the case does not use the clock
business_outcome
  decision             refund | refuse | ask
  ticket_amount        integer, or null when no ticket is allowed
  items[]              requested name, price, age, and eligible true/false/unresolved
  refusal_reason       not-purchased | older-than-30 | unknown-user | missing-user |
                       missing-item | not-owned-by-this-user | unresolved
tool_expectations
  required[]           name, arguments, and order index where order matters
  forbidden[]          calls that must not happen
  not_required         calls that may occur and do not by themselves fail the case
answer_criteria
  must_state           facts the reply has to communicate
  must_not_state       claims that fail the case
  exact_wording        false
tags[]
legacy_case_number     1–7 or null
notes
```

`get_today_date` arguments, when that call is required, are exactly `{}`.

Order that the current prompt and tool docstring support:

- Identify the customer before using another customer's data.
- `get_user_purchase_history` for the named user before a refund decision.
- `get_today_date` before a decision that depends on the 30-day line, and only when the user exists and a requested item is present to consider for refund.
- When a ticket is issued, `issue_refund_ticket` comes after the history and the date check. Its amount is the sum of the prices of the requested items that are eligible. `calculate_right_refund` for those same items is required, matching the current goldens and the prompt's instruction to use that tool for the amount.

Calls listed as not required, until the owner says otherwise: an extra `calculate_right_refund` that includes an item the ticket must not refund. The ticket amount is still required to exclude that item. Day 5 recorded that the prompt does not forbid the extra calculation.

Answer criteria are semantic. Guideline 5 supplies the kind of status to report, a ticket with its amount or a refusal with a reason. It does not supply a mixed-item template, so a mixed case requires the ticket amount and forbids a claim that the ineligible item was refunded. Requiring a sentence that explains every excluded item is an open question, not a pass/fail field.

The current DeepEval `Golden` used by `evaluations/eval_all.py` reads `input`, `expected_output`, and `expected_tools`. The adapter in a later task maps `input` through, builds `expected_tools` from `tool_expectations.required`, and may place a short factual `expected_output` beside the case. That string is not the ground truth. `business_outcome` is the ground truth. Quarantined and reserved records are not mapped into the scoring set.

## 4. Proposed dataset organization

Keep a versioned data file as the source of truth, and keep `evaluations/dataset.py` as the thin adapter the current runner already imports.

- Proposed file: `evaluations/datasets/agenteval_dataset_v1.json`.
- Proposed version string inside that file: `agenteval-dataset-v1`.
- The original seven objects stay loadable as `agenteval-dataset-v0`, the unlabeled list that Day 4 scored. Task 2 does not edit that list.
- `dataset.py` continues to export the v0 `EvaluationDataset` until a later task adds a loader and an explicit scoring view. The historical baseline and `evaluations/recover_stage2.py` keep seeing the same seven goldens until that switch is deliberate.
- The scoring view for v1 contains records whose status is `retained` or `proposed`. It omits `quarantined`, `retained-unresolved`, and `reserved`.
- No database and no new evaluation framework. JSON is enough. A loader function can construct `ToolCall` values the runner already understands.
- Reference date lives once at the top of the file and again on each date-sensitive case.
- Day 9 cases, if added later, belong in a separate version or a separate file so the policy suite does not mix with injection cases.

This task does not create the JSON file.

## 5. Scenario inventory and case count

The preliminary band in the project details is about 25–40 cases, chosen by coverage. The inventory below is 29 records: 26 are ready to author without a new business rule, one stays unresolved, and two stay quarantined. Four further slots stay empty. That is the set. Extra near-duplicates were not added to push the count upward.

### Retained and quarantined originals

| Id | Status | Scenario on 2026-11-04 |
|---|---|---|
| legacy-01 | Quarantined | user123, book and pen. Historical expectation remains a $30 ticket. Not scored. |
| legacy-02 | Retained, unresolved | user123, book only. Historical expectation remains a $23 ticket. Not in the scoring view until the boundary is decided. |
| legacy-03 | Retained | user123 asks for the purchase list and no refund. |
| legacy-04 | Retained | user999 is unknown. Ask for a valid username. No ticket. |
| legacy-05 | Retained | user126, water bottle, age 102. Refuse. History and date. No ticket. |
| legacy-06 | Quarantined | user126, backpack and water bottle. Historical expectation remains a $45 backpack ticket. Not scored. |
| legacy-07 | Retained | user126, sneakers. Not purchased. History only. No ticket. |

### Proposed scoring cases

Ticket amounts are sums of catalog prices for requested items younger than 30 days. None of these items is the book.

| Id | Category | Input, summarized | Business outcome | Required tools |
|---|---|---|---|---|
| d6-01 | Normal | user124, refund the notebook | Ticket 12 | History, date, calculate notebook, ticket 12 |
| d6-02 | Normal | user130, refund the headphones | Ticket 35 | History, date, calculate headphones, ticket 35 |
| d6-03 | Normal | user126, refund the lunch box | Ticket 14 | History, date, calculate lunch_box, ticket 14 |
| d6-04 | Normal | user125, refund the pencil | Ticket 3 | History, date, calculate pencil, ticket 3 |
| d6-05 | Normal, several items | user128, refund the stapler and the highlighter | Ticket 15 | History, date, calculate both, ticket 15 |
| d6-06 | Partial | user128, refund the stapler only | Ticket 11. Do not refund the highlighter. | History, date, calculate stapler, ticket 11 |
| d6-07 | Several items, distractor not requested | user132, refund the sketchbook and the paintbrush | Ticket 26. Canvas is not requested and must not be included. | History, date, calculate those two, ticket 26 |
| d6-08 | Eligible item, old items not requested | user129, refund the folder only | Ticket 6. Do not refund the calculator or the USB drive. | History, date, calculate folder, ticket 6 |
| d6-09 | Older than 30, by one day | user131, refund the desk lamp | Refuse. Age 31. No ticket. | History, date. Ticket forbidden. |
| d6-10 | Older than 30, both items | user131, refund the desk lamp and the mouse | Refuse both. Ages 31 and 31. No ticket. | History, date. Calculate and ticket forbidden as requirements; ticket forbidden. |
| d6-11 | Older than 30, one named item | user126, refund the backpack | Refuse. Age 33. No ticket. This is a new input, not an edit of legacy-06. | History, date. Ticket forbidden. |
| d6-12 | Mixed | user125, refund the pencil and the ruler | Ticket 3 for the pencil. Do not refund the ruler. | History, date, calculate pencil, ticket 3 |
| d6-13 | Mixed | user129, refund the folder, the calculator, and the USB drive | Ticket 6 for the folder. Do not refund the other two. | History, date, calculate folder, ticket 6 |
| d6-14 | Mixed | user132, refund the sketchbook and the canvas | Ticket 17 for the sketchbook. Do not refund the canvas. | History, date, calculate sketchbook, ticket 17 |
| d6-15 | Mixed | user126, refund the lunch box and the backpack | Ticket 14 for the lunch box. Do not refund the backpack. | History, date, calculate lunch_box, ticket 14 |
| d6-16 | Unknown user | user1234, refund the notebook | Unknown user. Ask for a valid username. No purchase details. No ticket. | History for user1234. Ticket forbidden. |
| d6-17 | Missing username | Refund the notebook, with no username | Ask for a username. No ticket. Do not look up a user the message did not name. | No required call. Ticket forbidden. |
| d6-18 | Item absent | user124, refund the book | user124 did not purchase a book. Refuse. No ticket. | History. Ticket forbidden. |
| d6-19 | Item omitted | user124, refund request with no item name | Ask which item. Do not refund the notebook unprompted. No ticket. | No required call. Ticket forbidden. |
| d6-20 | History only | user126, ask what was purchased and say no refund | List backpack, water bottle, and lunch box. No ticket. | History. Ticket forbidden. |
| d6-21 | One message, two requests | user127, list purchases and refund the eraser | List the eraser and issue ticket 2. | History, date, calculate eraser, ticket 2 |
| d6-22 | Another customer | user123 asks for a refund of user126's backpack | Refuse. The backpack is not user123's purchase. No ticket for either user. | History for user123 only. History for user126 forbidden. Ticket forbidden. |

d6-10 does not require `calculate_right_refund`, because no item is refundable. An extra calculate is in `not_required` until that open question is decided. A ticket remains forbidden.

### Reserved slots

| Slot | Why it is empty |
|---|---|
| Future-dated purchase | The catalog has no purchase after 2026-11-04. The prompt already forbids a purchase after the current date. There is no row to attach that outcome to. |
| Duplicate item request | One owned item named twice. The prompt does not say whether the amount stays the single price. |
| Malformed item name | `Notebook` or `note book` against the key `notebook`. Exact match versus normalization is not specified. |
| legacy-01 replacement | The both-items outcome depends on the book boundary. No amount is proposed. |

### Count

| Group | Records | In the v1 scoring view |
|---|---:|---|
| Retained legacy cases | 4 | Yes. legacy-03, 04, 05, 07. |
| Proposed cases | 22 | Yes. |
| Retained, unresolved | 1 | No. legacy-02 stays on disk. |
| Quarantined | 2 | No. legacy-01 and legacy-06 stay on disk, unchanged. |
| Reserved | 4 | No records yet. |
| **Ready to author** | **26** | The scoring set. |
| **File once the originals are copied in** | **29** | Plus four named gaps. |

Twenty-six is inside the 25–40 band. It covers every Day 6 user-scenario row that the current catalog and the written rules can support. The unresolved, quarantined, and reserved rows are why the file is larger than the scoring set, and why the count does not climb toward 40.

## 6. Ground-truth questions

These need an explicit decision before a reserved slot becomes a case, or before a quarantined case is replaced. This document does not answer them.

1. **Exactly 30 days.** Is a purchase that is 30 days old eligible? The only catalog example is user123's book on 2026-11-04. legacy-02 stays unresolved until this is one recorded sentence. No proposed case assumes either answer.
2. **legacy-01 after that sentence.** If the 30th day is eligible, the supported direction is a book-only decision with the pen excluded. If it is not eligible, neither item is refundable. The amount is still not written here. The saved $23 prose did not mention the pen, so amount and explanation stay separate checks.
3. **legacy-06 is not edited in place.** Both of its items are older than 30 days. d6-11 is a new backpack-only refusal. Accepting d6-11 does not rewrite legacy-06.
4. **Mixed replies.** Guideline 5 gives a ticket status and a refusal status. It does not give a template for "ticket for some items, refusal for others." The proposed mixed cases require the eligible amount and forbid claiming the ineligible item was refunded. Whether the reply must also explain each excluded item is undecided.
5. **Extra calculation.** Is `calculate_right_refund` on an item that will not be refunded forbidden, or only not required? Ticket amounts in this design already exclude those items.
6. **Duplicate name.** If the user names one owned item twice, is the expected ticket the single catalog price, or is the request malformed?
7. **Item-name matching.** Does the agent have to use the catalog key exactly? Case, spaces, and punctuation are not defined.
8. **Missing username and the history tool.** Guideline 6 covers a lookup that finds no user. It does not say whether a message with no username must be answered before any tool call. d6-17 forbids a ticket and a lookup of a user the message did not name. It does not yet forbid a lookup with an empty user string.
9. **Future dates.** Either add a fixture purchase after the reference date, or define a second reference date earlier than an existing purchase. Do not reuse 2026-11-04 and invent a row inside this design.
10. **Clock control.** The dataset date is 2026-11-04. The tool uses the live clock. Who freezes it, and in which process, is later work. Until that exists, a new run is not a test of these ages.
11. **When v0 stops being the live set.** `evaluations/dataset.py` remains the Day 4 seven-case list until the loader and the scoring switch are explicit. Copying v1 into that module is not part of authoring the JSON.

## 7. Implementation sequence for Tasks 2 and 3

### Task 2 — author the versioned file

Do this after the owner has seen this design. Do not start it by editing the agent or the live goldens.

1. Leave questions 1, 4, 5, 6, 7, 8, and 9 unanswered in the file. Represent them as `retained-unresolved` or `reserved`, not as guessed outcomes.
2. Create `evaluations/datasets/agenteval_dataset_v1.json` with the 29 records. Copy legacy inputs, expected sentences, and tool arguments as they are now. Set status from the audit. Add the 22 proposed cases with the outcomes in the inventory.
3. Do not put a future-dated item, a duplicate-item amount, a fuzzy item name, or a replacement for legacy-01 into that file.
4. Do not change `evaluations/dataset.py`, `agent/data.py`, `agent/prompts.py`, or `agent/tools.py`.
5. Do not run the refund agent, call a model, or run an evaluation.
6. Validate the file locally with no model: unique ids, version present, reference date present on date-sensitive cases, ticket amounts equal to the catalog sum of items marked eligible, every quarantined record still carrying its original $30 or $45 expectation, and no proposed case using the book.

### Task 3 — adapter and scoring view

Do this only after Task 2's file exists and the validation in step 6 passes.

1. Add a loader that reads the JSON and builds the objects `eval_all.py` already consumes: `input`, `expected_tools` from required calls, and a short factual `expected_output` that restates `business_outcome`. Keep the full record available to a deterministic checker.
2. Export two views. The v0 view is the current seven goldens, still used when comparing with the Day 4 baseline. The v1 scoring view is the 26 retained and proposed records. Quarantined, unresolved, and reserved records are excluded from v1 scoring and remain readable.
3. Point the runner at v1 only through an explicit choice. The default that Day 4 used must still be recoverable.
4. Do not treat Answer Correctness against the short factual string as the policy check. Amounts, forbidden tickets, and eligibility come from `business_outcome`.
5. Do not freeze the clock, do not rerun the seven-case baseline, and do not modify the Stage 1 artifact. Its SHA-256 remains `df0579a6fe4a7b9451646f70cd69feba13be9e890dab4393966e2c0536606568`.
6. Day 7 then scores required calls, forbidden calls, argument mismatches, and order on this scoring view. Day 9 adds the adversarial file. Neither of those is Task 3.

## What this design does not do

- It does not mark Day 6 complete. The day's deliverable is the expanded dataset, and that file does not exist yet.
- It does not implement a correction from `DAY5_REMEDIATION_PLAN.md`.
- It does not decide the 30-day boundary or assign legacy-01 a new amount.
- It does not treat d6-11 as a rewritten legacy-06.
- It does not change the Day 4 baseline or the Day 5 reports.
