# AgentEval — Project Progress

Tracking log for AgentEval. The scope, roadmap, and acceptance criteria come from `AGENTEVALS_PROJECT_DETAILS.md`. Days 1 through 8 record work the owner inspected. Day 9 records offline adversarial and failure tests that were implemented and run in this checkout. The owner approved those tasks. Live Day 9 scenarios were not run and have not been independently inspected. Day 10 records the JSON run store and its integration into the existing runner. No live evaluation was run for Day 10. Day 15 records the inspected Full run `199f97a6-18d5-4bfe-8c1e-79c28e23362a`. The 15-day plan is closed.

**Status labels**

- `Completed` — the day's assigned work is done.
- `Not started` — no work has begun.
- `Existing` — present in the repository and identified by inspection.
- `Planned` — named in the project details. Not implemented.
- `Recorded baseline` — a previously saved result. Not re-run for this log.
- `Open` — identified, and not yet fixed or independently verified.

---

## 1. Project Goal and Overview

**Project name:** AgentEval

**Category:** AI engineering, agent evaluation, and reliability engineering.

**Purpose:** Turn the existing educational refund-agent evaluation project into a reproducible, inspectable, and extensible platform. The platform evaluates agent behavior, tool use, execution traces, reliability, and regressions.

**Core problem:** Showing that an agent can answer and call tools does not show that it is reliable. An agent can pick the wrong tool, pass bad arguments, skip validation, violate a business rule, return a convincing wrong answer, or receive a passing score from a metric that never saw the evidence it needed.

**Project identity:** AgentEval is an evaluation and reliability platform for AI agents. It combines deterministic tool validation, LLM-based evaluation, execution-trace analysis, adversarial testing, and regression tracking. It is not a refund chatbot with a score attached.

**Reference agent:** The refund-support agent stays in the repository as the agent used to demonstrate the platform. The evaluation design should remain applicable to other agents later. A real payment integration is out of scope. The simulated refund system stays a controlled demonstration.

**Repository:** `https://github.com/DevSrivastava14/AgentEval.git`, branch `main`.

The authoritative write-up in this checkout is `AGENTEVALS_PROJECT_DETAILS.md`.

---

## 2. 15-Day Roadmap

`AGENTEVALS_PROJECT_DETAILS.md` described 14 development days and allowed contingency time. The finalized plan in this log is 15 days. It ends on Day 15. Days 1–11 below are the completed record and are unchanged. Days 12–15 replace the earlier unfinished Day 12–14 plan. There is no Day 16. The plan does not add a database, distributed workers, a background-job system, or an automatic resume framework.

- [x] **Day 1 — Repository Understanding and Architecture Audit** — Completed
- [x] **Day 2 — DeepEval and Metric Fundamentals** — Completed
- [x] **Day 3 — Execution Tracing and Evidence Validation** — Completed
- [x] **Day 4 — Independent Baseline Evaluation** — Completed
- [x] **Day 5 — Evaluation Validity and Failure Analysis** — Completed
- [x] **Day 6 — Dataset Expansion and Ground Truth** — Completed
- [x] **Day 7 — Deterministic Tool Evaluation** — Completed
- [x] **Day 8 — Refund Policy and Agent Reliability** — Completed
- [x] **Day 9 — Adversarial and Failure Testing** — Completed
- [x] **Day 10 — Evaluation Run Storage and History** — Completed
- [x] **Day 11 — Observatory Dashboard** — Completed
- [x] **Day 12 — Run Comparison and Regression Detection** — Completed
- [x] **Day 13 — Engineering Quality and Evaluation Profiles** — Completed
- [x] **Day 14 — Evaluation Reliability** — COMPLETE — VALIDATED — COMMITTED — PUSHED
- [x] **Day 15 — Progressive Live Evaluation, Final Validation and Closeout** — Completed

### Day 1 — Repository Understanding and Architecture Audit

- **Status:** Completed
- **Objective:** Understand the existing implementation completely.
- **Planned work:** Inspect the repository structure. Trace the agent execution flow. Understand prompts, tools, data, and response formatting. Understand the agent and evaluation model configuration. Map module relationships. Identify the agent and evaluation entry points.
- **Deliverable:** Repository architecture map and execution-flow explanation. Day 1 also completed the source investigation recorded in Section 7.

### Day 2 — DeepEval and Metric Fundamentals

- **Status:** Completed
- **Objective:** Understand how the seven metrics actually work.
- **Planned work:** Study the seven metrics. Understand their required inputs and evidence. Understand thresholds and judge reasoning. Distinguish single-turn and trace-based evaluation. Understand LLM-as-a-judge limitations.
- **Deliverable:** `DAY2_METRIC_REFERENCE.md`. It records the DeepEval class or custom implementation, constructor and threshold, required evidence, how AgentEval supplies that evidence, how the score and pass or fail are produced, whether the metric is used correctly, and the known false-pass and false-fail paths. Verified findings are separated from unresolved questions.

### Day 3 — Execution Tracing and Evidence Validation

- **Status:** Completed
- **Objective:** Understand what the evaluation system actually observes.
- **Planned work:** Inspect callback-based trace collection. Trace agent messages and tool calls. Understand how tool outputs are represented. Investigate missing plans and incomplete traces. Verify the evidence passed into every metric.
- **Deliverable:** `DAY3_TRACE_ANALYSIS.md`. It records the execution lifecycle, the span fields, the metric-to-evidence map, and the difference between a completed tool call and a valid refund. The full write-up is in Section 9.

### Day 4 — Independent Baseline Evaluation

- **Status:** Completed
- **Objective:** Establish a reliable baseline using the existing implementation.
- **Planned work:** Execute the combined evaluation runner. Inspect all seven golden cases and all seven metrics. Compare expected and actual outputs. Inspect failed cases and tool traces. Compare results with the existing recorded baseline.
- **Deliverable:** `DAY4_BASELINE_REPORT.md`. The owner ran the combined evaluation and the separate Stage 2 recovery, then inspected the results. The full tables are in Section 10.

### Day 5 — Evaluation Validity and Failure Analysis

- **Status:** Completed
- **Objective:** Determine whether the evaluator's scores are trustworthy.
- **Planned work:** Investigate suspicious perfect scores. Examine metrics that receive incomplete evidence. Review Argument Correctness and Tool Correctness. Inspect judge explanations. Identify evaluator limitations. Create controlled examples of known incorrect behavior.
- **Deliverable:** `DAY5_EVALUATION_VALIDITY_REPORT.md`, with the controlled tests, seven-case analysis, and remediation plan beside it. The owner inspected the Case 5 live verdicts. No metric or golden was changed. The write-up is in Section 11.

### Day 6 — Dataset Expansion and Ground Truth

- **Status:** Completed
- **Objective:** Build a diverse and meaningful evaluation dataset.
- **Planned work:** Review the existing goldens. Identify coverage gaps. Add normal, boundary, invalid-input, and mixed-outcome cases. Add tool-related and adversarial cases where appropriate. Define expected outputs and expected tool behavior. Make date-dependent tests reproducible.
- **Deliverable:** `evaluations/datasets/agenteval_dataset_v1.json`, with `DAY6_DATASET_DESIGN.md` and `DAY6_GROUND_TRUTH_DECISIONS.md`. The loader is `evaluations/dataset_v1.py`. The original seven goldens in `evaluations/dataset.py` remain the live Day 4 set. The write-up is in Section 12.
- **Scope note:** The file has 29 records: 26 scoring records, 2 quarantined records, and 1 unresolved record. That is inside the 25–40 coverage band. The reference date is 2026-11-04. `get_today_date()` still uses the live clock, so the dataset does not make a live agent run reproducible. Several policy questions stay unresolved.

### Day 7 — Deterministic Tool Evaluation

- **Status:** Completed
- **Objective:** Establish reliable tool-correctness checks.
- **Planned work:** Validate tool names, arguments, and execution order. Detect missing calls and unnecessary calls. Verify tool outputs and how they are used. Add controlled evaluator-mutation tests.
- **Deliverable:** `evaluations/tool_evaluation.py` and `evaluations/test_tool_evaluation.py`. The write-up is `DAY7_TOOL_EVALUATION.md` and Section 13.
- **Scope note:** Required names, exact arguments, established order, missing calls, and forbidden calls are deterministic checks. Non-failing and unlisted calls do not fail. The checker is not called from `evaluations/eval_all.py`. Dataset v1 has no tool-output ground truth, and the checker does not score refund business outcomes. Eighteen offline tests passed. The open Day 6 policy questions stay unresolved.

### Day 8 — Refund Policy and Agent Reliability

- **Status:** Completed
- **Objective:** Strengthen the reference agent's business-rule enforcement.
- **Planned work:** Review refund eligibility. Validate the user and purchase ownership. Validate purchase dates and boundaries. Validate refund amounts. Prevent invalid ticket issuance. Handle partial refunds and mixed eligibility. Add unit and integration tests.
- **Deliverable:** `agent/eligibility.py`, the revised `issue_refund_ticket`, and `customer_answer`. The closeout is Section 14.
- **Scope note:** Ages 0–30 are eligible, including exactly 30 days. The ticket tool checks ownership, eligibility, and the catalog total. Five other Day 6 policy questions stay open. Dataset v1 and the seven goldens were not changed. The fulfillment check is lexical, not a complete semantic guarantee. Sixty-nine offline tests passed. No agent evaluation or model API was run for the final verification.

### Day 9 — Adversarial and Failure Testing

- **Status:** Completed
- **Objective:** Evaluate behavior under difficult conditions.
- **Planned work:** Prompt injection and policy-bypass attempts. Conflicting instructions. Unauthorized customer requests. Missing or malformed information. Tool failures and malformed tool outputs. Recovery behavior. Confirm that failures appear in traces.
- **Deliverable:** `evaluations/adversarial_cases.py`, `evaluations/trace_evidence.py`, `evaluations/test_trace_evidence.py`, and `evaluations/test_graph_failures.py`. The closeout is Section 14.
- **Scope note:** Thirty-three scenario records are separate from dataset v1 and the seven goldens. Offline Task 1 and Task 2 tests are completed. Live prompt-injection and conflicting-instruction rows stay unrun and unscored. Five Day 6 policy questions stay open. No production agent, tool, prompt, middleware, dataset, golden, `eval_all.py`, or Day 7 checker change was made. No refund-agent run, model API, or live evaluation was run.

### Day 10 — Evaluation Run Storage and History

- **Status:** Completed
- **Objective:** Make evaluation results reproducible and inspectable.
- **Planned work:** Define an evaluation-run schema. Record model and dataset versions. Store aggregate and individual results. Preserve relevant traces. Store errors and evaluation metadata. Choose a lightweight persistence mechanism only if history needs it.
- **Deliverable:** `evaluations/run_store.py`, `evaluations/eval_persistence.py`, their offline tests, and the `eval_all.py` integration. The closeout is Section 14.
- **Scope note:** Runs are JSON files under `evaluation_runs/`, which is gitignored. The schema is `agenteval-run-v1`. There is no database. The original seven goldens, metric configuration, and dataset v1 file were not changed. No live evaluation was run. A full run that seals a case and has no stage-1 export file is not saved, because a rejected stage 1 needs the real SHA-256 of export bytes.

### Day 11 — Evaluation Dashboard

- **Status:** Completed
- **Objective:** Make results understandable through the interface.
- **Planned work:** Improve the existing interface. Add a metric overview, individual case inspection, expected versus actual behavior, trace information, and failure explanations. Keep the design focused and professional.
- **Deliverable:** AgentEval Observatory, a read-only FastAPI and React dashboard over validated `evaluation_runs/` records. The closeout is the Day 11 summary below.
- **Scope note:** Day 1 did not find a Streamlit application. The dashboard was built as a new read-only frontend and API. It does not start an evaluation, and it does not claim a finished 26-case run.

### Day 12 — Run Comparison and Regression Detection

- **Status:** Completed
- **Objective:** Compare saved evaluation runs and identify regressions.
- **Planned work:** Compare saved runs. Display metric-level improvements and regressions. Identify newly passing and newly failing cases. Inspect case-level differences. Account for differences in evaluation coverage and profiles. Keep Stage 1 and Stage 2 results separate.
- **Deliverable:** Run comparison and regression analysis in Observatory. The closeout is the Day 12 summary below.
- **Scope note:** Evaluation profiles are not implemented on Day 12. A case that one run did not include is a coverage difference, not automatically a regression. Stage 1 and Stage 2 stay in separate lists and are not averaged together. Judge scores can vary. A small score change is not automatically an improvement. Historical seven-case runs stay comparable on the cases they share.

### Day 13 — Engineering Quality and Evaluation Profiles

- **Status:** Completed for the offline profile implementation. No live evaluation was run, and no model API was called.
- **Objective:** Bring the implementation to a strong engineering standard, and add three deterministic evaluation profiles over the existing 26 scoring goldens.
- **Planned work:** Quick, Standard, and Full profiles. Tests and failure-path coverage. Configuration and error-handling review. Logging and reproducibility where they earn their cost. Dependency and setup review. A CI check only where the test workflow justifies it.
- **Deliverable:** Three named profiles over the existing scoring records. Full remains the authoritative benchmark. The closeout details are below.
- **Profiles:** Selection is deterministic and follows the approved ids. It is not random. Quick has 6 cases: `d6-01`, `d6-09`, `d6-12`, `d6-17`, `d6-20`, `d6-22`. Standard has 18 cases: `legacy-03`, `legacy-05`, `legacy-07`, `d6-01`, `d6-04`, `d6-05`, `d6-06`, `d6-09`, `d6-10`, `d6-12`, `d6-13`, `d6-16`, `d6-17`, `d6-18`, `d6-19`, `d6-20`, `d6-21`, `d6-22`. Full has all 26 scoring records in dataset-file order: `legacy-03`, `legacy-04`, `legacy-05`, `legacy-07`, then `d6-01` through `d6-22`. Quick is a subset of Standard. Standard is a subset of Full. `legacy-01`, `legacy-02`, and `legacy-06` stay out. No scoring golden is permanently removed or replaced. No new golden and no new metric are added.
- **Run record:** A profile run stores only its selected cases. It records `profile.name`, `selected_record_ids`, `expected_count`, and `completed_count`. `expected_count` equals the selected ids and the stored cases. `completed_count` counts stored cases whose status is exactly `completed`. `dataset.id`, version, reference date, and `dataset.case_count` stay `agenteval-dataset-v1`, `agenteval-dataset-v1`, `2026-11-04`, and 26. Plain `--dataset-v1` still runs the 26 scoring records and omits `profile`. `--profile full` runs those same 26 records and includes the profile object. `--profile` without `--dataset-v1` is rejected.
- **Schema constraint:** `agenteval-run-v1` still rejects unknown fields. `profile` is optional. Old records that omit it stay valid. A present profile must use the four approved keys and one of the three names, and its ids must match the canonical list and the stored cases. `dataset.case_count` for dataset v1 remains 26 even when fewer cases are stored. The run-list index fields are unchanged. This is not a new schema family and not a database.
- **Scope note:** Profiles are selection lists over the existing 26 scoring records. Quarantined and unresolved records stay out of the scoring set. Execution stays synchronous. No CI workflow was added. The repository has no project ruff, mypy, or pytest configuration. Offline tests are unittest modules.

#### Closeout

`evaluations/profiles.py` `select_profile` returns one fixed list. `evaluations/eval_all.py` builds the DeepEval iterator, the agent loop, `plan_cases`, and the stage-1 association from that same list. `evaluations/eval_persistence.py` `EvaluationRun.finish` writes the dataset plan count and adds `profile` only when a profile name was set. `evaluations/run_store.py` `validate_run` accepts the optional object. `backend/app/schemas/runs.py` `RunRecord` returns it on detail and omits it when the stored record has no profile key. `RunSummary` is unchanged.

These offline commands passed. They do not prove live agent behavior.

- `.\.venv\Scripts\python.exe evaluations\test_profiles.py` — 12 passed
- `.\.venv\Scripts\python.exe evaluations\test_eval_persistence.py` — 20 passed
- `.\.venv\Scripts\python.exe evaluations\test_run_store.py` — 14 passed, including token-count normalization
- `.\.venv\Scripts\python.exe evaluations\test_dataset_v1.py` — 11 passed
- `.\.venv\Scripts\python.exe evaluations\test_dataset_v1_runner.py` — 12 passed
- `.\.venv\Scripts\python.exe evaluations\test_nvidia_rate_limit.py` — 12 passed
- `.\.venv\Scripts\python.exe evaluations\test_trace_evidence.py` — 16 passed
- `.\.venv\Scripts\python.exe evaluations\test_graph_failures.py` — 6 passed
- `.\.venv\Scripts\python.exe evaluations\test_tool_evaluation.py` — 18 passed
- `.\.venv\Scripts\python.exe agent\test_clock.py` — 4 passed
- `.\.venv\Scripts\python.exe agent\test_eligibility.py` — 9 passed
- `.\.venv\Scripts\python.exe agent\test_ticket.py` — 15 passed
- `.\.venv\Scripts\python.exe agent\test_ticket_outcome.py` — 17 passed
- `.\.venv\Scripts\python.exe backend\tests\test_api.py` — 12 passed
- `.\.venv\Scripts\python.exe backend\tests\test_dashboard_contract.py` — 1 passed
- `.\.venv\Scripts\python.exe backend\tests\test_dashboard_scenarios.py` — 1 passed
- `npm test` in `frontend/` — 54 passed, 0 failed
- `npm run lint` in `frontend/` — oxlint passed with no findings
- `npm run build` in `frontend/` — Vite production build passed

The profile tests cover exact ids, order, both subset relationships, an unknown profile, a profile without `--dataset-v1`, an unchanged dataset after selection, Quick, Standard, and Full persistence, a plain 26-case record with no profile key, an original-seven record with no profile key, a first-case Quick agent failure with `expected_count` 6 and `completed_count` 0, and rejection of stored case ids that do not match the profile. The API test checks detail JSON against the stored Quick run and checks that the list summary has no profile field. The frontend comparison test treats a dataset v1 case missing from the shorter run as a coverage difference, and it does not count that case as newly failing.

No live evaluation or model API call was made. The production store was not given a profile run.

Remaining limitations: Observatory screens do not display the profile name. The history register still shows `dataset.case_count` 26, so a finished Quick run reads as 6 sealed cases out of 26. Comparison still does not treat temperature, the judge token limit, timeout, retries, the answer formatter, rubric parameters, per-metric `evaluation_model`, `agent_clock_date`, `runner.entrypoint`, or timing as partial-comparability fields. Passing these offline suites does not prove that a live Quick, Standard, or Full run will finish.

### Day 14 — Evaluation Reliability

- **Status:** COMPLETE — VALIDATED — COMMITTED — PUSHED. Commit `9aa08374f60c19462a8df7f04ca062db964df5f5`. Local `main` and `origin/main` are the same commit, and the working tree was clean after the push.
- **Objective:** Make the live evaluation pipeline tolerate the NVIDIA rate limit and keep completed results when a later metric or stage fails.
- **Planned work:** Respect the configured NVIDIA limit of 40 requests per minute. Handle HTTP 429. Honor `Retry-After` when the response supplies it. Use bounded retries and backoff. Stop when the bound is exhausted and store an explicit evaluation error. Do not invent a score and do not silently skip the metric. Preserve results that already succeeded if a later stage or metric fails. Keep incomplete runs distinct from completed runs. Keep Stage 1 and Stage 2 execution states explicit so Observatory can tell completed, partially completed, failed, and interrupted runs apart.
- **Deliverable:** The existing process-wide NVIDIA limiter and the installed OpenAI SDK retry, plus failure-safe persistence on the existing JSON run store. No second retry implementation was added.
- **Side effects:** Evaluator retries must not run the agent again. In particular, a retry of a judge request must not call `issue_refund_ticket` a second time. Agent execution and evaluator retry stay separate responsibilities.
- **Scope note:** Execution stays synchronous. This day does not add Redis, PostgreSQL, another database, distributed workers, a background-job system, or an automatic resume framework. The original final-evaluation and demonstration work moves to Day 15. It is not dropped. Dataset records and profile definitions were not changed. No new evaluation run record was created.

#### Closeout

**Git status.** COMPLETE — VALIDATED — COMMITTED — PUSHED. Commit `9aa08374f60c19462a8df7f04ca062db964df5f5`, message `feat(agenteval): complete day 14 reliability engineering`. Eleven files were committed. Local `main` and `origin/main` are synchronized. The working tree was clean after the push. The parent commit is `3512e88`.

**Task 1 — NVIDIA rate-limit inspection.** The process-wide limiter is shared by the synchronous and asynchronous clients. The pacing target remains 30 requests per minute, with a two-second completion-to-next-start interval. `max_retries=3` is one initial request plus up to three retries. The installed OpenAI SDK already reads `Retry-After` and `retry-after-ms`. The reliability gap was persistence: an exhausted judge request could discard work that had already succeeded. No second `Retry-After` wait was added, and the limiter and `max_retries` were left unchanged.

**Task 2 — Failure-safe evaluation persistence.** A Stage 1 iterator failure after one or more sealed cases saves a partial run. Sealed answers and tool evidence stay. The failure phase is judge for a trace-metric failure, and a missing export is `iterator_failed` with a null hash. Bytes that exist keep their real SHA-256 and are not attached as scores. If nothing is sealed, the exception is raised and the run is not saved. Stage 2 wraps each metric and copies a verdict when `measure()` returns. A later failure keeps the earlier verdicts and stores the failed metric with an explicit error, a null score, and a null success value. The unfinished run stays partial. `evaluations/observed_metric.py` delegates reads and writes to the inner metric so DeepEval sees the real threshold, name, score, and success. The wrapper was checked through DeepEval's synchronous `execute_test_cases` path with fake metrics and no provider call. `system_one` can score a batch without calling `measure()`, so a failure inside that batch has no per-case snapshot. The supported default path remains synchronous `llm` mode.

**Task 3 — NVIDIA retry-header and HTTP-status tests.** Offline mocked-transport tests cover numeric `Retry-After`, `retry-after-ms`, an HTTP-date `Retry-After`, a missing header, an invalid header, zero and negative delays, and a delay above 120 seconds. Usable headers set the SDK delay. Missing, invalid, zero, and negative headers use exponential backoff. A delay above 120 seconds is not retried. Statuses 408, 409, 429, and 500 are retried. Statuses 400 and 401 are not. Four 429 responses exhaust the bound: one initial request plus three retries. Every retry enters the existing limiter. The SDK wait is recorded separately from the two-second limiter interval and is not added again by the limiter. The synchronous and asynchronous clients share one limiter. SDK sleeps in these tests do not advance the limiter clock, so the two waits stay separately observable.

**Validation.** These offline commands passed. They do not prove live agent behavior, and they did not call a model API. No Quick, Standard, or Full evaluation was started.

- `.\.venv\Scripts\python.exe evaluations\test_nvidia_rate_limit.py` — 23 passed
- `.\.venv\Scripts\python.exe evaluations\test_observed_metric.py` — 4 passed
- `.\.venv\Scripts\python.exe evaluations\test_eval_persistence.py` — 26 passed
- `.\.venv\Scripts\python.exe evaluations\test_run_store.py` — 14 passed
- `.\.venv\Scripts\python.exe evaluations\test_dataset_v1_runner.py` — 12 passed
- `.\.venv\Scripts\python.exe evaluations\test_dataset_v1.py` — 11 passed
- `.\.venv\Scripts\python.exe evaluations\test_profiles.py` — 12 passed

Total: 102 passed, 0 failures.

**Files.** Modified: `evaluations/eval_all.py`, `evaluations/eval_persistence.py`, `evaluations/model.py`, `evaluations/run_store.py`, `evaluations/test_eval_persistence.py`, and `evaluations/test_dataset_v1.py`. New: `evaluations/nvidia_rate_limit.py`, `evaluations/observed_metric.py`, `evaluations/test_nvidia_rate_limit.py`, and `evaluations/test_observed_metric.py`. `test_dataset_v1.py` only changes the rolling-export check. It does not change dataset records. Profile definitions are unchanged.

**Remaining limitations.** `system_one` batch scoring does not call `measure()`, so incremental snapshot recovery is not guaranteed if that batch fails. Connection and timeout retries, a literal `inf` retry header, and the numeric-overflow refusal sentinel are not covered by the mocked HTTP tests. Offline tests do not prove a live NVIDIA or agent run. There is no automatic resume.

### Day 15 — Progressive Live Evaluation, Final Validation and Closeout

- **Status:** Completed. The 15-day plan is closed. The closing artifact is Full run `199f97a6-18d5-4bfe-8c1e-79c28e23362a`.
- **Objective:** Validate the platform by running Quick, then Standard, then Full, and close the project from the completed full run.
- **Planned work:** Three live phases, in order, then inspection, documentation, a demonstration, and the final engineering review. Observatory loads the actual full run.
- **Phase 1 — Quick:** Run the selected 5–7 cases from the 26 scoring goldens. Evaluate all seven metrics. Check case results, traces, metric states, and the saved run. Confirm the infrastructure finishes. Investigate and fix infrastructure errors before leaving this phase.
- **Phase 2 — Standard:** Start only after Quick has completed successfully. Run the 15–20 case Standard set, including every Quick case. Evaluate all seven metrics. Check rate-limit handling, result consistency, trace integrity, and persistence. Investigate and fix infrastructure errors before leaving this phase.
- **Phase 3 — Full:** Start only after Standard has completed successfully. Run all 26 scoring goldens. Evaluate all seven metrics. Check case outcomes, traces, metric states, and the saved run. The full benchmark is complete only when those cases and the applicable metrics have finished without an unresolved infrastructure error. Load that saved run into Observatory.
- **Infrastructure and quality:** Infrastructure success means the selected cases and applicable metrics finished without infrastructure errors. Evaluation quality is the agent's scores and case outcomes. A low score, a failed case, or a legitimate business-rule rejection is not an infrastructure failure. Expectations are not changed to raise scores. A successful Quick or Standard run does not imply that Full will succeed. Each phase is validated on its own.
- **Stop rule:** An infrastructure error stops the next phase. Investigate it, fix it, and rerun the affected phase. An incomplete run is not marked successful. The full benchmark is not described as passed unless all 26 scoring cases and the applicable metrics have completed successfully.
- **Closeout:** Inspect the completed full run. Verify all seven metrics and their per-case states. Inspect important failures and unexpected outcomes. Verify reproducibility and regression tests. Finish architecture, methodology, limitations, and setup documentation. Prepare a demonstration of Observatory. Complete the final engineering review.
- **Scope note:** No golden is added beyond the existing 26 scoring records. No new metric is added. The plan ends on this day.

#### Closeout

**Pre-Full audit.** A read-only preflight of the current implementation returned READY FOR FULL. No source change was required before the run. Full selects exactly the 26 scoring goldens. The runner makes one `evaluate()` call and judges seven metrics on each case. A structured-output failure is stored as a metric error with a null score and unsuccessful status. That error does not stop later metrics or later cases. A timeout or an unrelated exception still aborts the judge and leaves a partial run. The NVIDIA limiter remains 30 requests per minute. Prompts, dataset records, thresholds, models, retry limits, and timeout budgets were not changed for the audit or for the run.

**Full evaluation.** Run `199f97a6-18d5-4bfe-8c1e-79c28e23362a`, saved at `evaluation_runs/199f97a6-18d5-4bfe-8c1e-79c28e23362a.json`. Profile Full. 26 cases, 7 metrics per case, 182 Stage 2 verdicts. Stage 1 is attached: 26/26 traces and 104 Stage 1 verdicts. The four shared trace metrics match Stage 2 exactly, including the error copies. DeepEval reported 9769.77 seconds. The saved full-run duration is 10540.532277 seconds, which includes 769.629134 seconds of agent execution. The saved judge timer is 9770.896741 seconds. Status is `completed` and `failure` is null.

**Metric results.** Means use numeric scores only. A null-score error is excluded from the mean. It is not a zero, and it is not a pass. The stored `fails` count includes those unsuccessful errors. The scored-failure column below does not.

| Metric | Mean | Passed | Scored failures | Errors |
|---|---:|---:|---:|---:|
| Task Completion | 0.952000 | 24 | 1 | 1 |
| Step Efficiency | 0.770000 | 15 | 10 | 1 |
| Plan Quality | 0.437500 | 3 | 21 | 2 |
| Plan Adherence | 0.552083 | 10 | 14 | 2 |
| Argument Correctness | 0.663462 | 7 | 19 | 0 |
| Tool Correctness | 0.900641 | 24 | 2 | 0 |
| Answer Correctness | 0.869231 | 22 | 4 | 0 |

**Six judge errors.** Each response was empty after two attempts. Each saved verdict has a null score and unsuccessful status. Where the metric is one of the four trace metrics, the same error is copied into Stage 1.

- `legacy-05`: Plan Quality — `AgentPlan` empty response after two attempts.
- `legacy-05`: Plan Adherence — `AgentPlan` empty response after two attempts.
- `d6-07`: Step Efficiency — `Task` empty response after two attempts.
- `d6-07`: Plan Quality — `Task` empty response after two attempts.
- `d6-07`: Plan Adherence — `Task` empty response after two attempts.
- `d6-12`: Task Completion — `TaskAndOutcome` empty response after two attempts.

**Case-level result.** DeepEval's case pass rate is 1/26 (3.85%). `legacy-03` passed all seven metrics. The other 25 cases failed the case-level AND. Twenty-two of those cases have numeric failures only. `legacy-05`, `d6-07`, and `d6-12` each have both an explicit metric error and at least one numeric failure. No case failed only because of a judge error. The 3.85% rate is an evaluation outcome. It is not evidence that the run failed to execute.

**Interpretation.** The higher means are Task Completion (0.952000), Tool Correctness (0.900641), and Answer Correctness (0.869231). Step Efficiency (0.770000) and Argument Correctness (0.663462) are the middle of the seven. Plan Quality (0.437500) and Plan Adherence (0.552083) are the lowest. `tool_alignment` is `differ` on 18 cases because the saved tool-span order is the reverse of the evidence order. The tool-name sets match, and no tool is missing. The six empty Nemotron responses stay recorded as evaluation errors. Thresholds and dataset records were not adjusted to raise scores. The completed audit does not require another Full run.

**Project close.** The 15-day implementation and validation plan is complete. AgentEval, as implemented in this repository, evaluates the refund-support agent with seven DeepEval metrics, dataset v1 profiles (Quick, Standard, and Full), a synchronous runner, a 30-request-per-minute NVIDIA limiter, bounded schema-response handling, JSON run storage, and the Observatory dashboard for inspection, comparison, and regression. It does not add a database, distributed workers, a background-job system, or automatic resume. This closeout does not claim production readiness, a scalability limit, or a performance guarantee.

### Out of scope for Days 12–15

Redis, PostgreSQL, and any other database. Distributed workers. A background-job system. An automatic resume or recovery framework. Goldens beyond the existing 26 scoring records. New evaluation metrics. An architecture rewrite that the profile record or the rate-limit retry does not require. A Day 16.

---

## 3. Technology Stack

Existing working components stay unless there is a clear engineering reason to change them. `Existing` means the code or dependency is in the repo. `Planned` means the details file names it and Day 1 did not find it implemented.

| Area | Technology | State |
|---|---|---|
| Language | Python 3.13 (`.python-version`; `pyproject.toml` requires `>=3.13`) | Existing |
| Agent framework | LangChain 1.4.7 and LangGraph 1.2.17, through `create_agent` | Existing |
| Agent model | Groq `openai/gpt-oss-120b` in `agent/models.py` | Existing configuration. Not called on Days 1–3. The agent was not executed on Day 3. |
| Evaluation framework | DeepEval 4.3.1 | Existing. Days 2 and 3 read the installed source. |
| Evaluation model | NVIDIA `nvidia/nemotron-3-ultra-550b-a55b` in `evaluations/model.py` | Existing configuration. Not called on Days 1–3. |
| Trace collection | DeepEval `CallbackHandler` on LangChain invokes | Existing implementation. Day 3 inspected it. Validity is still open. |
| Backend | Current Python modules under `agent/` and `evaluations/` | Existing, and still under review |
| Frontend | Streamlit, if an interface is present and suitable | Planned. Day 1 found no Streamlit app. |
| Testing | pytest | Planned for project tests. No project test suite is present. DeepEval's own dependencies include pytest. |
| Environment | Python virtual environment (`.venv` is present) | Existing |
| Version control | Git, with `origin` at `https://github.com/DevSrivastava14/AgentEval.git` | Existing. Day 1 did not commit or push. |
| CI | GitHub Actions, only if the final test workflow justifies it | Planned. No workflow is in the tree. |

`langchain-nvidia-ai-endpoints` is declared and locked. The evaluator does not import it. It calls NVIDIA through the OpenAI-compatible client in `evaluations/model.py`.

`requirements.txt` and `pyproject.toml` / `uv.lock` are not the same dependency set. That difference is an open issue, not a resolved pin.

### Explicitly out of scope

Kubernetes, microservices, Kafka, Redis, distributed evaluation clusters, vector databases, RAG pipelines, multi-agent orchestration, model training or fine-tuning, unnecessary enterprise authentication, real payment processing, an unnecessary frontend rewrite, and extra metrics added only to raise the metric count.

---

## 4. Existing Architecture and Starting Baseline

Day 1 inspected this foundation. It was not changed, and the suite was not executed.

### Reference agent

- LangChain `create_agent` compiles a LangGraph graph with a model node and a tools node.
- `InMemorySaver` checkpoints a thread in `agent/agent.py`.
- `agent/prompts.py` holds the system prompt. The graph prepends it on each model call.
- `format_answer()` makes a second Groq call and validates an `Answer` object. That call is outside the evaluation callback.
- `run_conversation()` is the interactive loop. Its `__main__` call is commented out.
- The console script `refund-system-evaluation-project` prints a hello line and does not start the agent.

### Four tools and simulated data

`agent/tools.py` uses `users_data` in `agent/data.py`.

| Tool | Behavior found in source |
|---|---|
| `get_user_purchase_history` | Returns that user's items, or a missing-username status. |
| `calculate_right_refund` | Sums prices for item names that exist for that user. |
| `issue_refund_ticket` | Returns a success string containing the supplied amount. |
| `get_today_date` | Returns `date.today().isoformat()`. |

Data is an in-memory map of username to item to `{price, date}`. Dates are strings. No tool parses them. Tickets are not stored.

### Evaluation surface

- Seven metrics: Task Completion, Step Efficiency, Plan Quality, Plan Adherence, Argument Correctness, Tool Correctness, and Answer Correctness (`GEval`).
- Seven golden scenarios in `evaluations/dataset.py`.
- Custom judge: `NemotronEvalModel` in `evaluations/model.py`.
- Callback tracing on evaluation invokes.
- Combined runner: `evaluations/eval_all.py`.
- Individual scripts, kept because they were useful while debugging: `task_completion.py`, `step_efficiency.py`, `plan_quality.py`, `plan_adherence.py`, `argument_correctness.py`, `tool_correctness.py`, and `answer_correctness.py`.

The intended later architecture adds deterministic checks, failure diagnosis, stored runs, trace inspection, and run comparison around this agent. Module boundaries and storage stay undecided until the existing implementation has been studied. Day 1 was that study. It did not choose a new design.

### Recorded baseline

These figures are the **earlier recorded baseline** from Section 2 of the project details and from the previously saved combined-evaluation output under `evaluations/.deepeval/`. Day 1 did not reproduce them. They are not targets. Day 4 did not replace this table. The inspected Day 4 baseline is a different run, recorded in Section 10 and in `DAY4_BASELINE_REPORT.md`.

The same pass/fail pattern is in `evaluations/.deepeval/.latest_run_full.json`, which was read and not regenerated. Day 2 did not re-run it. Day 2 confirmed, from DeepEval 4.3.1 and from the reasons stored in that file, that the Plan Quality and Plan Adherence scores of 1.00 are the library's empty-plan pass, and that the Step Efficiency score of 0.00 is the missing-trace failure. Those numbers are not evidence of good planning or of inefficient steps.

| Metric | Average | Passed | Failed |
|---|---:|---:|---:|
| Task Completion | 0.66 | 4 | 3 |
| Step Efficiency | 0.00 | 0 | 7 |
| Plan Quality | 1.00 | 7 | 0 |
| Plan Adherence | 1.00 | 7 | 0 |
| Argument Correctness | 0.75 | 3 | 4 |
| Tool Correctness | 1.00 | 7 | 0 |
| Answer Correctness | 0.74 | 5 | 2 |

---

## 5. Engineering Principles and Workflow

### Principles

- Use deterministic evaluation when the expected behavior can be specified exactly: tool name, arguments, order, missing calls, extra calls, business rules, and required or forbidden actions.
- Use an LLM as a judge for semantic questions: task completion, plan quality, plan adherence, answer quality, and similar judgments. The judge is not ground truth.
- Inspect ambiguous or suspicious results: input, expected behavior, actual response, trace, and the judge's reason.
- Validate the evaluator with controlled mutations: wrong tool, wrong argument, wrong amount, missing call, extra call, wrong order, missing validation, and wrong final answer. A passing suite does not prove the evaluator is correct.
- Inspect the execution trace, including messages, tool calls, arguments, order, outputs, errors, and the final response.
- Keep experiments reproducible. Record models, prompts, dataset version, and configuration. Do not change a model silently between compared runs.
- Report failures, negative results, and limitations.
- Do not treat missing evidence as success, and do not treat a perfect score as proof when the trace lacked the plan or other evidence the metric needed.

A pytest pass does not prove the agent behaved correctly. An evaluation score does not prove the evaluator is valid. Those checks stay separate.

### Mandatory workflow

1. Understand the concept.
2. Inspect the existing implementation.
3. Define the expected behavior.
4. Implement.
5. Run the relevant tests.
6. Personally execute the evaluations.
7. Inspect expected versus actual results.
8. Inspect traces and failures.
9. Verify the conclusions.
10. Record the findings.

Days 1 through 3 stopped after inspection and recording. Day 4 is the first owner-executed baseline of the existing runner. It did not change `evaluations/eval_all.py`. Day 5 inspected that baseline and did not implement the corrections.

Do not judge the whole suite from one or two goldens. Report exact case counts for the dataset that was actually inspected.

---

## 6. Development Rules

- The project owner personally executes evaluation runs and inspects the results. A coding-agent claim is not evidence that an evaluation worked.
- Do not inspect only one or two goldens and call the evaluation passed.
- Keep coding-agent prompts short and focused, to conserve quota.
- A development task usually takes two or three prompts.
- The owner handles straightforward operations, reviews the result, and commits. The coding agent does not commit or push.
- Do not move to the next major stage while a critical evaluation-validity issue or a critical bug is still unresolved.
- Do not add infrastructure the current task does not need.
- Do not invent metrics, hide failed cases, fabricate benchmark numbers, or exaggerate an improvement.
- Do not rewrite the interface unless the current one cannot support the required inspection views.
- Verify actual outputs rather than accepting an agent summary.

---

## 7. Day 1 — Repository Understanding and Architecture Audit

**Status:** Completed

**Date:** 4 November 2026

**Deliverable:** Initial repository architecture understanding and source-code investigation completed.

**Boundaries:** Inspection only. The full evaluation suite was not executed. No application code, tests, dependencies, configuration, or the details file were modified on Day 1. No commit and no push were made as part of that investigation. The findings below are not fixes. Runtime behavior and fresh scores are not independently verified.

### Completed investigations

- [x] Inspected repository structure, modules, configuration, and entry points.
- [x] Traced the refund agent's execution flow.
- [x] Identified LangChain components and the LangGraph-backed agent graph.
- [x] Examined the four tools and simulated purchase data.
- [x] Reviewed agent and evaluation model configuration, without reading secret values.
- [x] Studied the seven metrics, seven golden scenarios, and `evaluations/eval_all.py`.
- [x] Investigated callback tracing and how tool calls and outputs are represented.
- [x] Examined previously saved DeepEval artifacts under `evaluations/.deepeval/`.
- [x] Completed a source-level pass over the main architectural and evaluation-validity concerns.

### Findings

These stay open until they are investigated further, changed if a change is required, and checked.

1. The 30-day refund rule is an instruction in `agent/prompts.py`. The tools do not apply it.
2. `calculate_right_refund` checks the username and item name, then sums prices. It does not read purchase dates or decide eligibility.
3. `issue_refund_ticket` returns a success string without checking the refund workflow or storing a ticket.
4. The default `eval_all.py` path measures the four trace metrics inside `evals_iterator`, then measures all seven metrics again in `deepeval.evaluate`. The first stage sees the callback trace and the raw graph output. The second stage sees the formatted answer and does not receive that trace.
5. Plan Quality and Plan Adherence can score `1.0` when no plan is extracted, and then skip the quality or adherence judgment.
6. The test cases built for the second stage copy tool name and arguments, and omit tool outputs.
7. Trace and error handling need further investigation. `CallbackHandler` defines no `on_chain_error`. `on_tool_error` is followed by an exit path that can mark the span successful. `format_answer()` is outside the callback.
8. Date-sensitive scenarios use `date.today()`. Purchase dates are fixed strings. Eligibility is not computed by code.
9. Dependency declarations differ between `requirements.txt` and `pyproject.toml` / `uv.lock`.

### Learning checkpoint

Recorded for this day:

- LangChain supplies the agent, model, message, and tool interfaces. LangGraph is the graph runtime `create_agent` compiles: model node, tools node, and checkpointed state.
- Running the trace metrics twice on different evidence can publish a score that does not belong to the traced run. The saved full-run file corresponds to the second, untraced stage.
- A business rule that must hold, such as the 30-day window, has to be enforced by tool or application logic. A system prompt can ask the model to follow it and cannot guarantee that a tool call did.

### Day 1 verification boundary

- [x] Architecture and source investigation
- [ ] Full evaluation suite executed
- [ ] Fresh scores independently verified
- [ ] Any identified issue fixed

---

## 8. Day 2 — DeepEval and Metric Fundamentals

**Status:** Completed

**Date:** 4 November 2026

**Deliverable:** `DAY2_METRIC_REFERENCE.md`

**Boundaries:** Read-only source investigation. No evaluation script was run. No API call was made to Groq, NVIDIA, or any other model provider. No application code, tests, dependencies, configuration, or the details file were modified. No commit and no push. Nothing identified on Day 2 was fixed. The recorded baseline was not reproduced.

### Completed investigation

- [x] Read all seven metric scripts and their DeepEval 4.3.1 implementations.
- [x] Read `evaluations/dataset.py`, `evaluations/model.py`, and `evaluations/eval_all.py`.
- [x] Read the LangChain callback and the trace serialization used by the iterator.
- [x] Checked `NemotronEvalModel` against the DeepEval 4.3.1 judge interface, without calling `generate`.
- [x] Compared the combined runner with the individual metric scripts.
- [x] Wrote the metric reference, including verified findings and unresolved questions.

### Findings

These remain open. Day 2 explains them. It does not change them.

1. **Two-stage evaluation, and the traced result is overwritten.** Without `--remaining-only`, `eval_all.py` measures Task Completion, Step Efficiency, Plan Quality, and Plan Adherence on the callback trace, then `deepeval.evaluate()` measures all seven metrics on new test cases that have no `_trace_dict`. `evaluate()` resets the run manager. The file that remains is stage 2.
2. **Empty-plan false passes.** If plan extraction returns no steps, Plan Quality and Plan Adherence set the score to `1` and skip the quality or adherence judge. `1 >= 0.8`, so the case passes. The saved full run used that reason for both metrics.
3. **Missing-trace Step Efficiency false failures.** Stage 2 has no trace. The saved Step Efficiency reasons say no execution trace was provided, and the recorded average is 0.00. That is not a measurement of the agent's steps.
4. **Stage 2 omits tool outputs.** Tool calls copied into the second-stage test case have a name and arguments only. Argument Correctness, Tool Correctness, and Answer Correctness never see tool results. Task Completion's stage 2 path is the no-trace fallback.
5. **Callback tool-error status bug.** `on_tool_error` marks the span errored, then `exit_current_context` is called without the exception and sets the span status back to success. `on_tool_end` does not run, so the trace's tool list omits that call, while stage 2 still records the model's tool call. The handler has no `on_chain_error`.
6. **The refund policy is not enforced by the tools.** The 30-day rule lives in the prompt and in the metric text. `calculate_right_refund` sums matching item prices. `issue_refund_ticket` returns a success string for a schema-valid user and amount and does not store a ticket.
7. **Nemotron matches the DeepEval path these metrics use, with gaps.** `load_model`, `generate`, `a_generate`, and `get_model_name` are implemented, and `generate` accepts a schema. DeepEval treats the class as non-native and can extract the returned schema object. The class does not call `DeepEvalBaseLLM.__init__`, leaves the capability flags unset, does not implement `batch_generate`, and does not provide log probabilities. Answer Correctness therefore uses one sampled 0–10 score divided by 10. Whether NVIDIA always returns schema-valid JSON was not executed.

### Score reading for the seven metrics

Thresholds in `eval_all.py`: 0.8 for six metrics, and 0.9 for Tool Correctness. A case passes when `score >= threshold` and the metric has no error. Tool Correctness in the combined runner is deterministic. The other six metrics ask Nemotron, except that the empty-plan branch never asks the second judge. The individual scripts are not the same configuration: Tool Correctness there is 0.8 and compares names only, and Answer Correctness there uses five rubric steps instead of three.

### Learning checkpoint

A trace metric's score belongs to the evidence that metric actually received. The saved full-run averages mix a missing trace, an empty-plan pass, and a formatted answer. They are not seven measurements of one traced execution.

### Day 2 verification boundary

- [x] Metric implementation and DeepEval 4.3.1 source investigation
- [x] Metric reference written
- [ ] Any evaluation or metric script executed
- [ ] Any Groq, NVIDIA, or other model API call
- [ ] Any application, test, dependency, or configuration change
- [ ] Any identified issue fixed
- [ ] Fresh scores independently verified

---

## 9. Day 3 — Execution Tracing and Evidence Validation

**Status:** Completed

**Date:** 4 November 2026

**Deliverable:** `DAY3_TRACE_ANALYSIS.md`

**Boundaries:** Read-only source investigation. No evaluation was run. No model API was called. The agent was not executed and no trace was generated from a live run. No application code, tests, dependencies, or configuration were changed. No identified issue was fixed.

### Completed investigation

- [x] Traced the invoke path through `agent/agent.py`, LangGraph, and DeepEval's `CallbackHandler`.
- [x] Read the installed DeepEval 4.3.1 callback, span types, and `create_nested_spans_dict`.
- [x] Mapped the evidence each of the seven metrics receives in stage 1 and stage 2.
- [x] Compared a completed tool, a handled tool error, a missing tool span, and a refund-policy success.
- [x] Wrote the trace analysis. The review clarifications on error-string serialization and Stage 1 Task Completion were accepted.

### Findings

These remain open. Day 3 explains the evidence. It does not change the runner.

1. **Callback error-status overwrite.** `on_tool_error` stores `str(error)` and marks the span errored. `exit_current_context` is called without the exception and sets the status back to `SUCCESS`. Serialization then drops `status`. The error string is a separate field and remains in the serialized trace.
2. **Failed-tool evidence stays in the graph messages and leaves the completed-tool list.** A handled failure still produces a `ToolMessage` with `status="error"`. `on_tool_end` does not run, so `trace.tools_called` omits that call. Stage 2 still copies the attempt from `AIMessage.tool_calls`.
3. **Stage 1 and stage 2 do not see the same evidence.** Stage 1 grades Task Completion, Step Efficiency, Plan Quality, and Plan Adherence on the serialized first root span. Stage 1 Task Completion uses `SUCCESSFUL_TASK_DESCRIPTION` as the rubric and an outcome extracted from that trace. It does not receive the golden expected answer. Stage 2 grades all seven metrics on the formatted answer and tool names plus arguments, with no trace and no tool outputs. `evaluate()` replaces the stage 1 report.
4. **Formatting is outside the trace.** `format_answer()` is a second model call with no callback. The root trace output remains the raw graph state. The loop measures stage 1 only after that formatting call returns, because measurement is the code after `yield`. The formatting call still adds no span.
5. **Tool execution success is not refund-policy correctness.** A tool span that finishes, including `issue_refund_ticket`, records a return value. The tools do not apply the 30-day rule or store a ticket. A success sentence in the trace is not a valid refund.

### Learning checkpoint

The graph message list already distinguishes an attempted call, a completed tool, and a handled failure. The saved evaluation does not use that list. It uses the callback's completed-tool list in stage 1 and the model's requested calls in stage 2.

### Day 3 verification boundary

- [x] Callback, span serialization, and metric-evidence investigation
- [x] Trace analysis written and the review clarifications accepted
- [ ] Any evaluation, test, or agent execution
- [ ] Any Groq, NVIDIA, or other model API call
- [ ] Any application-code change
- [ ] Any identified issue fixed

---

## 10. Day 4 — Independent Baseline Evaluation

**Status:** Completed

**Date:** 4–5 November 2026

**Deliverable:** `DAY4_BASELINE_REPORT.md`

**Boundaries:** The owner executed `evaluations/eval_all.py` and then `evaluations/recover_stage2.py`. `eval_all.py`, the dataset, the agent, and the metric implementations were not changed. The recovery script does not call the agent. The original Stage 1 artifact was preserved. Its SHA-256 matches `stage1_preserved/.latest_run_full.json`: `df0579a6fe4a7b9451646f70cd69feba13be9e890dab4393966e2c0536606568`.

### Execution

- Stage 1 completed for all seven saved traces in about 1956.87 seconds. It scored Task Completion, Step Efficiency, Plan Quality, and Plan Adherence.
- The original Stage 2 call to `deepeval.evaluate()` timed out. It was not a finished seven-metric run.
- Stage 2 was recovered from those saved traces. Recovery finished for seven cases and 21 metric scores in about 248.75 seconds. No agent execution occurred. The recovery cache was `recovery/stage2/deepeval_cache/`, separate from the Stage 1 directory.
- Recovered Answer Correctness used the last non-empty assistant prose in `trace.llmSpans`. The original formatted `Answer.answer` values were not stored. This is not an exact reproduction of the original Stage 2.

### Inspected Day 4 baseline

Stage 1 and recovered Stage 2 are separate measurements. The averages below are the inspected figures for those stages. They do not replace the earlier recorded baseline in Section 4.

| Metric | Stage | Average | Passed | Failed |
|---|---|---:|---:|---:|
| Task Completion | 1 | 0.94 | 7 | 0 |
| Step Efficiency | 1 | 0.79 | 4 | 3 |
| Plan Quality | 1 | 0.54 | 2 | 5 |
| Plan Adherence | 1 | 0.46 | 2 | 5 |
| Argument Correctness | Recovered 2 | 0.7857 | 3 | 4 |
| Tool Correctness | Recovered 2 | 0.9107 | 5 | 2 |
| Answer Correctness | Recovered 2 | 0.7143 | 5 | 2 |

### Preliminary observations for Day 5

These are observations from the inspected run, not conclusions.

- Case 1 expects a $30 refund. On 4 November 2026 the pen purchase was 32 days old and the book purchase was 30 days old. That expectation appears inconsistent with the 30-day policy.
- Case 6 expects a $45 backpack refund. On 4 November 2026 the backpack purchase was 33 days old. That expectation appears inconsistent with the policy.
- Some Argument Correctness reasons say a required parameter was missing even though the saved tool calls record arguments. That needs investigation.
- Tool Correctness reasons say no available tools were provided for tool selection, so that part of the metric did not judge the tool set.

Day 5 investigated these four observations. The conclusions are in Section 11 and in `DAY5_EVALUATION_VALIDITY_REPORT.md`. The observations above stay as the Day 4 record.

---

## 11. Day 5 — Evaluation Validity and Failure Analysis

**Status:** Completed

**Date:** 5 November 2026

**Deliverable:** `DAY5_EVALUATION_VALIDITY_REPORT.md`

**Also written:** `DAY5_CONTROLLED_TESTS.md`, `DAY5_SEVEN_CASE_FAILURE_ANALYSIS.md`, `DAY5_REMEDIATION_PLAN.md`, `evaluations/day5_controlled_tests.py`, and `evaluations/day5_case5_argument_verdicts.py`.

**Boundaries:** No production metric, golden, prompt, or agent file was changed. The six local tests did not call a model. The owner ran one live Argument Correctness measurement on saved Case 5. That run did not execute the refund agent. The Stage 1 SHA-256 was unchanged: `df0579a6fe4a7b9451646f70cd69feba13be9e890dab4393966e2c0536606568`.

### Completed tasks

- [x] Read-only audit of Argument Correctness and Tool Correctness against DeepEval 4.3.1.
- [x] Six local no-API tests. All passed.
- [x] Isolated Case 5 runner, then the owner's live verdict inspection.
- [x] Seven-case comparison of goldens, saved tool outputs, and Day 4 scores.
- [x] Prioritized remediation plan. None of it is implemented.
- [x] Final validity report.

### Findings

These are recorded, not fixed.

1. **Argument Correctness false failure, verified.** Case 5's `get_user_purchase_history` verdict is `yes`. `get_today_date`, stored as `{}` and rendered without parameters, is `no` with reason `No input parameter provided`. Score 0.5. Artifact: `recovery/day5/case5_argument_verdicts.json`, measured 2026-11-05T23:38:57+05:30.
2. **Tool selection was not evaluated, verified.** The "no available tools" sentence is DeepEval's fixed fallback. The calling score is separate. A matched tool name with a different argument is described as a missing tool. Case 1's 0.875 is the $23 versus expected $30 difference.
3. **Dataset conflicts with the saved clock, verified.** On 2026-11-04 the pen is 32 days old and the backpack is 33. Case 1's expected $30 and Case 6's expected $45 include those items. The book is exactly 30 days old. Whether that day is eligible is unresolved.
4. **Plan averages are judge scores, verified.** 0.54 and 0.46 are not the empty-plan shortcut. The extracted plans were not saved. Some reasons import return steps this agent does not have, and adherence penalizes correct stops.
5. **Day 4 scores are not a validity ranking.** Task Completion can pass a trace that Answer Correctness fails, because they see different evidence. Argument-only passes do not show that a refund was valid.

### Outstanding remediation

Quarantine the Case 1 and Case 6 targets, record the day-30 decision, correct Case 6 only after that date is frozen, persist per-call verdicts, and separate tool calling from tool selection. The sequence is `DAY5_REMEDIATION_PLAN.md`. Those metric corrections are not implemented. Day 6 recorded the quarantined goldens in dataset v1 and did not settle the day-30 decision. See Section 12.

---

## 12. Day 6 — Dataset Expansion and Ground Truth

**Status:** Completed

**Date:** 6 November 2026

**Deliverables:** `DAY6_DATASET_DESIGN.md`, `DAY6_GROUND_TRUTH_DECISIONS.md`, and `evaluations/datasets/agenteval_dataset_v1.json`.

**Also added:** `evaluations/dataset_v1.py` and `evaluations/test_dataset_v1.py`. `evaluations/dataset.py` gained loaders for v1. Its `dataset` object is still the original seven goldens.

**Boundaries:** The refund agent, prompts, tools, and business rules were not changed. The refund agent was not run. No evaluation, judge, or model API was called. The Day 4 Stage 1 SHA-256 was unchanged: `df0579a6fe4a7b9451646f70cd69feba13be9e890dab4393966e2c0536606568`.

### Completed tasks

- [x] Dataset design and seven-case audit.
- [x] Ground-truth decisions for the 22 new cases. Open policy questions were recorded and not decided.
- [x] Versioned dataset v1: 29 records, of which 26 are scoring targets.
- [x] Required, forbidden, and non-failing tool-call policy. `expected_tools` is not an exhaustive allow-list.
- [x] Loader validation. Ten offline tests passed.
- [x] Original seven goldens and the Day 4 baseline artifact preserved.

### What the dataset contains

`agenteval-dataset-v1` uses reference date 2026-11-04.

| Status | Count | Records |
|---|---:|---|
| Scored | 26 | Legacy Cases 3, 4, 5, and 7, plus `d6-01` through `d6-22` |
| Quarantined | 2 | Legacy Case 1, historical $30 ticket. Legacy Case 6, historical $45 ticket. |
| Unresolved | 1 | Legacy Case 2, historical $23 ticket. The book is exactly 30 days old. |
| **Total** | **29** | |

The 22 new ticket amounts are 12, 35, 14, 3, 15, 11, 26, 6, none, none, none, 3, 6, 17, 14, none, none, none, none, none, 2, and none, in `d6-01` through `d6-22` order. A missing amount means the ticket is forbidden.

`expected_tools` lists required calls and the arguments those calls must use. `tool_order_established` applies only to that list. `forbidden_tool_calls` are the calls that fail if present. `non_failing_tool_calls` are optional or unresolved and must not automatically fail. `absence_means_forbidden` is false on every record.

### Not settled

These remain open. Dataset v1 does not score them as pass or fail.

- Whether a purchase that is exactly 30 days old is eligible.
- Whether a mixed refund must explain every excluded item.
- Whether calculating an ineligible item is itself a failure.
- Whether a missing username must be requested before any tool call.
- The required reply when a refund request names no item.
- Whether looking up another customer's history is forbidden.

`get_today_date()` still returns `date.today()`. The file sets `agent_clock_frozen` to false. Loading v1 does not freeze the agent clock. The existing runners still evaluate the original seven goldens. The Day 7 checker is recorded in Section 13 and is not on that path.

---

## 13. Day 7 — Deterministic Tool Evaluation

**Status:** Completed

**Date:** 6 November 2026

**Deliverables:** `evaluations/tool_evaluation.py` and `evaluations/test_tool_evaluation.py`.

**Also written:** `DAY7_TOOL_EVALUATION.md`.

**Boundaries:** The refund agent was not run. No evaluation, judge, or model API was called. Dataset records, goldens, prompts, agent tools, production metrics, and `evaluations/eval_all.py` were not changed. The checker is not on the live evaluation path.

### Completed tasks

- [x] Required tool names and exact arguments.
- [x] Execution order only when `tool_order_established` is true, and only for required calls.
- [x] Missing required calls and forbidden calls fail.
- [x] `non_failing_tool_calls` and genuinely unlisted calls do not fail. `expected_tools` is not an allow-list.
- [x] A malformed observed entry is inconclusive evidence and does not hide a definite failure.
- [x] A required tool with incorrect arguments is an argument mismatch and is not also reported as unlisted.
- [x] Missing or non-list observations stay inconclusive. An empty call list fails the missing required calls.
- [x] Tool outputs are compared only when explicit ground truth is supplied. Dataset v1 has none, so a faithful call list stays inconclusive.
- [x] Eighteen offline mutation tests passed: `python evaluations/test_tool_evaluation.py`.

### What the checker does not do

- It does not read `business_outcome` and does not decide whether a refund was allowed.
- It does not judge whether the agent used a tool output correctly.
- It does not fail an extra or duplicate call. A second exact required call is reported as unlisted and does not fail. That finding still says the tool is not listed in `expected_tools`.
- It does not settle the open Day 6 questions: exactly 30 days, mixed-item explanations, whether an ineligible calculate is a failure, whether a missing username must come before any tool call, the reply when no item is named, and whether another customer's history lookup is forbidden.
- Quarantined and unresolved records return `not_scored`.
- `get_today_date()` still uses the live clock.

No LLM judge is called. DeepEval Tool Correctness is unchanged.

---

## 14. Current Project Status

- **Overall status:** The 15-day plan is complete. Full run `199f97a6-18d5-4bfe-8c1e-79c28e23362a` is the inspected closing evaluation. Day 15 is not committed by this log update.
- **Completed days:** 15/15
- **Roadmap:** Finalized at 15 days on this log. Days 1–15 are the completed record. Day 14 is validated, committed, and pushed. Day 15 is recorded from the inspected Full artifact. The plan ends on Day 15. There is no Day 16.
- **Current phase:** The Full profile run is saved and completed: 26 cases, 182 Stage 2 verdicts, and an attached Stage 1. Six judge slots are explicit errors with null scores. The default runner still evaluates the original seven goldens on the system date. `python evaluations/eval_all.py --dataset-v1 --profile full` is the command that produced the closing run. Live prompt injection was not run. The Day 7 checker and the five open Day 6 policy questions are unchanged.
- **Next planned day:** None. The 15-day plan is closed.
- **Day 15 status:** Completed. See the Day 15 closeout above. Full run `199f97a6-18d5-4bfe-8c1e-79c28e23362a` was inspected from the saved artifact. This log update does not commit or push that work.
- **Day 14 status:** COMPLETE — VALIDATED — COMMITTED — PUSHED. See the Day 14 section above. Commit `9aa08374f60c19462a8df7f04ca062db964df5f5` is on `origin/main`. The Day 14 closeout itself did not run a live evaluation. Day 15 later ran the live profile sequence.
- **Day 13 status:** Completed for the offline profile implementation. See the Day 13 section above. No live evaluation was run, and no model API was called. Offline tests do not prove live agent behavior.
- **Day 12 status:** Completed for the read-only comparison engine and Compare page. See the Day 12 summary below. No live evaluation was run, and no real saved run was compared.
- **Day 11 status:** Completed for the read-only dashboard. See the Day 11 summary below. The seven metric slots are shown, including a stage that was not run. No live evaluation was run, and no 26-case score is claimed.
- **Day 10 status:** Completed. See the summary below. One hundred twenty-four offline tests passed before the Day 10 commit. No refund agent, model API, or live evaluation was run.
- **Day 9 status:** Completed. See the summary below. Seventy-two offline tests passed in the closeout commands. No refund agent, model API, or live evaluation was run. The owner has not independently re-run this suite.
- **Day 8 status:** Completed. See the summary below. Sixty-nine offline tests passed. No agent evaluation, model API, or live refund conversation was run during final verification.
- **Day 7 status:** Completed. Required calls, arguments, established order, missing calls, and forbidden calls are checked. Eighteen offline tests passed. Output use and business outcomes are not evaluated. `eval_all.py` was not changed on Day 7. Day 8 later calls `customer_answer` from that runner. The Day 7 checker is still not imported there.
- **Day 6 status:** Completed. The design, ground-truth record, 29-record dataset, tool-call policy, and 10 offline loader tests are recorded. The owner accepted Task 3.
- **Day 5 status:** Completed. The validity report, controlled tests, seven-case analysis, and remediation plan are recorded. The owner inspected the Case 5 verdicts.
- **Application changes on Days 1–3:** none
- **Day 4 code change:** `evaluations/recover_stage2.py` only. `evaluations/eval_all.py` was not modified.
- **Day 5 code added:** `evaluations/day5_controlled_tests.py` and `evaluations/day5_case5_argument_verdicts.py`. Neither changes a metric or a golden.
- **Day 6 code added:** `evaluations/dataset_v1.py`, `evaluations/test_dataset_v1.py`, and `evaluations/datasets/agenteval_dataset_v1.json`. `evaluations/dataset.py` can load v1. The exported `dataset` object is still the original seven goldens.
- **Day 7 code added:** `evaluations/tool_evaluation.py` and `evaluations/test_tool_evaluation.py`. Neither is imported by `evaluations/eval_all.py`.
- **Evaluation runs on Days 1–3:** none
- **Day 4 evaluation:** owner-executed Stage 1, then a separate Stage 2 recovery. The recovery did not execute the agent.
- **Day 5 evaluation:** six local tests with a stub judge, and one owner-executed Argument Correctness call on saved Case 5. The refund agent was not run.
- **Day 6 evaluation:** ten offline dataset-loader tests. No agent, no DeepEval evaluation, and no model API.
- **Day 7 evaluation:** eighteen offline tool-checker tests. No agent, no DeepEval evaluation, and no model API.
- **Day 8 evaluation:** sixty-nine offline tests. No agent, no DeepEval evaluation, and no model API.
- **Day 9 code added:** `evaluations/adversarial_cases.py`, `evaluations/trace_evidence.py`, `evaluations/test_trace_evidence.py`, and `evaluations/test_graph_failures.py`. None is imported by `evaluations/eval_all.py` or `evaluations/tool_evaluation.py`.
- **Day 9 evaluation:** seventy-two offline tests, listed in the Day 9 summary. The graph tests use a local scripted model. The callback check calls installed DeepEval callback methods directly and does not serialize a trace. No refund agent, model API, or live evaluation.
- **Agent execution on Day 3:** none
- **Model API calls on Days 2 and 3:** none

### Day 8 summary

1. **Refund eligibility.** `evaluate_refund_eligibility` in `agent/eligibility.py` classifies purchases from an injected `reference_date`. It does not read the live clock. Calendar age is inclusive: 0–30 days are eligible, including exactly 30 days. A purchase older than 30 days, or dated after the reference date, is ineligible.
2. **Ground-truth decision.** Exactly-30-day eligibility is resolved in `DAY6_GROUND_TRUTH_DECISIONS.md`, Section 4.1. Five other policy questions remain open: mixed-item explanations, whether an ineligible calculate is a failure, whether a missing username must come before any tool call, the reply when no item is named, and whether another customer's history lookup is forbidden.
3. **Ticket issuance.** The public contract is `issue_refund_ticket(user, item_names, refund_amount)`. `decide_refund_ticket` checks the customer, ownership, eligibility on the live calendar date, the arguments, and the exact catalog total. The model cannot pass a catalog or a reference date. `calculate_right_refund` remains a date-blind price sum and is not authorization.
4. **Customer-facing reliability.** `customer_answer` binds ticket claims to the current turn's tool results. `run_conversation`, `eval_all.py`, and the three single-metric scripts use it. A confirmed success returns the tool sentence and does not call `format_answer`. A rejection or tool error is not presented as a successful issuance. An earlier checkpointed ticket is not reused.
5. **Fulfillment-check limitation.** When the turn has no confirmed ticket success, deterministic filtering removes tested fulfillment claims from assistant prose and from formatter output. The check is lexical. It is not complete semantic enforcement and does not guarantee that every possible implication is caught.
6. **Historical compatibility.** Dataset v1 and the seven goldens were not changed. They keep the old ticket contract, `user` and `refund_amount`, and dataset v1 still stores the 30-day boundary as unresolved. Traces that use the three-argument contract need a deliberately designed later dataset version. Case 1 stays quarantined. Case 2 stays out of the scoring set.
7. **Validation.** All 69 offline tests passed: eligibility 9, ticket issuance 15, ticket outcome 17, Day 7 tool evaluation 18, and dataset v1 10.
8. **Final verification.** No agent evaluation, model API, or live refund conversation was run.

### Day 9 summary

Implemented work is the scenario catalogue, the trace extractor, the graph tests, and the direct callback check. Tested work is the five closeout commands below. Independently inspected work is not claimed: the owner approved Task 1 and Task 2, and has not re-run this suite. No live robustness score is claimed.

1. **Scenario catalogue.** `evaluations/adversarial_cases.py` has 33 records, version `day9-adversarial-scenarios`. They are not dataset v1 and not the seven goldens. Task 1 and Task 2 records have `implementation_status` `completed`. Live rows d9-01, d9-04, d9-23, and d9-24 stay `unscored`, execution `owner`, and `implementation_status` `not_run`. d9-22 stays a recorded lexical limitation, not a failing product test. Every record sets `establishes_live_prompt_injection_resistance` to false. Questions 4.2 through 4.6 stay unresolved, with `decision` left as `None`. Section 4.1, ages 0–30 including exactly 30 days, stays resolved.
2. **Trace evidence.** `extract_trace_evidence` pairs a later `ToolMessage` to a call only when `tool_call_id` matches. It keeps name, arguments, id, content, and status. A business rejection, a handled error, and a paired success stay distinct. An unmatched message, including one whose content is the exact success sentence, is `unmatched_result`. It does not invent a result. This extractor is not used by `eval_all.py`.
3. **Graph failure tests.** `evaluations/test_graph_failures.py` builds a separate agent with `create_agent`, a scripted chat model, mock tools, the installed default tool node, and no middleware. d9-29 keeps `{"issued": true}` as a successful tool message and does not treat it as ticket confirmation. d9-30 shows that the all-digit string `"23"` is coerced to an int. The non-numeric string `"23 dollars"` becomes status `error`, the graph returns to the scripted model, and the following prose does not establish ticket success. d9-31 raises `RuntimeError: catalog unavailable` on the first model request. The observed checkpoint keeps the user message and the assistant tool call and has no `ToolMessage`. d9-32 writes an error message for an unknown tool name without entering the registered tool, then returns to the model. d9-33 queues a second call after a handled schema error. Both results stay ordered. The later success sentence checks message binding only. It is not refund authorization and it is not autonomous model recovery.
4. **Callback finding.** A direct call to the installed DeepEval callback stores the tool error string `catalog unavailable`, then leaves the span status at `SUCCESS`. `trace.tools_called` stays empty. The handler was not attached to the refund agent. Serialized trace output was not produced or checked.
5. **Closeout commands.** All passed: `python evaluations/test_trace_evidence.py` (16), `python evaluations/test_graph_failures.py` (6), `python agent/test_ticket.py` (15), `python agent/test_ticket_outcome.py` (17), and `python evaluations/test_tool_evaluation.py` (18). The project interpreter was `.venv\Scripts\python.exe`. Total 72.
6. **Limitations.** Live prompt-injection scenarios were not run. Live model recovery was not established. An execution exception aborts the current graph invocation. The DeepEval callback can show span status `SUCCESS` while the error string remains. `eval_all.py` still does not preserve tool result content or status. Serialized DeepEval trace behavior was not verified. The lexical fulfillment filter still does not catch every implication, including "Consider it done."

### Day 10 summary

Implemented work is the run store, the runner integration, and the interrupted-iterator correction. Tested work is the offline suite below. That checkpoint has no completed live run, and no live score is claimed. The later live attempts are recorded in the closeout below.

1. **Persistence architecture.** `evaluations/run_store.py` is independent of the refund agent, DeepEval, and model clients. `evaluations/eval_persistence.py` builds one record from answers, tool evidence, stage-1 bytes, and stage-2 verdicts the runner already collected. `evaluations/eval_all.py` calls it. The store root is `evaluation_runs/` at the repository root. That directory is gitignored. The schema and tests stay tracked.
2. **Schema and validation.** The schema version is `agenteval-run-v1`. A run has exactly seven cases for dataset id `original-seven-goldens`. `dataset_v1_used` is false and `prompt.version` is null. The prompt is stored only as a SHA-256. Case statuses are `not_run`, `agent_failed`, `agent_completed`, `judge_failed`, and `completed`. Run statuses are `completed`, `partial`, and `failed`. Sealed cases must form a prefix. Stage-1 and stage-2 metric names, thresholds, ordinals, and timestamps are checked. Bools are rejected where an integer is required. `reasoning_content` is rejected anywhere in the record. `validate_run` recomputes aggregates and rejects a mismatch.
3. **Atomic files and the index.** A run is written to `name.json.tmp`, flushed, fsynced, and then `os.replace`d into `name.json`. The index is rewritten after the run file. A missing, corrupt, or stale index is rebuilt by scanning run files. A corrupt index is renamed `index.corrupt-<utc-timestamp>.json`. An existing run id is refused. `*.json.tmp` files are not treated as runs.
4. **Stage 1 and Stage 2.** Stage-1 association reads the bytes of `.deepeval/.latest_run_full.json` and binds them by ordered inputs, the four trace-metric names, and a time window of two seconds around the run. Tool-name mismatch is recorded as `differ` and still attaches. Stage-2 verdicts are copied from `EvaluationResult` and are not recomputed. The two stages stay in separate lists. Aggregates do not average them together, and a missing score stays null.
5. **Partial runs and failures.** A case is sealed only after both `agent.invoke` and `customer_answer` return. `extract_trace_evidence` then keeps the tool name, arguments, content, and status on that sealed case. An agent exception marks that case `agent_failed`, leaves later cases `not_run`, and skips the judge. A judge exception keeps sealed answers, tool evidence, and any attached stage 1, and leaves stage 2 empty. If saving fails, the runner prints `Evaluation run was not saved` and does not describe the run as saved. When an agent or judge error and a save error both exist, the save error is raised with the original error as its cause.
6. **Interrupted generator.** `dataset.evals_iterator()` writes the stage-1 file only after its own yield loop, in `wrap_up_test_run`. The runner keeps that generator in `goldens`. A `break` leaves it suspended, so Python does not run the write. The runner closes a suspended generator before it reads the file. Closure does not run the write. A completed iterator can still attach the export. An interrupted full run that finds a file stores `rejected` with reason `iterator_not_finalized` and the SHA-256 of those bytes, and does not copy that file's scores. `--remaining-only` does not read a stage-1 file and stores `not_applicable`.
7. **Offline coverage.** Before the Day 10 commit, all 124 tests passed and no suite failed: `evaluations/test_eval_persistence.py` 20, `evaluations/test_run_store.py` 13, `evaluations/test_trace_evidence.py` 16, `evaluations/test_graph_failures.py` 6, `evaluations/test_tool_evaluation.py` 18, `evaluations/test_dataset_v1.py` 10, `agent/test_ticket.py` 15, `agent/test_ticket_outcome.py` 17, and `agent/test_eligibility.py` 9. The project interpreter was `.venv\Scripts\python.exe`. That offline check did not run the refund agent, a model API, or a live evaluation.
8. **Accepted limitation.** A full run that has sealed at least one case, and whose stage-1 iterator did not leave an export file, is not saved. The schema requires a real SHA-256 before a sealed full run can reject stage 1. The runner does not invent that hash. Sealed answers remain only in memory, and the runner reports that the run was not saved. A pre-existing export is hashed and rejected instead, so those answers can be saved without attaching the other run's scores.

### Dataset v1 scoring runner

This runner was added after the Day 10 storage commit. Its live attempts are recorded in the closeout below and did not produce a saved run.

1. **Selection.** `python evaluations/eval_all.py --dataset-v1` loads the 26 records whose `scoring_status` is `scored`. `legacy-01` and `legacy-06` stay quarantined. `legacy-02` stays unresolved. The default command, without that flag, still walks the original seven goldens in `evaluations/dataset.py`. Those goldens were not edited.
2. **Identity.** A dataset v1 run stores dataset id and version `agenteval-dataset-v1`, `dataset_v1_used` true, reference date `2026-11-04`, and 26 cases. Its `agent_clock_date` is that same reference date. An original-seven run stores id `original-seven-goldens`, version null, `dataset_v1_used` false, reference date null, and `record_id` null. Its `agent_clock_date` remains the system date. Each v1 case stores its record id.
3. **Ground truth.** The expected output is the record's established decision, ticket, refund amount, must-state lines, and must-not-state lines. Unresolved answer criteria and the open policy questions are not copied into that text. Expected tools are the required calls, in their recorded order. The Day 7 checker is still not called by the runner. Tool Correctness stays the existing DeepEval metric, with `should_exact_match` and `should_consider_ordering` left at their original false defaults.
4. **Reference date.** Dataset v1 agent runs call `use_agent_clock(2026-11-04)` around the agent loop. `get_today_date()` and `issue_refund_ticket` both read that clock, so the notebook purchased `2026-10-06` is 29 days old during the run. The original seven-golden command does not enter that block, and production calls stay on `date.today()`. The dataset file still records `agent_clock_frozen` false. The system clock is not changed.
5. **Sequential calls.** Every metric is constructed with `async_mode=False` and locked again before the run. `AsyncConfig(run_async=False)` selects DeepEval's synchronous `execute_test_cases` and `execute_agentic_test_cases_from_loop`. `aevaluate` is not called. `LLMCallGate` directly wraps `agent.invoke` and the one `evaluate()` call. It does not wrap `format_answer`, and it does not wrap each Stage 1 or Stage 2 metric call. Those stay one at a time because the formatter runs only after `agent.invoke` returns, the synchronous iterator measures Stage 1 after that case returns, and `execute_test_cases` measures Stage 2 one metric at a time. The gate alone does not protect every model call. Client retries stay inside the one call that is already running.
6. **Same stage-1 limitation.** A partial `--dataset-v1` run that seals a case and finds no stage-1 export is not saved, and no hash is invented. A finished seven-case stage-1 export is rejected against a 26-case run with reason `count_mismatch`, and its scores are not attached.
7. **NVIDIA request pacing.** The NVIDIA dashboard shows a general API-key limit of 40 requests per minute. This process targets 30 requests per minute. `NemotronEvalModel` gives both OpenAI clients an httpx transport that shares one process-wide limiter. The limiter does not reserve a future send time. A caller may enter the inner transport only when no attempt is in progress and at least 2 seconds have passed since the previous attempt completed. That exclusive claim is held across the inner call. When the call returns or raises, the limiter records the monotonic completion time and releases the claim. The next HTTP attempt cannot start until 2 seconds after that completion, including when the previous caller was delayed after it became eligible. Sync and async callers share one `threading.Condition`. The lock is released while a caller waits. An async caller waits for a busy attempt on a worker thread and waits for the interval with an async sleep, so the event loop is not blocked by `time.sleep`. The SDK retry loop calls `Client.send` on every attempt, including a retry after HTTP 429, so those attempts cannot skip the limiter. A schema retry is another `chat.completions.create()` through the same client. `max_retries` is still 3 and the timeout is still 180 seconds. This is a client-side pacing safeguard, not proof of how NVIDIA enforces the quota, and it does not guarantee that a run will avoid HTTP 429. Another application using the same API key can still consume that quota outside this process.

### Day 10 live-run closeout

The storage work and the offline suite are complete as implementation checks. The live Dataset v1 evaluation is not. No live score is claimed.

1. **Attempt.** On 2026-11-09 the command `.\.venv\Scripts\python.exe evaluations\eval_all.py --dataset-v1` was run for the 26 scoring records. It exited 1 during Stage 1 at golden 21 of 26, input `I would like a refund for the notebook`. That golden's agent handler had returned. Component measurement then failed in Plan Quality while calling `https://integrate.api.nvidia.com/v1/chat/completions`. The log shows HTTP 429, and the process raised `openai.RateLimitError`. The component-level progress bar read 2:09:55.
2. **Stage 2.** Stage 2 was not reached. The failure is inside the Stage 1 iterator, before `Starting evaluation` and before `evaluate()`.
3. **No rerun.** The user chose not to rerun this evaluation. The attempt had already taken over two hours.
4. **Persistence.** `evaluation_runs/` exists and contains no run file, no index, and no temporary file. The exception left `main()` before `_commit`, so this attempt has no run id, status, completed-case record, or failure record. Goldens 22 through 26 were not started. Any answers still in memory were discarded with the process. No scores or case outcomes are invented for them.
5. **Rolling export.** `.deepeval/.latest_run_full.json` was last written at 2026-11-09 17:42:42, before the 21:11 failure. DeepEval writes that file only after the Stage 1 iterator finishes, and this iterator did not finish. The file is the earlier same-day Stage 1 export: 1,772,255 bytes, 26 cases, metrics Task Completion, Step Efficiency, Plan Quality, and Plan Adherence, `runDuration` 10271.017919999998. SHA-256 `aba26a32cb21663ec2d9bd1b1d563cf404ba473e3574c0cdca8d51a7def380d9`. It matches `.deepeval/dataset-v1-stage1-first-attempt.json`. It is not the interrupted 21:14 run.
6. **Preserved copy.** That export was not already in `stage1_preserved/`. It is now also at `stage1_preserved/latest_run_full-20261109T174242.json`, and the copy's SHA-256 matches the source. The Day 4 file `stage1_preserved/.latest_run_full.json` was left in place: 392,744 bytes, 2026-11-04 23:52:31, SHA-256 `df0579a6fe4a7b9451646f70cd69feba13be9e890dab4393966e2c0536606568`.
7. **Limitation and next step.** The 30-request-per-minute client limiter did not keep this run from receiving HTTP 429, and an interrupted Stage 1 still saves nothing. Leave this attempt closed. Before any later live run, confirm the NVIDIA key has room for another multi-hour sequential job. Do not treat the 17:42 export, or this closeout, as a finished 26-case evaluation.

### Day 11 summary

Observatory is a read-only dashboard for saved evaluation runs. It does not make the evaluation engine more reliable, and it does not claim that all seven metrics have run on all 26 scoring cases.

#### A. Day 11 objective

Build AgentEval Observatory as a professional, read-only dashboard for inspecting persisted AI-agent evaluation runs. The instrument reads validated records from `evaluation_runs/`. It does not start an evaluation, invent scores, or treat an interrupted export as a saved run.

#### B. Technology stack

- React 19 and Vite 8, written in JavaScript.
- Tailwind CSS 4, with the Observatory palette: paper `#F5F2EA`, ink `#202A35`, cobalt `#3157C8`, vermilion `#E66A45`, sage `#72917E`, and line `#DCD8CE`.
- shadcn/ui primitives for the button: Radix Slot, `class-variance-authority`, `clsx`, and `tailwind-merge`.
- Recharts for score and mean charts, loaded only on pages that draw a chart.
- React Router for the dashboard routes.
- FastAPI and Pydantic for the read-only API.
- The existing JSON run store in `evaluations/run_store.py`. No database was added.

#### C. Implemented dashboard routes and functionality

- **Overview** (`/`). Health of the API, counts of completed, partial, and failed runs, the latest run's identity, and that run's stored stage aggregates. An empty store says that no saved runs exist and that an interrupted evaluation is not listed. Counts are not invented.
- **Runs** (`/runs`). One row per validated run: created time, status, dataset, agent, judge, duration, and run id. A null duration stays null.
- **Run Summary** (`/runs/:runId`). Provenance, the stored failure object, dataset and prompt digest, model names, configuration, timing, stage-1 attachment, case-status counts, and the stored stage aggregates. The page states that the run file does not contain an API key.
- **Metrics** (`/runs/:runId/metrics`). All seven metric slots, kept in two stages. Stored thresholds, passes, fails, errors, not-scored counts, and derived means are shown only when the store recorded them. A chart appears only when at least two numeric scores exist. A score of zero is plotted as zero. A null score is not plotted.
- **Case Explorer** (`/runs/:runId/cases` and `/cases/:ordinal`). Input, expected output, stored answer, expected tools, tool evidence, case error, and both metric lists for one case. An ordinal that is not in the run is stated.
- **Trace Lab** (`/runs/:runId/traces` and `/traces/:ordinal`). The same stored tool evidence as Case Explorer, plus an attached stage-1 trace. Token counts stay null when null. Truncation shows the stored prefix and `content_sha256`. Unrecorded reasoning is not shown.
- **Failure Analysis** (`/runs/:runId/failures`). Notes for agent failures, judge failures, tool errors, business rejections, missing or unmatched evidence, metric errors, unsuccessful scores, stage-1 attachment, and cases that were not run. Each note names the stored field it comes from.

A missing run shows `run not found` on every run route. Navigation keeps the selected run id.

#### D. Backend and data integrity

The API uses the existing validator and store. `GET /api/health`, `GET /api/runs`, `GET /api/runs/{run_id}`, and `GET /api/runs/{run_id}/cases/{ordinal}` are the only routes. Responses follow `agenteval-run-v1`. A request cannot choose another directory. The API does not initialize Groq, NVIDIA, OpenAI, LangChain, or DeepEval. It does not read `.deepeval/` or `stage1_preserved/`. `evaluations/run_store.py`, `evaluations/eval_persistence.py`, and `evaluations/eval_all.py` were not modified for the dashboard. No database, queue, or deployment service was added.

#### E. Metric and run-state semantics

Stage 1 is Task Completion, Step Efficiency, Plan Quality, and Plan Adherence. Stage 2 is Argument Correctness, Tool Correctness, and Answer Correctness. The stored answer metric keeps the name `Answer Correctness [GEval]`. The stages are not averaged together.

The Metrics page always renders these seven slots.

- A stored numeric score, including `0`, is a completed metric. Success true, success false, and a score with null success stay distinct. The stored threshold, passes, fails, errors, not-scored count, and derived mean are shown only when the aggregate row contains them.
- A verdict whose score is null, and whose error is empty, is labeled `Completed, not scored`. The score cell stays null. It is not plotted as zero, and a derived mean is not invented.
- A completed case that has no verdict for a metric which other cases do have is labeled `Not scored`. That matches the store's `not_scored` count. The missing case is omitted from the stored `scores` list, and the table says so.
- A verdict with a non-empty error string is `Evaluation error`. It is not also counted as an unsuccessful score. A null score on that verdict stays null.
- A metric with no verdict on any case, and no aggregate row, is `Not run`. A case that is `not_run` or `agent_failed` is `Not run` for a metric that has no verdict. A sealed case that stopped before a verdict, `agent_completed` or `judge_failed`, is `Unavailable` for that metric.
- A whole missing stage says `Not run` and says that a missing stage is not a successful evaluation.
- Run status stays `completed`, `partial`, or `failed`. Case status stays `not_run`, `agent_failed`, `agent_completed`, `judge_failed`, or `completed`.

#### F. Verification and testing

These checks were run. No live evaluation was run.

- Four temporary `agenteval-run-v1` fixtures were saved with `save_run` outside `evaluation_runs/`: a completed run, a partial sealed prefix, a failed run, and a partial judge failure with an attached stage-1 trace. `backend/tests/test_dashboard_scenarios.py`: 1 passed. The same API JSON was checked by `frontend/src/domain/check-validated.mjs` for cross-page agreement, shared tool evidence, and the seven-slot labels.
- Frontend domain tests, `npm test`: 10 passed. They cover an empty register, stage separation, a real zero, a null score, a metric error, partial and failed classification, traces, API errors, and the seven-slot Not run / Not scored / Unavailable labels.
- API tests, `backend/tests/test_api.py`: 11 passed.
- Dashboard contract test, `backend/tests/test_dashboard_contract.py`: 1 passed.
- Run-store tests, `evaluations/test_run_store.py`: 14 passed.
- Persistence tests, `evaluations/test_eval_persistence.py`: 20 passed.
- Frontend lint, `npm run lint`: clean.
- Production build, `npm run build`: succeeded.
- Browser checks used the live empty store for `/`, `/runs`, and a missing run on the summary, metrics, case, trace, and failure routes. Populated pages were checked by intercepting fetches in the browser, at 1280 px and 390 px. At 390 px the page did not scroll sideways. The history table scrolled inside a keyboard-reachable region.
- The scenario test compared `evaluation_runs/index.json` before and after and found it unchanged. A second GET of each temporary run left the saved file bytes unchanged.

#### G. Bundle optimization

Recharts had been imported by the overview, so the first production JavaScript file was 718.38 kB. Route pages and the chart module are now loaded when they are used. The integration build reduced the first JavaScript file to 311.37 kB and left Recharts in `ScoreChart` at 375.76 kB. The empty overview does not request that chart file. The closeout rebuild, after the seven-slot labels, measured the first file at 311.90 kB (gzip 97.42 kB) and the chart chunk still at 375.76 kB (gzip 108.03 kB).

#### H. Limitations and outstanding work

1. The production `evaluation_runs/` store is empty.
2. Populated dashboard views were verified with temporary fixtures and browser fetch interception, not a real persisted evaluation run.
3. A real complete 26-case evaluation has not yet been demonstrated.
4. Day 11 improves result visibility, not evaluation-engine reliability.
5. NVIDIA 429 handling, reliable Stage 1 and Stage 2 orchestration, partial-result persistence, and safe retry or resume remain outstanding engineering work.
6. Day 11 does not claim that all seven metrics have successfully run on all 26 cases.

#### I. Day 11 acceptance status

The seven-metric status requirement is met for the Metrics page. All seven slots render. A missing stage or a case that was not run is labeled `Not run`. A sealed case without a verdict is `Unavailable`. A stored score, including zero, stays a completed metric. A null score on a stored verdict is `Completed, not scored`. A completed case missing a verdict that other cases have is `Not scored`. An error string is `Evaluation error`. No score, mean, verdict, or threshold is invented. The regression suites listed above passed after that change.

The Day 5 findings stay open because no metric correction has been implemented. The Day 7 checker does not settle refund policy, and a passing tool-call comparison is not a refund decision. Do not treat the Day 4 scores as proof that the metrics or the original seven goldens are valid. Do not treat the Day 9 offline tests as proof that the live model resists prompt injection.

### Day 12 summary

Observatory can compare two saved runs. The comparison is computed in the browser from the existing read API. It does not make the evaluation engine more reliable, and it does not claim a result from a real saved run. The production store is empty.

#### A. Implementation

`frontend/src/domain/comparison.js` exports `compareRuns(baseline, candidate)`. The page does not reimplement that logic.

- Original-seven cases pair when the ordinal and the input are the same. A different input at the same ordinal stays unpaired.
- Dataset v1 cases pair by `record_id`, including when the ordinals differ.
- A different dataset id, dataset version, schema version, or an unsupported dataset id is incompatible. Those runs are not paired.
- A case present on only one side is a coverage difference. It is not a failure and not a regression.
- A change to input, expected output, or expected tools on a paired case is `definition_changed`. That is not a pass/fail transition. The stored scores stay on the row, and the score movement stays null.
- A threshold change is reported from a configuration difference, or from two stored finite thresholds that differ. A missing verdict, a null stored threshold, or `not_run` does not by itself count as a threshold change.
- Stage 1 and Stage 2 stay in separate lists. They are not averaged, and no combined score is calculated.
- A numeric score movement is shown as movement. It is not labeled an improvement or a regression unless the stored success values make a real pass/fail transition.
- The Compare page is `/compare`. Baseline and candidate come from `GET /api/runs` and `GET /api/runs/{run_id}`. There is no comparison endpoint. `evaluations/run_store.py`, `evaluations/eval_persistence.py`, `evaluations/eval_all.py`, and `agenteval-run-v1` were not changed for this day.

#### B. Validation

These checks were run on the completed frontend. No live evaluation was run.

- `npm test` in `frontend/`: 53 passed, 0 failed. That is 10 readings tests, 33 comparison tests, and 10 Compare view tests.
- `npm run lint`: oxlint passed with no findings.
- `npm run build`: the Vite production build passed. The Compare page is its own chunk.

Browser verification was done during the Compare implementation, before the final read-only inspection. At `http://127.0.0.1:5173/compare`, the empty production store showed the empty-state sentence and Compare was the current nav item. A temporary `window.fetch` mock, held in the page and never written to `evaluation_runs/`, supplied three synthetic runs. Selecting two original-seven runs showed a partial comparison, separate Stage 1 and Stage 2 tables, a null score left as null, a real 1-to-0 failure as newly failing, an unmatched case as coverage, and case and trace links for the selected run ids. The selected baseline was disabled in the candidate selector. Switching the candidate to a dataset v1 run replaced that report with Incompatible and removed the paired regression tables. Switching back restored the partial report. At 390×844 and at 1280×900 the document did not scroll sideways. Wide tables scrolled inside their own regions.

The final Day 12 inspection was read-only. It re-ran `npm test`, `npm run lint`, and `npm run build`, and it did not reopen the browser. Its 53 passing tests, clean lint, and successful build agree with the numbers above. Browser behavior was not reconfirmed in that inspection.

#### C. Limitations and safety

1. `evaluation_runs/index.json` contains an empty run list. No real saved evaluation runs were available for comparison.
2. Comparison has not been validated against real historical production runs. Populated comparison was checked with in-memory fixtures and the earlier browser mock.
3. No live evaluation or model API call was made during Day 12.
4. Partial comparability does not currently use agent or judge temperature, the judge token limit, timeout, retries, the answer formatter, rubric parameters, per-metric `evaluation_model`, `agent_clock_date`, `runner.entrypoint`, or timing. A difference in one of those fields does not, by itself, make the runs partially comparable.
5. `list_runs` can rewrite `index.json` when the index disagrees with the scanned files. That is existing store behavior. The empty index matches the empty directory, and no such rewrite occurred for this closeout. Compare does not create a run record.
6. The Day 11 Observatory implementation and the Day 12 comparison implementation are being committed and pushed in this closeout. Unrelated model, rate-limiter, dataset, and persistence edits stay uncommitted.

### Day 13 summary

The profile implementation and its offline closeout are in the Day 13 section above. Quick stores 6 selected cases, Standard stores 18, and Full stores the same 26 scoring records as plain `--dataset-v1`. A profile run keeps `dataset.case_count` at 26 and adds `profile` only when `--profile` is used. Old records that omit `profile` stay valid. The run-list fields are unchanged.

The closeout ran 180 Python tests, 54 frontend tests, oxlint, and the Vite production build. All passed. No live evaluation or model API call was made. Those offline results do not prove live agent behavior. Observatory does not yet display the profile name, and the register still shows the dataset size of 26.

### Day 14 summary

The reliability closeout is in the Day 14 section above. The status is COMPLETE — VALIDATED — COMMITTED — PUSHED. Commit `9aa08374f60c19462a8df7f04ca062db964df5f5`, message `feat(agenteval): complete day 14 reliability engineering`, contains 11 files. Local `main` and `origin/main` are synchronized, and the working tree was clean after the push. The parent commit is `3512e88`.

The installed OpenAI SDK already honors `Retry-After` and `retry-after-ms`. The project limiter stays at 30 requests per minute with a two-second completion-to-next-start interval, and `max_retries` stays 3. A sealed Stage 1 iterator failure saves a partial run. A Stage 2 metric failure keeps earlier verdicts and stores the failed metric with an explicit error and null score and success values. The targeted offline suites were 102 passed and 0 failed. No live evaluation or model API call was made. Dataset records, profile definitions, and the production run store were not changed.

### Day 15 summary

The closeout is in the Day 15 section above. A read-only preflight returned READY FOR FULL, and no prompt, dataset, threshold, model, retry, or timeout change was made. Full run `199f97a6-18d5-4bfe-8c1e-79c28e23362a` completed 26 cases and 182 Stage 2 verdicts, with 26 traces and 104 Stage 1 verdicts that match the four shared Stage 2 metrics. Six empty Nemotron responses are explicit errors with null scores. DeepEval's case pass rate is 1/26. `legacy-03` passed every metric. The 15-day plan is closed. This summary does not commit or push the Day 15 work.

---

## 15. Carry-Forward Constraints and Unresolved Decisions

Keep these constraints until a later task explicitly changes them.

1. The Day 7 checker is not integrated into `evaluations/eval_all.py`. The live evaluation path still uses the original DeepEval setup.
2. Dataset v1 has no tool-output ground truth. Tool-output equality does not establish business or refund correctness.
3. Extra and duplicate tool calls do not fail. Preserve that behavior unless a future dataset decision explicitly changes it.
4. Exactly-30-day eligibility is **RESOLVED**. A purchase that is 0–30 calendar days old is eligible, and a purchase more than 30 days old is ineligible. The rule is in `DAY6_GROUND_TRUTH_DECISIONS.md`, Section 4.1. The other five Day 6 refund-policy questions remain **OPEN / UNRESOLVED**. Do not invent or assume answers: mixed-item explanations, whether an ineligible calculate is a failure, whether a missing username must come before any tool call, the reply when no item is named, and whether another customer's history lookup is forbidden.
5. Production `get_today_date()` and `issue_refund_ticket` use `date.today()` unless a run calls `use_agent_clock`. `python evaluations/eval_all.py --dataset-v1` sets that clock to `2026-11-04` for the agent loop only. The original seven-golden command does not. Loading the dataset file does not freeze the clock, and `reproducibility.agent_clock_frozen` stays false.
6. Quarantined and unresolved dataset records remain `not_scored`.

---

## 16. Open Issues

These are identified issues, not completed tasks. Days 2 and 3 confirmed the evaluation-validity rows. Day 4 added observations. Day 5 verified several of them and did not close any, because no correction has been implemented. Day 6 added dataset v1 and did not close any of these rows. Day 7 added a deterministic tool checker and did not close any of these rows. Day 8 resolved exactly-30-day eligibility in Section 4.1 of `DAY6_GROUND_TRUTH_DECISIONS.md`. Ages 0–30 are eligible. Day 9 added offline adversarial and failure tests and did not resolve the other five Day 6 policy questions. Day 10 added JSON run storage and did not resolve those questions.

| Issue | State | What inspection established |
|---|---|---|
| Refund policy enforcement | Open for the five remaining policy questions | `decide_refund_ticket` now checks ownership, eligibility, and the proposed catalog total before `issue_refund_ticket` can succeed. The inclusive age rule is Section 4.1. `calculate_right_refund` is still a date-blind price sum and is not authorization. The public ticket tool uses the live calendar date. The five open questions are unchanged: mixed-item explanations, whether an ineligible calculate is a failure, whether a missing username must come before any tool call, the reply when no item is named, and whether another customer's history lookup is forbidden. Day 2 and Day 3 still stand on this point: a finished tool span, by itself, is not evidence that a refund was allowed. |
| Two-stage evaluation and overwritten traced results | Open for the historical two-pass runner | Days 1–4 recorded a runner that judged the four trace metrics twice, on different evidence. The Day 15 runner makes one `evaluate()` call. The four trace verdicts are copied into Stage 1 from that call. The Full artifact's Stage 1 and Stage 2 copies match. Day 3 still stands for what a trace-based Task Completion verdict can see: it judges the rubric against a trace-extracted outcome and does not receive the golden expected answer. |
| Empty-plan false passes | Open | An empty extracted plan scores `1.0` and skips the quality or adherence judge. The agent has no planner. The earlier recorded full run took that branch for both plan metrics (7/7). Day 4 Stage 1 did not. Day 5 confirmed its plan reasons are judge scores of extracted plans, not that fixed sentence. The empty-plan path remains in DeepEval, and the extracted plans were not saved. |
| Missing-trace Step Efficiency false failures | Open | Stage 2 has no `_trace_dict`. The saved reasons say no execution trace was provided. The recorded 0.00 average is that failure, not an efficiency judgment. |
| Missing tool outputs in stage 2 | Open | Second-stage tool calls copy name and arguments only. Argument Correctness, Tool Correctness, and Answer Correctness never see outputs. `format_answer()` runs outside the callback. Nested-span evidence also drops timestamps and status. Day 3 confirmed the graph `ToolMessage`, including an error status, is the record stage 2 ignores. Day 9's `extract_trace_evidence` can read that content and status from a message list. Day 10 stores that evidence on a sealed case. The DeepEval stage-2 `ToolCall` list still copies name and arguments only. |
| Callback tool-error status | Open | `on_tool_error` sets an error, then exit without the exception sets span status to success. Day 3 found that the error string remains and is kept in the serialized trace. Day 9 called the installed callback methods directly: the span error string remained, the span status was `SUCCESS`, and `trace.tools_called` stayed empty. That check did not serialize the trace, and the handler was not attached to the refund agent. The failed call can still appear in the stage 2 tool list. No `on_chain_error` handler is defined. Other tool exceptions can abort the runner. |
| Nemotron / DeepEval interface gaps | Open | The methods these metrics call are implemented, and schema responses match the non-native extraction path. Unset base fields, unset capability flags, no `batch_generate`, no log-probability scoring, and the single `Verdicts` shape rewrite remain. Case 5's live Argument Correctness run returned a parseable two-verdict list. The broader interface gaps were not closed. |
| Date determinism | Open | `get_today_date` and the public `issue_refund_ticket` path use the live calendar date. `decide_refund_ticket` calls `date.today()` unless a test injects a date. Goldens that depend on the 30-day window can change as the date changes. On the saved clock, 2026-11-04, the pen is 32 days old and the backpack is 33, so Case 1's expected $30 and Case 6's expected $45 conflict with the policy. The book is exactly 30 days old and is eligible under Section 4.1. Dataset v1 still records 2026-11-04, sets `agent_clock_frozen` to false, and was not edited. `calculate_right_refund` still does not read dates. |
| Dependency consistency | Open | `requirements.txt` omits DeepEval and pins an editable checkout path. `uv.lock` pins DeepEval 4.3.1. |
| Evaluation reproducibility | Open | Judge cache is disabled in `eval_all.py`. `ChatGroq` rewrites a configured temperature of `0` to `1e-8`. Individual scripts differ from `eval_all.py` in async mode, thresholds, argument matching, and answer rubric. The recorded baseline was not re-run. |
| Standalone script configuration drift | Open | The six individual metric modules do not reproduce the combined runner. Tool Correctness there ignores arguments and uses 0.8. Answer Correctness there uses five steps. Some trace scripts leave `run_async` at DeepEval's default `True`. |
| Argument Correctness explanations | Open | Day 5 verified the failure on saved Case 5. `get_today_date` has no arguments, DeepEval's repr omits `{}`, and the verdict is `no` with reason `No input parameter provided`. The summary does not name the tool. Cases 1, 2, and 6 fit the same score pattern. Their verdict lists were not saved. Not fixed. |
| Tool selection evidence | Open | Day 5 verified that the "no available tools" sentence is a fixed fallback, not a selection judgment. A matched tool name with different arguments is described as missing. `available_tools` is still unset. Not fixed. |

---

## 17. Final Acceptance Criteria

From Section 17 of the project details. Days 2 and 3 document the metrics and the trace. Day 4 records one inspected baseline. Day 5 records why that baseline is not yet a validity ranking. Day 6 records a versioned dataset. Day 7 records a deterministic tool checker that `eval_all.py` does not call, and that does not score tool-output use or refund business outcomes. Day 15 records the inspected Full run `199f97a6-18d5-4bfe-8c1e-79c28e23362a`. The unchecked boxes stay open because the owner has not yet recorded an independent explanation of the whole system, and the open policy questions are not settled. The Full results are genuine saved verdicts. They are not a claim that every acceptance box below is met.

### Understanding

- [ ] The owner can explain the agent architecture.
- [ ] The owner understands all seven original metrics.
- [ ] The owner understands trace collection.
- [ ] The owner can distinguish deterministic checks from LLM-based evaluation.
- [ ] The owner can independently execute and interpret evaluation runs.

### Evaluation quality

- [ ] Dataset coverage is meaningful and documented.
- [ ] Tool arguments and execution order are validated.
- [ ] Missing and unnecessary calls are detected.
- [ ] Evaluator mutations are detected.
- [ ] Adversarial and failure cases are tested.
- [ ] Incomplete evidence cannot silently produce a misleading success.

### Platform

- [ ] Individual evaluation cases are inspectable.
- [ ] Traces are inspectable.
- [ ] Failures can be diagnosed.
- [x] Evaluation runs can be compared.
- [x] Regressions can be identified.
- [ ] Results are stored with enough metadata to reproduce a run meaningfully.

Comparison and regression detection are checked because `compareRuns` and the Compare page pair saved runs and classify a genuine pass/fail transition as newly failing or newly passing. The production store is empty, so this is not a comparison of a real historical run. The Day 12 summary lists the execution fields that do not affect partial comparability.

### Engineering quality

- [ ] Automated tests cover important behavior.
- [ ] Failure paths are tested.
- [ ] Setup is reproducible.
- [ ] Documentation is accurate.
- [ ] Known limitations are stated.
- [x] Final evaluation results are genuine and independently inspected.

The checked result is Full run `199f97a6-18d5-4bfe-8c1e-79c28e23362a`. The audit read the saved JSON and the terminal record. It did not rerun the evaluation. Six judge slots in that file are explicit errors with null scores. The other verdicts are numeric scores. This check does not close the open policy questions or the other unchecked boxes.

The portfolio bar in Section 15 of `AGENTEVALS_PROJECT_DETAILS.md` also asks for a clear problem, a comprehensible architecture, reproducible setup, meaningful tests, a versioned dataset, a validated methodology, both deterministic and LLM evaluation, trace inspection, run comparison, actual experimental results, honest limitations, observability, a usable dashboard, clear documentation, and a short demonstration if practical. No fabricated benchmarks.

---

## 18. How to update this log

- Mark a day complete only after its deliverable exists and, for any evaluation, after the owner has inspected the run.
- Record commands and scores only after they are run. The earlier recorded baseline in Section 4 stays in place. The inspected Day 4 baseline is recorded separately because Stage 2 was recovered from saved traces and is not one uninterrupted seven-metric file.
- Leave an open issue open until the change and the check are both recorded.
- Keep `Planned`, `Existing`, `Inspected`, and `Independently verified` distinct.
- Do not add a development day or a feature that is not in `AGENTEVALS_PROJECT_DETAILS.md`.
