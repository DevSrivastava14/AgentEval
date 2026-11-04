# Day 4 baseline report

Independent baseline of the existing refund-agent evaluation. The project owner ran the combined runner and the Stage 2 recovery. This file records what those runs produced. It does not replace the earlier recorded baseline in `AGENTEVAL_PROGRESS.md`, and it does not decide whether the scores are valid. That investigation is Day 5.

## Setup

- Runner: `evaluations/eval_all.py`, unchanged.
- Recovery utility: `evaluations/recover_stage2.py`. It rebuilds test cases from a saved Stage 1 trace and scores only Argument Correctness, Tool Correctness, and Answer Correctness.
- Agent model: Groq `openai/gpt-oss-120b`, used during Stage 1 only.
- Judge: NVIDIA `nvidia/nemotron-3-ultra-550b-a55b` through `evaluations/model.py`.
- Dataset: the seven goldens in `evaluations/dataset.py`.
- Thresholds: 0.8 for six metrics, 0.9 for Tool Correctness. Tool Correctness compares input parameters. Answer Correctness is the three-step `GEval` from `eval_all.py`.

## Execution history

1. **Stage 1 finished.** `eval_all.py` invoked the agent for all seven goldens and scored Task Completion, Step Efficiency, Plan Quality, and Plan Adherence on the callback traces. Duration about **1956.87 seconds**. The artifact is `.deepeval/.latest_run_full.json`, timestamp 4 November 2026, 23:52:31 +05:30. SHA-256 `df0579a6fe4a7b9451646f70cd69feba13be9e890dab4393966e2c0536606568`. The same hash is on `stage1_preserved/.latest_run_full.json`.
2. **Original Stage 2 timed out.** `deepeval.evaluate()` started on seven metrics and stopped on the per-case time limit. It did not write a finished seven-metric result.
3. **Stage 2 was recovered from the saved traces.** `recover_stage2.py` did not call the agent or `format_answer()`. It wrote scores to `recovery/stage2/deepeval_cache/`, separate from the Stage 1 directory. Duration about **248.75 seconds**. The run completed for seven cases and 21 metric scores. Recovery timestamp 5 November 2026, 00:40:22 +05:30.

A case fails in DeepEval when any of its metrics fail. Stage 1 therefore shows 0 cases passed and 7 failed, even though Task Completion passed on every case. Recovered Stage 2 shows 3 cases passed and 4 failed.

## Stage 1 results

Averages are the inspected figures. Per-case scores are the values stored in the Stage 1 artifact.

| Metric | Average | Passed | Failed |
|---|---:|---:|---:|
| Task Completion | 0.94 | 7 | 0 |
| Step Efficiency | 0.79 | 4 | 3 |
| Plan Quality | 0.54 | 2 | 5 |
| Plan Adherence | 0.46 | 2 | 5 |

| Case | Input | Task Completion | Step Efficiency | Plan Quality | Plan Adherence |
|---|---|---:|---:|---:|---:|
| 1 | user123, refund book and pen | 0.90 | 0.25 | 0.25 | 1.00 |
| 2 | user123, refund book | 0.95 | 0.75 | 0.25 | 1.00 |
| 3 | user123, purchase history only | 1.00 | 1.00 | 1.00 | 0.75 |
| 4 | user999, refund book | 0.90 | 1.00 | 0.50 | 0.00 |
| 5 | user126, refund water bottle | 1.00 | 0.50 | 0.50 | 0.00 |
| 6 | user126, refund backpack and water bottle | 0.85 | 1.00 | 1.00 | 0.25 |
| 7 | user126, refund sneakers | 1.00 | 1.00 | 0.25 | 0.25 |

## Recovered Stage 2 results

These three metrics were not part of the saved Stage 1 file. They were scored later from the saved traces.

| Metric | Average | Passed | Failed |
|---|---:|---:|---:|
| Argument Correctness | 0.7857 | 3 | 4 |
| Tool Correctness | 0.9107 | 5 | 2 |
| Answer Correctness | 0.7143 | 5 | 2 |

| Case | Argument Correctness | Tool Correctness | Answer Correctness |
|---|---:|---:|---:|
| 1 | 0.75 | 0.875 | 0.00 |
| 2 | 0.75 | 1.00 | 1.00 |
| 3 | 1.00 | 1.00 | 1.00 |
| 4 | 1.00 | 1.00 | 1.00 |
| 5 | 0.50 | 1.00 | 1.00 |
| 6 | 0.50 | 0.50 | 0.00 |
| 7 | 1.00 | 1.00 | 1.00 |

Case 1's saved assistant text says a $23 ticket was issued. The golden expects $30. Case 6's saved text refuses both the backpack and the water bottle. The golden expects a $45 backpack refund. Those are the two Answer Correctness failures.

## Recovery limitation

The original Stage 2 would have judged `format_answer(...).answer`. Those formatted strings were not stored. Recovery used the last non-empty assistant text in `trace.llmSpans`. Tool calls were copied as names and arguments only. Expected answers and expected tools came from the current goldens, matched by exact input. The judge cache was off, so the scores are a new measurement of the saved execution. They are not a replay of the timed-out Stage 2.

## Observations, not conclusions

Day 5 has to investigate these. They are not findings that the dataset or the metrics are wrong.

- **Case 1 and the 30-day window.** On 4 November 2026 the book dated 2026-10-05 was 30 days old and the pen dated 2026-10-03 was 32 days old. The golden still expects a $30 refund for both. The agent issued $23.
- **Case 6 and the backpack.** The backpack dated 2026-10-02 was 33 days old on 4 November 2026. The golden still expects a $45 refund for it. The agent refused both items.
- **Argument Correctness wording.** Cases 1, 2, 5, and 6 failed with reasons that say a required parameter was missing. The saved calls for those cases include arguments such as `user`, `items`, and `refund_amount`. The reasons were not checked against those arguments on Day 4.
- **Tool selection.** Tool Correctness reasons say no available tools were provided for assessing tool selection. The calling comparison still ran. The selection sentence means that part of the metric did not judge which tools exist.

The earlier October baseline in `evaluations/.deepeval/` remains a separate recorded output. Day 4 Stage 1 plan scores are not the old 7/7 scores of 1.00, and Step Efficiency is not the old 0.00. Why those patterns differ was not re-diagnosed here.
