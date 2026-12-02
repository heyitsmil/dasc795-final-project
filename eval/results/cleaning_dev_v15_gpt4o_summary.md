# Cleaning evaluation

Prompt version `v15` · 1 run(s) · policy: accept every suggested change · generated 2026-12-01 16:14

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

Not reported: rayyan, because its clean file reverses day and month in the changed dates and uses conventions the data never shows, so a cleaner without labels can reach at most F1 0.19 (eval/results/rayyan_audit.md). Its rows stay in the runs CSV.

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-4o | 0.504 | 0.337 | 0.396 | 0.694 | 0.345 | 0.455 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-4o | 0.584 | 0.337 | 0.699 | 0.011 | 0.702 | 0.466 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-4o | 0.438 | 0.497 | 0.969 | 0.558 | 0.458 | 0.584 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gpt-4o | hospital | 0.366 | 0.809 | 336 | 152 | 0.535 | 0 |
| gpt-4o | flights | 0.657 | 0.226 | 207 | 601 | 0.155 | 0 |
| gpt-4o | beers | 0.397 | 0.395 | 542 | 545 | 0.206 | 0 |
| gpt-4o | movies | 0.689 | 0.700 | 328 | 323 | 0.309 | 0 |
| gpt-4o | hospital_json | 0.225 | 0.737 | 497 | 152 | 0.539 | 0 |

Records evaluated per dataset: [300].
