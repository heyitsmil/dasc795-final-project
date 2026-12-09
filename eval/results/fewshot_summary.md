# Few-shot examples: zero-shot vs 32 examples per field

Prompts frozen at v16 (commit f64e315); the examples are the only change. Examples come from benchmark records
outside the dev and test splits (the rest split), with the clean value as the correction, balanced between errors
and correct values, up to 32 per field (fewer where the rest split has fewer: Hospital has 100 rest records).
They go to both finding (Stage B) and fixing (Stage C). k was chosen on the dev split (below), then the test split
was run once for six models (2026-12-07). Flash's first run hit its project's spending cap (429); the failed
calls were rerun after the cap was raised (successful calls came from the cache).

## Test split: strict cleaning F1, zero-shot → 32 examples

| Model | Hospital | Flights | Beers | Movies | Hospital-JSON | Mean | Cost |
|---|---|---|---|---|---|---|---|
| Claude Opus 5.5 | 0.850 → 0.934 | 0.605 → 0.605 | 0.855 → 0.989 | 0.820 → 0.912 | 0.845 → 0.935 | 0.795 → **0.875** | $7.75 → $9.18 |
| Gemini 3.8 Flash | 0.852 → 0.916 | 0.589 → 0.592 | 0.396 → 0.903 | 0.835 → 0.906 | 0.829 → 0.918 | 0.700 → **0.847** | $2.04 → $2.45 |
| GPT-6.1 Sol | 0.824 → 0.906 | 0.065 → 0.094 | 0.294 → 0.857 | 0.835 → 0.899 | 0.797 → 0.851 | 0.563 → **0.721** | $2.23 → $2.76 |
| Claude Sonnet 4.6 | 0.628 → 0.806 | 0.567 → 0.574 | 0.396 → 0.588 | 0.769 → 0.812 | 0.363 → 0.782 | 0.545 → **0.712** | $4.94 → $6.06 |
| GPT-4o | 0.364 → 0.387 | 0.553 → 0.544 | 0.063 → 0.310 | 0.525 → 0.859 | 0.538 → 0.657 | 0.409 → **0.551** | $2.31 → $2.93 |
| Claude Haiku 5.5 | 0.657 → 0.712 | 0.391 → 0.407 | 0.180 → 0.442 | 0.012 → 0.043 | 0.820 → 0.885 | 0.412 → **0.498** | $0.24 → $0.27 |

## Test split: detection F1, zero-shot → 32 examples

| Model | Hospital | Flights | Beers | Movies | Hospital-JSON |
|---|---|---|---|---|---|
| Claude Opus 5.5 | 0.92 → 0.98 | 0.73 → 0.73 | 0.87 → 1.00 | 0.90 → 0.97 | 0.91 → 0.98 |
| Gemini 3.8 Flash | 0.92 → 0.98 | 0.73 → 0.73 | 0.99 → 0.91 | 0.88 → 0.95 | 0.91 → 0.98 |
| GPT-6.1 Sol | 0.89 → 0.95 | 0.18 → 0.22 | 0.86 → 0.86 | 0.90 → 0.95 | 0.92 → 0.99 |
| Claude Sonnet 4.6 | 0.73 → 0.84 | 0.72 → 0.76 | 0.99 → 1.00 | 0.81 → 0.84 | 0.42 → 0.81 |
| GPT-4o | 0.26 → 0.43 | 0.73 → 0.78 | 0.75 → 0.92 | 0.47 → 0.65 | 0.59 → 0.74 |
| Claude Haiku 5.5 | 0.72 → 0.77 | 0.52 → 0.51 | 0.85 → 0.85 | 0.85 → 0.89 | 0.86 → 0.93 |

## Dev split: choosing k (Claude Haiku 5.5, 3 runs each)

| k | Mean cleaning F1 (± sd over runs) | Hospital | Flights | Beers | Movies | Hospital-JSON |
|---|---|---|---|---|---|---|
| 0 | 0.655 ± 0.078 | 0.796 | 0.394 | 0.552 | 0.801 | 0.731 |
| 10 | 0.697 ± 0.105 | 0.766 | 0.387 | 0.958 | 0.559 | 0.813 |
| 32 | 0.760 ± 0.066 | 0.879 | 0.386 | 0.794 | 0.821 | 0.920 |

k = 1 (one run) gave 0.602, the same as zero-shot. Files: `fewshot_dev*_runs.csv`, `fewshot_test_k32_runs.csv`,
per-run details in `cleaning_runs/fewshot_*`.

## Dev split: which stage the examples help (Claude Haiku 5.5, 32 examples, 3 runs each)

Examples given to finding only (Stage B), fixing only (Stage C) or both. Finding with and without examples is the
same calls in every setting (cached), so the fixing-only setting has exactly the zero-shot detection.

| Examples for | Detection F1 | Cleaning F1 | Hospital | Flights | Beers | Movies | Hospital-JSON |
|---|---|---|---|---|---|---|---|
| neither (zero-shot) | 0.747 ± 0.025 | 0.655 ± 0.078 | 0.796 | 0.394 | 0.552 | 0.801 | 0.731 |
| finding only | 0.809 ± 0.016 | 0.720 ± 0.056 | 0.879 | 0.394 | 0.585 | 0.820 | 0.921 |
| fixing only | 0.747 ± 0.025 | 0.670 ± 0.158 | 0.778 | 0.395 | 0.842 | 0.566 | 0.767 |
| both | 0.809 ± 0.016 | 0.760 ± 0.066 | 0.879 | 0.386 | 0.794 | 0.821 | 0.920 |

Examples in finding drive the Hospital and Hospital-JSON gains (fewer correct values flagged); examples in fixing drive
the Beers gain (the target format "12"); together they give the best and most stable result. Flights does not move.
