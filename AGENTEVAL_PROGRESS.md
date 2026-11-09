# AgentEval — Project Progress

Tracking log for AgentEval. The scope, roadmap, and acceptance criteria come from `AGENTEVALS_PROJECT_DETAILS.md`. Days 1 through 8 record work the owner inspected. Day 9 records offline adversarial and failure tests that were implemented and run in this checkout. The owner approved those tasks. Live Day 9 scenarios were not run and have not been independently inspected. Day 10 records the JSON run store and its integration into the existing runner. No live evaluation was run for Day 10. Later days stay unchecked until that work is done and, where it involves evaluation, inspected by the project owner.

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

## 2. 14-Day Roadmap

The 14 days are a development target, not a hard deadline. The schedule can extend when quality, learning, or evaluation correctness needs more time. The details file also allows contingency time, initially up to three extra days, and more if validity, reliability, testing, or understanding requires it. Those extra days are not additional features.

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
- [ ] **Day 11 — Evaluation Dashboard** — Not started
- [ ] **Day 12 — Run Comparison and Regression Detection** — Not started
- [ ] **Day 13 — Engineering Quality and Reproducibility** — Not started
- [ ] **Day 14 — Final Evaluation, Documentation and Demo** — Not started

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

- **Status:** Not started
- **Objective:** Make results understandable through the interface.
- **Planned work:** Improve the existing interface. Add a metric overview, individual case inspection, expected versus actual behavior, trace information, and failure explanations. Keep the design focused and professional.
- **Deliverable:** A functional evaluation dashboard.
- **Scope note:** Inspect the existing interface before extending or replacing it. Do not rewrite a frontend unless the current one makes the required views impractical. Day 1 did not find a Streamlit application in this repository.

### Day 12 — Run Comparison and Regression Detection

- **Status:** Not started
- **Objective:** Compare agent versions and identify regressions.
- **Planned work:** Compare evaluation runs. Display metric changes. Detect newly failing cases and cases that now pass. Highlight regressions. Inspect case-level differences.
- **Deliverable:** Run comparison and regression analysis.
- **Scope note:** Planned comparisons are baseline, dataset coverage, tool correctness, adversarial robustness, agent improvements on a fixed dataset, and regression testing. Judge scores can vary. A small score change is not automatically an improvement.

### Day 13 — Engineering Quality and Reproducibility

- **Status:** Not started
- **Objective:** Bring the implementation to a strong engineering standard.
- **Planned work:** Unit and integration tests. Failure-path testing. Error handling. Configuration validation. Dependency review. Logging and trace review. Reproducible setup. A CI workflow where the test workflow justifies it.
- **Deliverable:** A tested and reproducible project.

### Day 14 — Final Evaluation, Documentation and Demo

- **Status:** Not started
- **Objective:** Validate the completed platform independently.
- **Planned work:** Run the complete evaluation suite. Inspect the relevant cases. Verify controlled evaluator mutations. Review regression results. Record genuine experimental findings. Document architecture, methodology, and known limitations. Prepare a concise demonstration.
- **Deliverable:** The completed AgentEval platform and a final engineering report.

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

- **Overall status:** Day 10 complete
- **Completed days:** 10/14
- **Current phase:** Evaluation runs can be stored as validated JSON. The default runner still evaluates the original seven goldens on the system date. `python evaluations/eval_all.py --dataset-v1` selects the 26 scoring records, leaves the seven goldens unchanged, and sets the agent clock to the dataset reference date `2026-11-04`. That command has not been live-run. Live prompt injection was not run. The Day 7 checker and the five open Day 6 policy questions are unchanged.
- **Next planned day:** Day 11 — Evaluation Dashboard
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

Implemented work is the run store, the runner integration, and the interrupted-iterator correction. Tested work is the offline suite below. No live evaluation was run, and no live score is claimed.

1. **Persistence architecture.** `evaluations/run_store.py` is independent of the refund agent, DeepEval, and model clients. `evaluations/eval_persistence.py` builds one record from answers, tool evidence, stage-1 bytes, and stage-2 verdicts the runner already collected. `evaluations/eval_all.py` calls it. The store root is `evaluation_runs/` at the repository root. That directory is gitignored. The schema and tests stay tracked.
2. **Schema and validation.** The schema version is `agenteval-run-v1`. A run has exactly seven cases for dataset id `original-seven-goldens`. `dataset_v1_used` is false and `prompt.version` is null. The prompt is stored only as a SHA-256. Case statuses are `not_run`, `agent_failed`, `agent_completed`, `judge_failed`, and `completed`. Run statuses are `completed`, `partial`, and `failed`. Sealed cases must form a prefix. Stage-1 and stage-2 metric names, thresholds, ordinals, and timestamps are checked. Bools are rejected where an integer is required. `reasoning_content` is rejected anywhere in the record. `validate_run` recomputes aggregates and rejects a mismatch.
3. **Atomic files and the index.** A run is written to `name.json.tmp`, flushed, fsynced, and then `os.replace`d into `name.json`. The index is rewritten after the run file. A missing, corrupt, or stale index is rebuilt by scanning run files. A corrupt index is renamed `index.corrupt-<utc-timestamp>.json`. An existing run id is refused. `*.json.tmp` files are not treated as runs.
4. **Stage 1 and Stage 2.** Stage-1 association reads the bytes of `.deepeval/.latest_run_full.json` and binds them by ordered inputs, the four trace-metric names, and a time window of two seconds around the run. Tool-name mismatch is recorded as `differ` and still attaches. Stage-2 verdicts are copied from `EvaluationResult` and are not recomputed. The two stages stay in separate lists. Aggregates do not average them together, and a missing score stays null.
5. **Partial runs and failures.** A case is sealed only after both `agent.invoke` and `customer_answer` return. `extract_trace_evidence` then keeps the tool name, arguments, content, and status on that sealed case. An agent exception marks that case `agent_failed`, leaves later cases `not_run`, and skips the judge. A judge exception keeps sealed answers, tool evidence, and any attached stage 1, and leaves stage 2 empty. If saving fails, the runner prints `Evaluation run was not saved` and does not describe the run as saved. When an agent or judge error and a save error both exist, the save error is raised with the original error as its cause.
6. **Interrupted generator.** `dataset.evals_iterator()` writes the stage-1 file only after its own yield loop, in `wrap_up_test_run`. The runner keeps that generator in `goldens`. A `break` leaves it suspended, so Python does not run the write. The runner closes a suspended generator before it reads the file. Closure does not run the write. A completed iterator can still attach the export. An interrupted full run that finds a file stores `rejected` with reason `iterator_not_finalized` and the SHA-256 of those bytes, and does not copy that file's scores. `--remaining-only` does not read a stage-1 file and stores `not_applicable`.
7. **Offline coverage.** Before the Day 10 commit, all 124 tests passed and no suite failed: `evaluations/test_eval_persistence.py` 20, `evaluations/test_run_store.py` 13, `evaluations/test_trace_evidence.py` 16, `evaluations/test_graph_failures.py` 6, `evaluations/test_tool_evaluation.py` 18, `evaluations/test_dataset_v1.py` 10, `agent/test_ticket.py` 15, `agent/test_ticket_outcome.py` 17, and `agent/test_eligibility.py` 9. The project interpreter was `.venv\Scripts\python.exe`. No refund agent, model API, or live evaluation was run.
8. **Accepted limitation.** A full run that has sealed at least one case, and whose stage-1 iterator did not leave an export file, is not saved. The schema requires a real SHA-256 before a sealed full run can reject stage 1. The runner does not invent that hash. Sealed answers remain only in memory, and the runner reports that the run was not saved. A pre-existing export is hashed and rejected instead, so those answers can be saved without attaching the other run's scores.

### Dataset v1 scoring runner

This runner was added after the Day 10 storage commit. No live evaluation was run.

1. **Selection.** `python evaluations/eval_all.py --dataset-v1` loads the 26 records whose `scoring_status` is `scored`. `legacy-01` and `legacy-06` stay quarantined. `legacy-02` stays unresolved. The default command, without that flag, still walks the original seven goldens in `evaluations/dataset.py`. Those goldens were not edited.
2. **Identity.** A dataset v1 run stores dataset id and version `agenteval-dataset-v1`, `dataset_v1_used` true, reference date `2026-11-04`, and 26 cases. Its `agent_clock_date` is that same reference date. An original-seven run stores id `original-seven-goldens`, version null, `dataset_v1_used` false, reference date null, and `record_id` null. Its `agent_clock_date` remains the system date. Each v1 case stores its record id.
3. **Ground truth.** The expected output is the record's established decision, ticket, refund amount, must-state lines, and must-not-state lines. Unresolved answer criteria and the open policy questions are not copied into that text. Expected tools are the required calls, in their recorded order. The Day 7 checker is still not called by the runner. Tool Correctness stays the existing DeepEval metric, with `should_exact_match` and `should_consider_ordering` left at their original false defaults.
4. **Reference date.** Dataset v1 agent runs call `use_agent_clock(2026-11-04)` around the agent loop. `get_today_date()` and `issue_refund_ticket` both read that clock, so the notebook purchased `2026-10-06` is 29 days old during the run. The original seven-golden command does not enter that block, and production calls stay on `date.today()`. The dataset file still records `agent_clock_frozen` false. The system clock is not changed.
5. **Sequential calls.** Every metric is constructed with `async_mode=False` and locked again before the run. `AsyncConfig(run_async=False)` selects DeepEval's synchronous `execute_test_cases` and `execute_agentic_test_cases_from_loop`. `aevaluate` is not called. `LLMCallGate` directly wraps `agent.invoke` and the one `evaluate()` call. It does not wrap `format_answer`, and it does not wrap each Stage 1 or Stage 2 metric call. Those stay one at a time because the formatter runs only after `agent.invoke` returns, the synchronous iterator measures Stage 1 after that case returns, and `execute_test_cases` measures Stage 2 one metric at a time. The gate alone does not protect every model call. Client retries stay inside the one call that is already running.
6. **Same stage-1 limitation.** A partial `--dataset-v1` run that seals a case and finds no stage-1 export is not saved, and no hash is invented. A finished seven-case stage-1 export is rejected against a 26-case run with reason `count_mismatch`, and its scores are not attached.

The Day 5 findings stay open because no metric correction has been implemented. The Day 7 checker does not settle refund policy, and a passing tool-call comparison is not a refund decision. Do not treat the Day 4 scores as proof that the metrics or the original seven goldens are valid. Do not treat the Day 9 offline tests as proof that the live model resists prompt injection.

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
| Two-stage evaluation and overwritten traced results | Open | Default `eval_all.py` runs Task Completion, Step Efficiency, Plan Quality, and Plan Adherence twice, on different evidence. `evaluate()` resets the run. The persisted report is the untraced stage. Day 3 confirmed stage 1 Task Completion judges the rubric against a trace-extracted outcome and does not receive the golden expected answer. |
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

From Section 17 of the project details. Days 2 and 3 document the metrics and the trace. Day 4 records one inspected baseline. Day 5 records why that baseline is not yet a validity ranking. Day 6 records a versioned dataset that the live runners do not yet use. Day 7 records a deterministic tool checker that `eval_all.py` does not call, and that does not score tool-output use or refund business outcomes. These boxes stay open because the owner has not yet recorded an independent explanation of the whole system, and the open policy questions are not settled.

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
- [ ] Evaluation runs can be compared.
- [ ] Regressions can be identified.
- [ ] Results are stored with enough metadata to reproduce a run meaningfully.

### Engineering quality

- [ ] Automated tests cover important behavior.
- [ ] Failure paths are tested.
- [ ] Setup is reproducible.
- [ ] Documentation is accurate.
- [ ] Known limitations are stated.
- [ ] Final evaluation results are genuine and independently inspected.

The portfolio bar in Section 15 of `AGENTEVALS_PROJECT_DETAILS.md` also asks for a clear problem, a comprehensible architecture, reproducible setup, meaningful tests, a versioned dataset, a validated methodology, both deterministic and LLM evaluation, trace inspection, run comparison, actual experimental results, honest limitations, observability, a usable dashboard, clear documentation, and a short demonstration if practical. No fabricated benchmarks.

---

## 18. How to update this log

- Mark a day complete only after its deliverable exists and, for any evaluation, after the owner has inspected the run.
- Record commands and scores only after they are run. The earlier recorded baseline in Section 4 stays in place. The inspected Day 4 baseline is recorded separately because Stage 2 was recovered from saved traces and is not one uninterrupted seven-metric file.
- Leave an open issue open until the change and the check are both recorded.
- Keep `Planned`, `Existing`, `Inspected`, and `Independently verified` distinct.
- Do not add a development day or a feature that is not in `AGENTEVALS_PROJECT_DETAILS.md`.
