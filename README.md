# AgentEval

AgentEval evaluates a tool-using refund agent and keeps the evidence, the scores, and the judge failures in one persisted run.

A final answer that sounds right can still come from the wrong tool, the wrong arguments, or a refund the catalog does not allow. A judge can also fail to return a score. AgentEval separates those outcomes. It runs a fixed dataset through a LangGraph agent, scores the trace and the answer with seven metrics, stores an explicit error when the judge response is unusable, and opens the saved run in a read-only dashboard.

## What it does

- Runs dataset v1 through Quick (6), Standard (18), and Full (26) case profiles.
- Calls the refund agent on Groq, then judges the run with NVIDIA Nemotron through DeepEval.
- Scores seven metrics in one evaluation pass, with the agent trace attached.
- Checks refund eligibility in the ticket tool. A separate deterministic checker compares tool calls with the dataset policy offline. The live runner does not call that checker.
- Records a schema failure as a null score and an unsuccessful metric, not as zero.
- Saves a validated JSON run and serves it through a read-only FastAPI API.
- Inspects metrics, cases, traces, failures, and run-to-run differences in the Observatory.

This repository does not claim a production deployment, a scalability limit, or a ranking of models.

## Problem

Checking only the last sentence hides the work the agent did.

The refund agent has to choose tools, pass the right arguments, and stay inside a 30-day eligibility window. Task Completion and the plan metrics look at the execution trace. Argument Correctness and Tool Correctness look at the calls. Answer Correctness compares the customer-facing answer with the dataset's expected decision. Those are different questions, and a high score on one does not imply a high score on the others.

A schema failure is an evaluation error. The metric is stored with an error string, `score: null`, and `success: false`. A slot that was never judged is a different state: no verdict was stored. A numeric `0` is a real score. Means use numeric scores only, so a null score is neither a zero nor a pass.

A finished run is also different from a passed case. The Full run below completed all 26 cases. One case passed every metric.

## Capabilities

**Dataset-driven evaluation.** `evaluations/datasets/agenteval_dataset_v1.json` is the scoring dataset. The loader checks record shape and scoring status. Three records stay out of the scoring set: `legacy-01` and `legacy-06` are quarantined, and `legacy-02` is unresolved. A dataset v1 run freezes the agent clock at the dataset reference date, 2026-11-04. The original seven-golden path does not.

**Profiles.** `evaluations/profiles.py` selects a fixed list. Quick is 6 cases, Standard is 18, and Full is the 26 scoring records in file order. Quick is a subset of Standard, and Standard is a subset of Full. The stored dataset case count stays 26 even when a profile runs fewer cases. `--profile` requires `--dataset-v1`.

**Seven-metric evaluation.** `evaluations/eval_all.py` builds the seven metrics and calls DeepEval `evaluate()` once. The four trace metrics read the trace captured during the agent call. They are not judged a second time. Their verdicts are copied into the run's Stage 1 record, with a minimized trace, when every sealed case has that evidence. Stage 2 keeps all seven verdicts.

**Deterministic checks.** `issue_refund_ticket` calls `decide_refund_ticket`, which recomputes eligibility and accepts the proposed amount only when it matches the catalog total. `evaluations/tool_evaluation.py` compares observed calls with a case's tool-call policy. That checker is used by `evaluations/test_tool_evaluation.py`. The live runner does not call it. Tool Correctness, inside the live run, is DeepEval's comparison of called tools with `expected_tools`, including input parameters.

**Trace capture.** Each agent call uses a DeepEval LangChain callback. The runner stores the nested trace on the test case before `evaluate()`, and stores a minimized trace on the case when Stage 1 attaches.

**Schema errors.** The Nemotron client accepts one complete JSON document, or one complete Markdown fence whose body is that document. It does not extract JSON from surrounding prose. A failed response gets one correction attempt. If that also fails, the metric wrapper stores the error and the run continues with the remaining metrics and cases. A judge timeout or an unrelated exception after cases have been sealed stops the judge and is stored as a `partial` run. An agent failure with no sealed case is stored as a `failed` run.

**Persistence.** Each run is a validated `agenteval-run-v1` JSON file under `evaluation_runs/`. That directory is gitignored. Run status is `completed`, `partial`, or `failed`. `completed` means `failure: null` and every selected case has status `completed`. A completed run can still contain failed metrics and evaluation errors. The persisted JSON `fails` field counts every verdict with `success: false`, including evaluation errors. A non-empty error string also increments `errors`. Means skip null scores.

**Reporting.** A completed seven-metric run has a verdict for all seven metric slots on every selected case. A partial run can leave slots unscored. `--remaining-only` evaluates only Argument Correctness, Tool Correctness, and Answer Correctness. DeepEval's case pass rate is stricter than those metric verdicts: a case passes only when every metric that was evaluated succeeds.

**Comparison.** The Observatory Compare view pairs two saved runs and classifies metric movement. It reads stored verdicts. It does not rescore them.

**Observatory.** The React app reads the API. It does not start an evaluation. Pages cover the run list, a run summary, metrics, cases, traces, failures, and comparison.

## Architecture

```mermaid
flowchart TD
  dataset["Dataset v1 profiles"] --> runner["evaluations/eval_all.py"]
  runner --> agent["LangGraph refund agent"]
  agent --> groq["Groq: openai/gpt-oss-120b"]
  agent --> tools["Purchase history, date, calculator, ticket"]
  runner --> deepeval["DeepEval evaluate, one pass"]
  deepeval --> nemotron["NVIDIA Nemotron, six judged metrics"]
  deepeval --> overlap["Tool Correctness, no judge call"]
  runner --> store["evaluation_runs JSON"]
  store --> api["FastAPI, GET only"]
  api --> ui["React Observatory"]
```

The runner calls the agent, then calls `evaluate()` once. DeepEval returns the verdicts. The runner copies the four trace verdicts into Stage 1 when that evidence is complete, validates the document, and writes it. DeepEval does not write the file. The API and the Observatory only read the store.

The agent is built with `create_agent` in `agent/agent.py`. Its chat model is `ChatGroq` in `agent/models.py`. The agent temperature is configured as `0`. ChatGroq normalizes that configured `0` to `1e-8` on the provider request, and the runner stores the configured value as `0`. After the tool loop, a second Groq call formats the answer as JSON. The judge is `evaluations/model.py`: an OpenAI-compatible client at `https://integrate.api.nvidia.com/v1`, model `nvidia/nemotron-3-ultra-550b-a55b`, temperature 0. `langchain-nvidia-ai-endpoints` is installed with the project and is not the client this judge uses.

Eligibility lives in `agent/eligibility.py` and is applied when a ticket is issued. The offline tool-policy checker, `evaluations/tool_evaluation.py`, is not on the path from DeepEval to the judge.

The API allows `GET` from `http://127.0.0.1:5173` and `http://localhost:5173`. Routes are `/api/health`, `/api/runs`, `/api/runs/{run_id}`, and `/api/runs/{run_id}/cases/{ordinal}`. The store path is fixed to `evaluation_runs/` at the repository root.

## Evaluation lifecycle

1. **Select a profile.** `--dataset-v1 --profile quick`, `standard`, or `full`. Without `--dataset-v1`, the runner uses the original seven goldens instead.
2. **Run the agent.** Each selected case is a new conversation. Dataset v1 sets the agent date to 2026-11-04. The runner waits one second between agent cases.
3. **Capture the turn.** The callback records the trace. The test case stores the user input, the formatted answer, the expected answer, the tool calls, the expected tools, and the trace.
4. **Evaluate seven metrics.** One synchronous `evaluate()` call scores every selected case. `--remaining-only` is the exception: it scores Argument Correctness, Tool Correctness, and Answer Correctness, and it skips the four trace metrics.
5. **Keep judge failures explicit.** A schema failure becomes an error string, a null score, and `success: false`. Later metrics still run. A judge timeout or an unrelated exception after cases have been sealed aborts the judge and is stored as a `partial` run. An agent failure with no sealed case is stored as a `failed` run.
6. **Persist the run.** The runner copies the four trace verdicts into Stage 1 when the traces and those verdicts are complete, validates the document, and writes it under `evaluation_runs/`.
7. **Inspect it.** Start the API and the Observatory. They only read runs that are already on disk.

`completed` means `failure: null` and every selected case has status `completed`. A completed run can still contain failed metrics and evaluation errors. It does not mean the agent passed. On the Full run, DeepEval's case pass rate is 1/26 because a case passes only when all seven metrics pass.

## Seven metrics

The thresholds below are the ones `build_metrics()` passes to DeepEval. A score passes when it is greater than or equal to the threshold and the metric has no error. Six metrics normally request a Nemotron judgment. Plan Quality and Plan Adherence can take DeepEval's empty-plan branch and receive `1.0` without a judge call. Tool Correctness does not call the judge.

| Metric | What it uses | Threshold |
|---|---|---:|
| Task Completion | Trace and the refund task text in `eval_all.py`: identify the customer and the requested purchases, apply the 30-day window, and do not issue a ticket for a missing customer or item | 0.8 |
| Step Efficiency | Trace. The judge scores whether the steps were an efficient way to finish the task | 0.8 |
| Plan Quality | Plan extracted from the trace, then a judge verdict. DeepEval can score an empty extracted plan as 1.0 without calling the judge | 0.8 |
| Plan Adherence | Same extracted plan, scored for whether the trace followed it. The empty-plan path is the same library behavior | 0.8 |
| Argument Correctness | Tool calls. The judge scores whether the arguments were correct. The score is the share of calls judged correct | 0.8 |
| Tool Correctness | Called tools against `expected_tools`, including input parameters. This comparison does not call the judge | 0.9 |
| Answer Correctness (GEval) | User input, actual answer, and expected answer. The stored name is `Answer Correctness [GEval]`. Steps check logical equivalence, eligibility, items, and amounts, and accept different wording for the same decision | 0.8 |

`calculate_right_refund` sums matching catalog prices. It does not apply the date window. The date window is applied by `issue_refund_ticket`.

## Technology

| Technology | Role in this repository |
|---|---|
| Python 3.13 | Agent, evaluation runner, run store, and API. `.python-version` is 3.13, and `pyproject.toml` requires `>=3.13` |
| LangChain and LangGraph | `create_agent`, tools, and an in-memory checkpointer |
| Groq | Agent model `openai/gpt-oss-120b`, including the JSON formatting call |
| DeepEval | `evaluate()`, trace callback, and the metric implementations |
| NVIDIA API | Judge model through the OpenAI SDK |
| FastAPI and Uvicorn | Read-only run API |
| React 19, React Router, Vite | Observatory |
| Tailwind CSS | Observatory layout |
| Recharts | Metric score charts |

The project lockfile also installs `langchain-nvidia-ai-endpoints`. The judge does not import it.

## Repository structure

```text
agent/                  Refund agent, tools, eligibility, prompts, and agent tests
evaluations/            Dataset v1, profiles, runner, metrics, run store, and tests
evaluations/datasets/   agenteval_dataset_v1.json
backend/                FastAPI Observatory API and API tests
frontend/               React Observatory
portfolio/screenshots/  Local captures of the Full run in the Observatory
```

There is no `docs/` directory. Methodology notes remain at the repository root (`DAY2_METRIC_REFERENCE.md` through `DAY7_TOOL_EVALUATION.md`, `AGENTEVAL_PROGRESS.md`, and `AGENTEVALS_PROJECT_DETAILS.md`). `src/refund_system_evaluation_project/` is the package entry named in `pyproject.toml`. It is not the agent and not the evaluator.

Saved runs, `.env`, virtualenvs, `frontend/node_modules/`, and `frontend/dist/` are local.

## Setup

These commands are for the repository root on Windows, matching the interpreter path used in this project. They assume [uv](https://docs.astral.sh/uv/) and Node.js with npm are installed. `uv sync` installs the dependencies declared in `pyproject.toml` and locked in `uv.lock`, including DeepEval, FastAPI, and Uvicorn.

`requirements.txt` is a pinned list from one environment. It does not name FastAPI, Uvicorn, DeepEval, or portalocker, so it is not the install path for this project.

```powershell
uv sync
Copy-Item .env.example .env
```

`.env.example` contains two empty names:

```text
GROQ_API_KEY=
NVIDIA_API_KEY=
```

Put the keys only in `.env`. Do not commit that file.

The API reads `evaluation_runs/` and does not need the keys. A clone has no saved runs until an evaluation is written there, because that directory is gitignored.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

That command is the one in `backend/app/main.py`. In another shell:

```powershell
cd frontend
npm install
npm run dev
```

`frontend/vite.config.js` does not set a port. Vite's default is 5173, which is the origin allowed by the API and the target of the frontend `/api` proxy. Open `http://127.0.0.1:5173`. With an empty `evaluation_runs/` directory, the register is empty. That is the expected state, not a failed API.

A new evaluation calls Groq and NVIDIA. It spends API quota and is paced by the client limiter at 30 requests per minute, with two seconds between the end of one NVIDIA attempt and the start of the next. The Full profile is the long run.

```powershell
.\.venv\Scripts\python.exe evaluations\eval_all.py --dataset-v1 --profile quick
.\.venv\Scripts\python.exe evaluations\eval_all.py --dataset-v1 --profile standard
.\.venv\Scripts\python.exe evaluations\eval_all.py --dataset-v1 --profile full
```

`--profile` without `--dataset-v1` is rejected. Omitting both flags runs the original seven goldens on the current date.

## Verified Full run

Run `199f97a6-18d5-4bfe-8c1e-79c28e23362a` is the inspected Full profile result: 26 cases, 182 Stage 2 verdicts, 104 Stage 1 trace-metric verdicts, and a trace attached for all 26 cases. Status is `completed`. The raw JSON and the case transcripts are not in Git.

Means use numeric scores only. The six evaluation errors have null scores and are excluded from the means. They are not zeroes and they are not passes. The persisted JSON `fails` field counts every verdict with `success: false`, including those evaluation errors. The Scored failures column below excludes evaluation errors and counts numeric failures only.

| Metric | Mean | Passed | Scored failures | Evaluation errors |
|---|---:|---:|---:|---:|
| Task Completion | 0.952000 | 24 | 1 | 1 |
| Step Efficiency | 0.770000 | 15 | 10 | 1 |
| Plan Quality | 0.437500 | 3 | 21 | 2 |
| Plan Adherence | 0.552083 | 10 | 14 | 2 |
| Argument Correctness | 0.663462 | 7 | 19 | 0 |
| Tool Correctness | 0.900641 | 24 | 2 | 0 |
| Answer Correctness | 0.869231 | 22 | 4 | 0 |

One case, `legacy-03`, passed all seven metrics. The case pass rate is 1/26 (3.85%). The other 25 cases failed at least one metric. Twenty-two of those have numeric failures only. `legacy-05`, `d6-07`, and `d6-12` each have both an explicit judge error and at least one numeric failure. No case failed only because of a judge error.

The six errors are empty responses after two attempts:

- `legacy-05`: Plan Quality and Plan Adherence
- `d6-07`: Step Efficiency, Plan Quality, and Plan Adherence
- `d6-12`: Task Completion

The same six verdicts are copied into Stage 1. These figures describe this run of this agent, dataset, and judge. They are not a general comparison of models and they are not a reliability guarantee.

## Observatory views

These pictures were captured from the local Observatory while it was reading Full run `199f97a6-18d5-4bfe-8c1e-79c28e23362a`. The run JSON is gitignored, so a fresh clone does not open this run until an evaluation is written locally. The pictures are a record of that saved file. They are not a deployed service.

The aggregate `fails` column counts every verdict with `success: false`, including evaluation errors. The scored-failures column in the table above subtracts those errors.

![Overview of the local register, with the Full run as the latest saved run.](portfolio/screenshots/overview.png)

![Run summary for the Full run, including case status counts and the seven stored aggregates.](portfolio/screenshots/run-summary.png)

![Metrics page for the Full run. The derived mean is the stored float.](portfolio/screenshots/metrics.png)

![Failure analysis for the Full run. An empty tool list stays separate from the six judge errors, and those errors stay separate from numeric failures.](portfolio/screenshots/failures.png)

![Trace for case 10, record d6-07, with the stored tool calls and match flags.](portfolio/screenshots/trace.png)

## Reproducibility and tests

The dataset file, the profile id lists, and the metric constructors are in Git. A dataset v1 run records the dataset version and uses the reference date 2026-11-04. Saved run JSON stays local, so a fresh clone reproduces the runner and the tests, not the Full run file itself.

Offline tests do not call Groq or NVIDIA. The evaluation and API modules are `unittest` files. Their docstrings give the command from the repository root. Examples:

```powershell
.\.venv\Scripts\python.exe evaluations\test_dataset_v1.py
.\.venv\Scripts\python.exe evaluations\test_profiles.py
.\.venv\Scripts\python.exe evaluations\test_run_store.py
.\.venv\Scripts\python.exe evaluations\test_eval_persistence.py
.\.venv\Scripts\python.exe evaluations\test_schema_response.py
.\.venv\Scripts\python.exe evaluations\test_case_timeout.py
.\.venv\Scripts\python.exe evaluations\test_observed_metric.py
.\.venv\Scripts\python.exe evaluations\test_nvidia_rate_limit.py
.\.venv\Scripts\python.exe evaluations\test_dataset_v1_runner.py
.\.venv\Scripts\python.exe evaluations\test_tool_evaluation.py
.\.venv\Scripts\python.exe evaluations\test_trace_evidence.py
.\.venv\Scripts\python.exe evaluations\test_graph_failures.py
.\.venv\Scripts\python.exe backend\tests\test_api.py
.\.venv\Scripts\python.exe agent\test_eligibility.py
```

`backend/tests/test_api.py` uses synthetic fixtures. `evaluations/test_case_timeout.py` documents the `.venv\Scripts\python.exe` form above. The other evaluation modules document `python evaluations/<module>.py`.

From `frontend/`:

```powershell
npm test
npm run lint
npm run build
```

`npm test` runs the Observatory domain tests for readings, comparison, and the compare view. It does not start a browser or a model.

`evaluations/eval_all.py` is the live path. Importing `evaluations/model.py` constructs the Nemotron client at import time and requires `NVIDIA_API_KEY`. The listed offline tests make no Groq or NVIDIA API calls. `evaluations/test_nvidia_rate_limit.py` imports `NemotronEvalModel` from `evaluations/model.py`. That test sets `NVIDIA_API_KEY` to `test-key-not-sent` before the import and mocks HTTP, so no NVIDIA request is made.

## Limitations

The evaluated scenario is a refund agent over a fixed catalog in `agent/data.py`. Results do not transfer to another domain without a new dataset and task text.

Live runs depend on Groq and NVIDIA. The process limiter targets 30 requests per minute. The NVIDIA dashboard figure of 40 is not the pacing target, and the limiter cannot see other processes using the same key. HTTP 429 is left to the client's bounded retries.

The judge sometimes returns an empty schema body. Those slots stay visible as errors. A completed run can contain them and can still have a low case pass rate.

Plan Quality and Plan Adherence can take DeepEval's empty-plan branch and record 1.0 without a judge verdict. The agent has no separate planner.

Tool Correctness and the formatted answer do not receive tool outputs. Argument Correctness judges arguments, not tool results. The offline tool-policy checker is not part of `evaluate()`.

Five refund-policy questions remain open in the engineering notes, including mixed-item explanations and whether a missing username must precede every tool call. `AGENTEVAL_PROGRESS.md` is the record of those decisions.

## Portfolio walkthrough

This is a four-minute reading of the saved Full run. It does not start an evaluation.

1. **Problem.** A refund answer can sound right and still come from the wrong tool, the wrong arguments, or a ticket the catalog does not allow. The judge can also fail to return a score. AgentEval keeps those outcomes in one saved run.
2. **Architecture.** Follow the diagram above. A dataset profile selects the cases. The LangGraph agent calls Groq and the four refund tools. One DeepEval pass scores the run. Nemotron judges six metrics. Tool Correctness does not call the judge. The runner writes the validated JSON. The Observatory only reads it.
3. **Saved run.** Open the Full run summary, `199f97a6-18d5-4bfe-8c1e-79c28e23362a`. All 26 cases have status `completed`. That status means the run finished. It does not mean the agent passed. One case, `legacy-03`, passed all seven metrics.
4. **Metrics.** The seven rows appear once. Task Completion's stored mean is high and Plan Quality's is not. A high score on one metric does not imply a high score on the others. The long decimal is the stored float. A null score is not a zero, and the `fails` count includes the evaluation errors.
5. **Failures.** The failure page quotes stored fields. Case 20 has an empty tool list. Six metric errors name an empty Nemotron response and show `score null`. Numeric failures are a separate group. The page does not choose a root cause beyond the stored field.
6. **Trace.** Open case 10, record `d6-07`. The stored calls are purchase history, today's date, the refund calculator, and the ticket, with the saved match flags. Three of the six judge errors belong to this case. The trace still shows the calls that were stored.
7. **Limits.** The result is this refund catalog, this dataset, and this judge. It depends on Groq and NVIDIA. Empty judge bodies remain visible as errors. Plan Quality and Plan Adherence can record 1.0 for an empty extracted plan without a judge call. The figures are not a ranking of models and not a production deployment.
