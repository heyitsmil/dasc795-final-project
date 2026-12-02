# Cleaning evaluation

Prompt version `v15` · 1 run(s) · policy: accept every suggested change · generated 2026-12-01 16:14

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

Not reported: rayyan, because its clean file reverses day and month in the changed dates and uses conventions the data never shows, so a cleaner without labels can reach at most F1 0.19 (eval/results/rayyan_audit.md). Its rows stay in the runs CSV.

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-sonnet-4-6 | 0.842 | 0.311 | 0.408 | 0.721 | 0.707 | 0.598 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-sonnet-4-6 | 0.842 | 0.314 | 0.949 | 0.038 | 0.849 | 0.598 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-sonnet-4-6 | 0.804 | 0.503 | 0.971 | 0.779 | 0.719 | 0.755 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-sonnet-4-6 | hospital | 0.781 | 0.914 | 178 | 152 | 1.155 | 0 |
| claude-sonnet-4-6 | flights | 0.730 | 0.198 | 163 | 601 | 0.383 | 0 |
| claude-sonnet-4-6 | beers | 0.408 | 0.407 | 544 | 545 | 0.395 | 0 |
| claude-sonnet-4-6 | movies | 0.734 | 0.709 | 312 | 323 | 0.598 | 0 |
| claude-sonnet-4-6 | hospital_json | 0.571 | 0.928 | 247 | 152 | 1.183 | 0 |

Records evaluated per dataset: [300].
