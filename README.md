<div align="center">

# 🧪 AgentEval

### Trace-level evaluation for tool-using LLM agents, with judge failures kept visible instead of hidden.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-agent-1C3C3C)
![DeepEval](https://img.shields.io/badge/DeepEval-7%20metrics-6E56CF)
![FastAPI](https://img.shields.io/badge/FastAPI-read--only%20API-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)

[Why](#-why-this-exists) • [Highlights](#-highlights) • [Results](#-verified-full-run) • [Architecture](#-architecture) • [Screenshots](#-observatory-screenshots) • [Quick Start](#-quick-start) • [Limitations](#-limitations)

![Overview of the Observatory](portfolio/screenshots/overview.png)

</div>

---

## 🎯 Why this exists

A refund agent can give an answer that *sounds* right while using the wrong tool, passing the wrong arguments, or issuing a refund the catalog doesn't allow. And the LLM judge scoring it can itself fail to return a usable score.

**AgentEval separates those outcomes.** It runs a fixed dataset through a LangGraph agent, scores both the **execution trace** and the **final answer** with seven metrics, stores an explicit error whenever the judge response is unusable, and lets you inspect the saved run in a read-only dashboard.

> **Key finding from the Full run:** all 26 cases *finished*, but only **1 of 26** passed every metric. Run completion and agent correctness are different things, and this tool is built to show that.

## ✨ Highlights

| | |
|---|---|
| 🔍 **Trace + answer scoring** | 7 metrics in a single DeepEval pass, with the agent trace attached |
| 🧮 **Honest scoring** | A judge schema failure is stored as `score: null`, `success: false`, plus an error string. It is never a fake `0` and never a pass |
| 📦 **Persisted, validated runs** | Each run is a validated `agenteval-run-v1` JSON, with status `completed`, `partial`, or `failed` |
| 🎚️ **Case profiles** | Quick (6), Standard (18), Full (26), nested subsets of one dataset |
| 🛡️ **Deterministic refund policy** | Eligibility (30-day window, catalog total) is enforced in the ticket tool, not left to the LLM |
| 📊 **Observatory dashboard** | React UI for metrics, cases, traces, failures, and run-to-run comparison |
| ✅ **Offline test suite** | Dataset, profiles, run store, schema errors, timeouts, rate limiting, trace evidence, and API tests with no live model calls |

## 📈 Verified Full run

Run `199f97a6-18d5-4bfe-8c1e-79c28e23362a`: **26 cases · 182 stage-2 verdicts · 104 trace-metric verdicts · traces attached for all 26 cases.**

| Metric | Mean | Passed | Scored failures | Judge errors |
|---|---:|---:|---:|---:|
| Task Completion | 0.952 | 24 | 1 | 1 |
| Step Efficiency | 0.770 | 15 | 10 | 1 |
| Plan Quality | 0.438 | 3 | 21 | 2 |
| Plan Adherence | 0.552 | 10 | 14 | 2 |
| Argument Correctness | 0.663 | 7 | 19 | 0 |
| Tool Correctness | 0.901 | 24 | 2 | 0 |
| Answer Correctness | 0.869 | 22 | 4 | 0 |

- **Case pass rate: 1/26 (3.85%).** Only `legacy-03` passed all seven metrics.
- A high score on one metric says little about the others. Task Completion is 0.95 while Plan Quality is 0.44.
- Six metric slots hit **empty judge responses** after two attempts. They are stored as errors with null scores and excluded from means.
- No case failed *only* because of a judge error.

<sub>These figures describe this agent, dataset, and judge. They are not a model ranking or a reliability guarantee.</sub>

## 🏗️ Architecture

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

**Flow:** the runner calls the agent, captures the trace with a DeepEval LangChain callback, then calls `evaluate()` once. The runner (not DeepEval) validates and writes the run JSON. The API and dashboard only read it.

### The seven metrics

| Metric | What it checks | Threshold |
|---|---|---:|
| Task Completion | Trace vs. the refund task: identify customer and items, apply the 30-day window, no ticket for a missing customer or item | 0.8 |
| Step Efficiency | Were the trace steps an efficient route to the goal | 0.8 |
| Plan Quality | Quality of the plan extracted from the trace | 0.8 |
| Plan Adherence | Did the trace follow that plan | 0.8 |
| Argument Correctness | Share of tool calls judged to have correct arguments | 0.8 |
| Tool Correctness | Called tools vs. `expected_tools`, including input parameters (no judge call) | 0.9 |
| Answer Correctness (GEval) | Customer-facing answer vs. expected decision, items, and amounts | 0.8 |

<details>
<summary><b>🔬 Engineering details worth knowing</b></summary>

- **Strict judge parsing.** The Nemotron client accepts one complete JSON document (or one complete Markdown fence containing it) and never extracts JSON from surrounding prose. A failed response gets one correction attempt. After that, the metric stores an error and the run continues.
- **Failure modes are explicit.** A judge timeout or unrelated exception after cases were sealed is stored as a `partial` run. An agent failure with no sealed case is stored as `failed`.
- **Frozen clock.** Dataset v1 runs fix the agent date to `2026-11-04` for reproducibility.
- **Quarantined data.** `legacy-01` and `legacy-06` are quarantined and `legacy-02` is unresolved, so none of them are in the scoring set.
- **Rate limiting.** A process-level limiter targets 30 requests/min on the NVIDIA client.
- **Run comparison.** The Compare view pairs two saved runs and classifies metric movement from stored verdicts, without rescoring.
- **Read-only API.** `GET` only, with routes `/api/health`, `/api/runs`, `/api/runs/{run_id}`, `/api/runs/{run_id}/cases/{ordinal}`.

</details>

## 🛠️ Tech stack

| Layer | Technology |
|---|---|
| Agent | Python 3.13, LangChain `create_agent`, LangGraph, Groq (`openai/gpt-oss-120b`) |
| Evaluation | DeepEval (`evaluate()`, trace callback, metrics), NVIDIA Nemotron judge via OpenAI SDK |
| Backend | FastAPI, Uvicorn |
| Frontend | React 19, React Router, Vite, Tailwind CSS, Recharts |
| Tooling | uv, `unittest`, ESLint |

## 🖼️ Observatory screenshots

<table>
  <tr>
    <td width="50%"><img src="portfolio/screenshots/run-summary.png" alt="Run summary"><br><sub><b>Run summary</b>: case status counts and the seven stored aggregates</sub></td>
    <td width="50%"><img src="portfolio/screenshots/metrics.png" alt="Metrics"><br><sub><b>Metrics</b>: per-metric scores for the Full run</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="portfolio/screenshots/failures.png" alt="Failure analysis"><br><sub><b>Failures</b>: judge errors kept separate from numeric failures</sub></td>
    <td width="50%"><img src="portfolio/screenshots/trace.png" alt="Trace view"><br><sub><b>Trace</b>: stored tool calls and match flags for <code>d6-07</code></sub></td>
  </tr>
</table>

<sub>Captured locally from the Full run. Run JSON is gitignored, so a fresh clone starts with an empty run register until you execute an evaluation.</sub>

## 🚀 Quick start

**Prerequisites:** [uv](https://docs.astral.sh/uv/), Node.js + npm, and Groq and NVIDIA API keys (only needed for new evaluations). Commands below are for Windows PowerShell from the repo root.

```powershell
uv sync
Copy-Item .env.example .env      # then add GROQ_API_KEY and NVIDIA_API_KEY
```

**1. Run an evaluation** (calls Groq and NVIDIA, spends API quota):

```powershell
.\.venv\Scripts\python.exe evaluations\eval_all.py --dataset-v1 --profile quick      # 6 cases
.\.venv\Scripts\python.exe evaluations\eval_all.py --dataset-v1 --profile standard   # 18 cases
.\.venv\Scripts\python.exe evaluations\eval_all.py --dataset-v1 --profile full       # 26 cases (long run)
```

**2. Start the API** (reads saved runs, no keys needed):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

**3. Start the Observatory:**

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. An empty register before your first run is the expected state, not an error.

> `--profile` requires `--dataset-v1`. Omitting both runs the original seven goldens on the current date.

## 🧪 Tests

Offline tests make **no Groq or NVIDIA calls**.

```powershell
.\.venv\Scripts\python.exe evaluations\test_dataset_v1.py
.\.venv\Scripts\python.exe evaluations\test_profiles.py
.\.venv\Scripts\python.exe evaluations\test_run_store.py
.\.venv\Scripts\python.exe evaluations\test_eval_persistence.py
.\.venv\Scripts\python.exe evaluations\test_schema_response.py
.\.venv\Scripts\python.exe evaluations\test_case_timeout.py
.\.venv\Scripts\python.exe evaluations\test_nvidia_rate_limit.py
.\.venv\Scripts\python.exe evaluations\test_trace_evidence.py
.\.venv\Scripts\python.exe backend\tests\test_api.py
.\.venv\Scripts\python.exe agent\test_eligibility.py
```

<details>
<summary>More test modules and frontend checks</summary>

```powershell
.\.venv\Scripts\python.exe evaluations\test_observed_metric.py
.\.venv\Scripts\python.exe evaluations\test_dataset_v1_runner.py
.\.venv\Scripts\python.exe evaluations\test_tool_evaluation.py
.\.venv\Scripts\python.exe evaluations\test_graph_failures.py
```

From `frontend/`:

```powershell
npm test
npm run lint
npm run build
```

</details>

## 📁 Project structure

```text
agent/                  Refund agent, tools, eligibility, prompts, agent tests
evaluations/            Dataset v1, profiles, runner, metrics, run store, tests
evaluations/datasets/   agenteval_dataset_v1.json
backend/                FastAPI Observatory API and tests
frontend/               React Observatory
portfolio/screenshots/  Captures of the Full run in the Observatory
```

## ⚠️ Limitations

Stated up front so the results are read correctly:

- **Single domain.** The scenario is a refund agent over a fixed catalog (`agent/data.py`). Results don't transfer elsewhere without a new dataset and task text.
- **External dependencies.** Live runs depend on Groq and NVIDIA availability and rate limits.
- **Flaky judge.** The judge sometimes returns an empty schema body. Those slots remain visible as errors, and a completed run can still contain them.
- **Empty-plan scoring.** Plan Quality and Plan Adherence can receive `1.0` via DeepEval's empty-plan branch without a judge call. The agent has no separate planner.
- **Evidence scope.** Argument Correctness judges arguments, not tool outputs. The offline tool-policy checker (`evaluations/tool_evaluation.py`) is not part of the live `evaluate()` path.
- **Open policy questions.** Five refund-policy questions remain unresolved.
- **Scope of claims.** This repository does not claim a production deployment, a scalability limit, or a ranking of models.

## 👤 Author

**Dev Srivastava**, [GitHub](https://github.com/DevSrivastava14)

<!-- Add: LinkedIn / email / portfolio link here -->
