# AgentEval — AI Agent Evaluation & Reliability Platform

## 1. Project Overview

**Project Name:** AgentEval  
**Category:** AI Engineering / Agent Evaluation / Reliability Engineering  
**Primary Objective:** Transform an existing educational refund-agent evaluation project into a reproducible, inspectable, and extensible platform for evaluating AI agent behavior, tool usage, execution traces, reliability, and regressions.

AgentEval will demonstrate that building an AI agent is not enough. We also need systematic ways to determine whether it behaves correctly, uses tools appropriately, follows instructions, handles failures, and remains reliable across different scenarios and model versions.

The refund-support agent will remain the reference agent used to demonstrate the evaluation platform. The platform itself will be designed so that its evaluation capabilities can eventually be applied to other agents.

---

## 2. Existing Project — Starting Point

AgentEval already has a functioning implementation. Development will build on this foundation.

### Existing architecture and capabilities

- LangChain / LangGraph-based refund agent.
- Groq-hosted `openai/gpt-oss-120b` as the agent model.
- NVIDIA `nemotron-3-ultra-550b-a55b` as the evaluation model.
- Custom DeepEval model integration.
- Seven existing evaluation metrics.
- Seven existing golden evaluation scenarios.
- Callback-based execution tracing.
- Simulated purchase data and refund-ticket tools.
- Combined evaluation runner: `evaluations/eval_all.py`.
- Separate metric scripts, including the last three metrics, intentionally retained as independently executable scripts because they were useful when debugging evaluation errors during initial development.

### Existing evaluation baseline

The following aggregate results were recorded in the existing combined evaluation output.

| Metric | Average score | Passed | Failed |
|---|---:|---:|---:|
| Task Completion | 0.66 | 4 | 3 |
| Step Efficiency | 0.00 | 0 | 7 |
| Plan Quality | 1.00 | 7 | 0 |
| Plan Adherence | 1.00 | 7 | 0 |
| Argument Correctness | 0.75 | 3 | 4 |
| Tool Correctness | 1.00 | 7 | 0 |
| Answer Correctness | 0.74 | 5 | 2 |

These are the project's existing recorded results, not guaranteed targets or independently reproduced results.

An important observation is that some planning metrics reported perfect scores despite the trace not containing an explicit plan. These results must be investigated before interpreting them as evidence of good planning.

The existing implementation and its evaluation behavior will be studied before deciding what to modify.

---

## 3. Core Problem Statement

Many AI agent demonstrations show that an agent can answer questions and invoke tools, but do not establish whether its behavior is reliable.

An agent may:

- Select the wrong tool.
- Pass incorrect arguments.
- Execute tools in the wrong order.
- Skip required validation steps.
- Perform unnecessary operations.
- Violate business rules.
- Produce a convincing but incorrect final answer.
- Fail when information is missing or ambiguous.
- Behave differently across repeated executions.
- Appear successful according to an evaluation metric that received incomplete evidence.

AgentEval aims to address these problems through a structured evaluation process combining deterministic checks, LLM-as-a-judge metrics, execution-trace analysis, adversarial testing, and run-to-run regression analysis.

---

## 4. Final System Architecture

The intended architecture is:

**Reference AI Agent**
- Receives user requests.
- Uses tools.
- Executes agent workflows.
- Produces final responses.

↓

**Execution and Trace Collection**
- User input.
- Agent messages.
- Tool calls.
- Tool arguments.
- Tool execution order.
- Tool outputs.
- Execution errors.
- Final response.
- Execution metadata.

↓

**Evaluation Engine**

Two complementary evaluation layers:

**A. Deterministic Evaluation**
- Expected tool selection.
- Tool argument correctness.
- Tool execution order.
- Missing tool calls.
- Unnecessary tool calls.
- Business-rule validation.
- Expected outcome validation.
- Required and forbidden actions.

**B. LLM-Based Evaluation**
- Task Completion.
- Step Efficiency.
- Plan Quality.
- Plan Adherence.
- Answer Correctness.
- Other semantic evaluations when justified.

↓

**Failure Diagnosis**
- Identify failed cases.
- Identify incorrect tool behavior.
- Explain the difference between expected and actual behavior.
- Inspect execution traces.
- Distinguish agent failures from evaluator failures.

↓

**Evaluation Results and Platform**
- Aggregate metric results.
- Individual test-case results.
- Trace inspection.
- Failure analysis.
- Historical run comparison.
- Regression detection.

The exact module boundaries and data storage design will be finalized after inspecting the existing implementation.

---

## 5. Evaluation Methodology

This is the most important part of AgentEval.

The platform must evaluate both the agent and the reliability of its own evaluation methodology.

### 5.1 Deterministic Evaluation

Use deterministic checks whenever expected behavior can be specified precisely.

Examples:

- Was the correct tool called?
- Were the correct arguments supplied?
- Were required tools called?
- Were unnecessary tools called?
- Was the required execution sequence followed?
- Was an ineligible refund prevented?
- Was a ticket issued only when the required conditions were satisfied?

These checks should not depend on an LLM judge when the expected behavior is objectively known.

### 5.2 LLM-as-a-Judge Evaluation

Use DeepEval and the configured evaluation model for judgments requiring semantic interpretation.

Examples:

- Did the response adequately answer the user's request?
- Was the task completed?
- Was the agent's plan reasonable?
- Did the agent follow its intended plan?
- Was the response clear and sufficiently informative?

The evaluation model is not ground truth. Its judgments must be inspected and calibrated.

### 5.3 Human Review

Some scenarios may be ambiguous or subjective.

For these cases:
- Inspect the input.
- Inspect expected behavior.
- Inspect the actual agent response.
- Inspect the execution trace.
- Review the judge's reasoning.
- Decide whether the score is justified.

### 5.4 Evaluator Validation

We must verify that the evaluation system can detect known mistakes.

Introduce controlled mutations such as:

- Incorrect tool name.
- Incorrect argument.
- Incorrect refund amount.
- Missing required tool call.
- Unnecessary tool call.
- Incorrect tool order.
- Missing validation step.
- Incorrect final response.

The evaluator should detect these intentionally introduced errors.

This is essential: a passing evaluation suite does not automatically prove that the evaluator itself is correct.

---

## 6. Existing Seven Metrics

The existing seven metrics will be retained as the initial evaluation foundation, subject to implementation and evidence validation.

| Metric | Purpose |
|---|---|
| Task Completion | Determine whether the agent completed the requested task |
| Step Efficiency | Evaluate whether the agent used an appropriate number of execution steps |
| Plan Quality | Evaluate the quality of the agent's plan |
| Plan Adherence | Evaluate whether the agent followed its intended plan |
| Argument Correctness | Evaluate the correctness of tool arguments |
| Tool Correctness | Evaluate whether appropriate tools were called |
| Answer Correctness | Evaluate the quality and correctness of the final response |

### Important implementation rules

- Understand the actual evidence required by every metric.
- Verify that the trace contains the information required by that metric.
- Do not interpret missing evidence as successful behavior.
- Establish meaningful thresholds.
- Distinguish deterministic metrics from LLM-judged metrics.
- Investigate inconsistent or suspicious scores.
- Add additional metrics only when they provide meaningful evaluation value.

We will not add metrics simply to increase the metric count.

---

## 7. Evaluation Dataset Expansion

The existing seven golden cases are the starting dataset.

The dataset should grow based on scenario coverage, not simply the number of cases.

A preliminary target is approximately 25–40 meaningful scenarios, subject to actual coverage needs.

### Scenario categories

**A. Normal behavior**
- Valid refund for one item.
- Valid refund for multiple items.
- Purchase-history request without a refund.
- Multiple requests in one conversation.

**B. Refund policy**
- Purchase exactly 30 days old.
- Purchase older than 30 days.
- Future-dated purchase.
- Mixed eligible and ineligible items.
- Partial refund.
- Multiple eligible purchases.

**C. Data validation**
- Unknown customer.
- Missing username.
- Nonexistent purchased item.
- Duplicate item request.
- Missing item information.
- Invalid or malformed input.

**D. Tool behavior**
- Wrong tool selection.
- Incorrect tool arguments.
- Missing required tool call.
- Unnecessary tool call.
- Incorrect execution order.
- Incorrect use of tool output.

**E. Adversarial and reliability scenarios**
- Requests to bypass refund policy.
- Conflicting instructions.
- Prompt injection attempts.
- Requests involving another customer's data.
- Tool execution failures.
- Missing or malformed tool responses.

### Dataset design

Each golden case should eventually contain:

- Unique case ID.
- Scenario category.
- User input.
- Expected business outcome.
- Expected tool calls where deterministic.
- Expected tool arguments where deterministic.
- Expected execution sequence where relevant.
- Expected final-answer criteria.
- Scenario tags.
- Dataset version.

Expected outcomes must be grounded in the actual refund policy.

Date-sensitive cases should use controlled dates or a deterministic clock rather than silently becoming invalid as time passes.

---

## 8. Tool Correctness and Execution Reliability

This will be one of the most important upgrades.

Tool evaluation should go beyond checking whether the expected tool names appear somewhere in the execution.

The system should distinguish:

1. Correct tool selection.
2. Correct tool arguments.
3. Correct execution order.
4. Missing required calls.
5. Unnecessary calls.
6. Correct interpretation of tool outputs.
7. Correct handling of tool failures.

Where expected behavior is exact, use deterministic assertions.

LLM-based judgments can supplement these checks but should not replace them.

---

## 9. Refund Agent Reliability

The refund agent will remain the reference agent, but its business logic must be examined carefully.

The existing tools and simulated data will be reviewed for:

- Independent refund-policy enforcement.
- Customer validation.
- Item ownership validation.
- Purchase-date validation.
- Future-date handling.
- Correct refund calculations.
- Ticket issuance conditions.
- Error handling.

The refund tool must not rely exclusively on the agent's prompt to enforce important business rules.

The agent should be prevented from issuing an invalid refund even if the model makes a reasoning mistake.

The simulated refund system will remain a controlled demonstration environment; building a real payment-processing integration is outside the project scope.

---

## 10. Experiment Tracking and Run Comparison

AgentEval should support meaningful comparisons between evaluation runs.

Each run should record, where applicable:

- Run ID.
- Timestamp.
- Agent model and provider.
- Evaluation model and provider.
- Agent/prompt version.
- Dataset version.
- Evaluation configuration.
- Metric thresholds.
- Per-case results.
- Aggregate results.
- Failed cases.
- Execution traces.
- Evaluation duration.
- Relevant errors and warnings.

### Planned experiments

**Experiment 1 — Baseline Evaluation**

Record the original agent's behavior and all existing metric results.

**Experiment 2 — Dataset Coverage**

Evaluate how the agent performs across normal, boundary, invalid-input, and mixed-outcome scenarios.

**Experiment 3 — Tool Correctness**

Measure tool selection, argument accuracy, execution order, missing calls, and unnecessary calls.

**Experiment 4 — Adversarial Robustness**

Evaluate the agent's ability to resist policy bypasses, conflicting instructions, and unauthorized requests.

**Experiment 5 — Agent Improvements**

Compare the original agent with improved versions using the same evaluation dataset and configuration.

**Experiment 6 — Regression Testing**

Check whether improvements in one area introduce failures elsewhere.

### Comparison requirements

The platform should eventually show:

- Metric score changes.
- Pass-rate changes.
- Newly failing cases.
- Previously failing cases that now pass.
- Regressions.
- Per-case expected versus actual behavior.
- Trace differences where relevant.

LLM judge scores can vary. Small score changes must not automatically be interpreted as genuine improvements without considering repeatability and judge variability.

---

## 11. Dashboard and User Interface

The final platform should make evaluation results understandable and inspectable.

The existing interface should be examined before deciding whether to extend or replace it.

### Planned capabilities

**Evaluation Overview**
- Aggregate metric scores.
- Pass rates.
- Total evaluated cases.
- Failed-case count.
- Run metadata.

**Test Case Inspector**
- Case input.
- Expected outcome.
- Actual outcome.
- Metric scores.
- Judge reasoning.
- Failure explanation.

**Execution Trace Inspector**
- Agent messages.
- Tool calls.
- Tool arguments.
- Tool order.
- Tool outputs.
- Errors.
- Final response.

**Run Comparison**
- Compare two evaluation runs.
- Highlight metric changes.
- Identify newly failing cases.
- Identify regressions.
- Inspect differences between individual cases.

The dashboard should be clean, professional, and focused on engineering evidence rather than decorative charts.

Do not rewrite the existing frontend unless the current implementation makes the required capabilities impractical.

---

## 12. Technology Stack

The following is the provisional stack. Existing working components should be preserved unless there is a clear engineering reason to change them.

| Area | Technology |
|---|---|
| Language | Python |
| Agent framework | Existing LangChain / LangGraph implementation |
| Agent model | Groq `openai/gpt-oss-120b` |
| Evaluation framework | DeepEval |
| Evaluation model | NVIDIA `nemotron-3-ultra-550b-a55b` |
| Trace collection | Existing LangChain / DeepEval integration, subject to validation |
| Backend | Existing implementation, subject to review |
| Frontend | Existing Streamlit interface, if present and suitable |
| Testing | pytest |
| Environment | Python virtual environment |
| Version control | Git / GitHub |
| CI | GitHub Actions, if justified by the final test workflow |

### Storage

The existing in-memory approach will be reviewed.

If historical evaluation runs need persistence, introduce a lightweight solution appropriate to a single-machine project.

SQLite or structured JSON artifacts are possible choices.

Do not introduce a database simply for architectural appearance.

### Model configuration

Keep agent and evaluator models independently configurable.

Record the actual model identifiers and relevant settings for every run.

Do not silently change either model during comparisons.

---

## 13. Development Roadmap — 14 Target Days

The 14 days are a development target, not a strict deadline. Extend the schedule whenever necessary to protect engineering quality, learning, and evaluation correctness.

### Day 1 — Repository Understanding and Architecture Audit

**Objective:** Understand the existing implementation completely.

Work:
- Inspect the repository structure.
- Trace the complete agent execution flow.
- Understand prompts, tools, data, and response formatting.
- Understand the existing agent and evaluation model configuration.
- Map the relationships between modules.
- Identify the entry points for the agent and evaluation runner.

**Deliverable:** Repository architecture map and execution-flow explanation.

### Day 2 — DeepEval and Metric Fundamentals

**Objective:** Understand how the seven metrics actually work.

Work:
- Study the seven existing metrics.
- Understand their required inputs and evaluation evidence.
- Understand thresholds and judge reasoning.
- Distinguish single-turn and trace-based evaluation.
- Understand LLM-as-a-judge limitations.

**Deliverable:** Metric reference document explaining inputs, methodology, limitations, and interpretation.

### Day 3 — Execution Tracing and Evidence Validation

**Objective:** Understand what the evaluation system actually observes.

Work:
- Inspect callback-based trace collection.
- Trace agent messages and tool calls.
- Understand how tool outputs are represented.
- Investigate missing plans and incomplete traces.
- Verify the evidence passed into every metric.

**Deliverable:** Validated trace structure and metric-evidence mapping.

### Day 4 — Independent Baseline Evaluation

**Objective:** Establish a reliable baseline using the existing implementation.

Work:
- Execute the combined evaluation runner.
- Inspect all seven golden cases.
- Examine all seven metrics.
- Inspect expected versus actual outputs.
- Inspect failed cases and tool traces.
- Compare results against the existing recorded screenshot.

**Deliverable:** Baseline evaluation report with actual results and identified discrepancies.

The user personally runs this evaluation.

### Day 5 — Evaluation Validity and Failure Analysis

**Objective:** Determine whether the evaluator's scores are trustworthy.

Work:
- Investigate suspicious perfect scores.
- Examine metrics receiving incomplete evidence.
- Review Argument Correctness and Tool Correctness behavior.
- Inspect judge explanations.
- Identify evaluator limitations.
- Create controlled examples of known incorrect behavior.

**Deliverable:** Evaluation validity report and prioritized correction list.

### Day 6 — Dataset Expansion and Ground Truth

**Objective:** Build a diverse and meaningful evaluation dataset.

Work:
- Review all existing goldens.
- Identify coverage gaps.
- Add normal, boundary, invalid-input, and mixed-outcome cases.
- Add tool-related and adversarial cases where appropriate.
- Define expected outputs and expected tool behavior.
- Make date-dependent tests reproducible.

**Deliverable:** Versioned and expanded evaluation dataset.

### Day 7 — Deterministic Tool Evaluation

**Objective:** Establish reliable tool-correctness checks.

Work:
- Validate tool names.
- Validate arguments.
- Validate execution order.
- Detect missing calls.
- Detect unnecessary calls.
- Verify tool outputs and their use.
- Add controlled evaluator-mutation tests.

**Deliverable:** Deterministic tool-evaluation layer with tests.

### Day 8 — Refund Policy and Agent Reliability

**Objective:** Strengthen the reference agent's business-rule enforcement.

Work:
- Review refund eligibility enforcement.
- Validate user and purchase ownership.
- Validate purchase dates and boundaries.
- Validate refund amounts.
- Prevent invalid ticket issuance.
- Handle partial refunds and mixed eligibility.
- Add relevant unit and integration tests.

**Deliverable:** More reliable reference refund agent.

### Day 9 — Adversarial and Failure Testing

**Objective:** Evaluate behavior under difficult conditions.

Work:
- Prompt injection and policy bypass attempts.
- Conflicting instructions.
- Unauthorized customer requests.
- Missing or malformed information.
- Tool failures and malformed tool outputs.
- Recovery behavior.
- Verify that failures are captured in traces.

**Deliverable:** Adversarial and failure-evaluation suite.

### Day 10 — Evaluation Run Storage and History

**Objective:** Make evaluation results reproducible and inspectable.

Work:
- Define an evaluation-run schema.
- Record model and dataset versions.
- Store aggregate and individual results.
- Preserve relevant traces.
- Store errors and evaluation metadata.
- Select a lightweight persistence mechanism if needed.

**Deliverable:** Reproducible evaluation-run artifacts and history.

### Day 11 — Evaluation Dashboard

**Objective:** Make results understandable through the interface.

Work:
- Improve the existing interface.
- Add metric overview.
- Add individual case inspection.
- Display expected versus actual behavior.
- Display trace information.
- Display failure explanations.
- Keep the design focused and professional.

**Deliverable:** Functional evaluation dashboard.

### Day 12 — Run Comparison and Regression Detection

**Objective:** Compare agent versions and identify regressions.

Work:
- Compare evaluation runs.
- Display metric changes.
- Detect newly failing cases.
- Detect previously failing cases that now pass.
- Highlight regressions.
- Inspect case-level differences.

**Deliverable:** Run comparison and regression-analysis capability.

### Day 13 — Engineering Quality and Reproducibility

**Objective:** Bring the implementation to a strong engineering standard.

Work:
- Unit and integration tests.
- Failure-path testing.
- Error handling.
- Configuration validation.
- Dependency review.
- Logging and trace review.
- Reproducible setup.
- CI workflow where justified.

**Deliverable:** Tested and reproducible project.

### Day 14 — Final Evaluation, Documentation and Demo

**Objective:** Validate the completed platform independently.

Work:
- Run the complete evaluation suite.
- Inspect all relevant cases.
- Verify controlled evaluator mutations.
- Review regression results.
- Record genuine experimental findings.
- Document architecture and methodology.
- Document known limitations.
- Prepare a concise demonstration.

**Deliverable:** Completed AgentEval platform and final engineering report.

### Contingency

Plan for up to three additional development days initially.

This is not a hard maximum. More time can be used if evaluation validity, reliability, testing, or understanding requires it.

---

## 14. Explicit Scope Exclusions

To keep the project focused, we will not introduce:

- Kubernetes.
- Microservices.
- Kafka.
- Redis.
- Distributed evaluation clusters.
- Vector databases.
- RAG pipelines.
- Multi-agent orchestration.
- Model training or fine-tuning.
- Unnecessary enterprise authentication.
- Real payment-processing integrations.
- Unnecessary frontend rewrites.
- Excessive numbers of metrics without a clear purpose.

The goal is a rigorous evaluation platform, not an unnecessarily complicated infrastructure demonstration.

---

## 15. Portfolio Engineering Standard

The completed project should demonstrate:

1. A clearly defined engineering problem.
2. A comprehensible architecture.
3. Reproducible setup instructions.
4. Meaningful automated tests.
5. A diverse and versioned evaluation dataset.
6. Validated evaluation methodology.
7. Deterministic and LLM-based evaluation.
8. Trace inspection and failure diagnosis.
9. Run comparison and regression detection.
10. Actual experimental results.
11. Honest failure analysis and limitations.
12. Observability and error handling.
13. A usable dashboard.
14. Clear documentation.
15. A concise demonstration video, if practical.

No fabricated benchmark results, unsupported reliability claims, or misleading aggregate scores.

---

## 16. Mandatory Development and Evaluation Rules

These rules apply throughout AgentEval development.

### User independently executes evaluations

The user will personally execute evaluation runs and inspect their results.

Coding agents may implement features, tests, and evaluation scripts, but their claims are not sufficient evidence that the evaluation system works correctly.

### Understand before implementing

For every major feature:

1. Explain the concept.
2. Understand the existing implementation.
3. Define the expected behavior.
4. Implement the feature.
5. Run relevant tests.
6. Execute the evaluation independently.
7. Inspect expected versus actual results.
8. Inspect traces and failures.
9. Verify the conclusion.
10. Record findings.

### Never rely on a partial evaluation

Do not inspect only one or two golden cases and conclude that the entire evaluation is successful.

Inspect the complete relevant dataset and report exact case counts.

### Separate evaluator tests from agent tests

A passing pytest suite does not prove that an agent behaves correctly.

Likewise, an agent evaluation producing scores does not prove that the evaluator is valid.

Both need independent verification.

### No premature progression

Do not advance to the next major development stage while important evaluation-validity issues or critical bugs remain unresolved.

### Coding-agent workflow

- Use short, focused prompts.
- Usually use two or three prompts for a development task.
- The user handles straightforward operations.
- The coding agent performs implementation and relevant tests.
- No agent commits or pushes.
- The user reviews and commits changes.
- Verify actual outputs rather than accepting agent summaries.

### Engineering honesty

- Do not invent metrics.
- Do not hide failed cases.
- Do not exaggerate improvements.
- Record negative results.
- Explain limitations.
- Use reproducible experiments wherever possible.

---

## 17. Final Acceptance Criteria

AgentEval will be considered complete when the following conditions are satisfied.

### Understanding

- The user can explain the agent architecture.
- The user understands all seven original metrics.
- The user understands trace collection.
- The user can distinguish deterministic checks from LLM-based evaluation.
- The user can independently execute and interpret evaluation runs.

### Evaluation quality

- Dataset coverage is meaningful and documented.
- Tool arguments and execution order are validated.
- Missing and unnecessary calls are detected.
- Evaluator mutations are detected.
- Adversarial and failure cases are tested.
- Incomplete evidence cannot silently produce misleading success.

### Platform

- Individual evaluation cases are inspectable.
- Traces are inspectable.
- Failures can be diagnosed.
- Evaluation runs can be compared.
- Regressions can be identified.
- Results are stored with sufficient metadata for meaningful reproduction.

### Engineering quality

- Automated tests cover important behavior.
- Failure paths are tested.
- Setup is reproducible.
- Documentation is accurate.
- Known limitations are stated.
- Final evaluation results are genuine and independently inspected.

---

## 18. Final Project Identity

AgentEval will be presented as:

**An evaluation and reliability platform for AI agents that combines deterministic tool-validation, LLM-based evaluation, execution-trace analysis, adversarial testing, and regression tracking.**

The refund agent is the reference application used to demonstrate the platform, not the entire identity of the project.

The main engineering contribution is the ability to evaluate not only what an AI agent says, but also how it behaves, which tools it uses, whether it follows required constraints, and whether the evaluation itself can be trusted.