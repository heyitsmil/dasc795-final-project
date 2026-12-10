# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 12:15

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-4-carbon | 0.973 | 0.468 | 0.426 | 0.801 | 0.980 | 0.730 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-4-carbon | 0.973 | 0.472 | 0.979 | 0.022 | 0.980 | 0.685 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-4-carbon | 1.000 | 0.567 | 0.989 | 0.893 | 1.000 | 0.890 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gemini-4-carbon | hospital | 0.987 | 0.961 | 148 | 152 | 2.689 | 0 |
| gemini-4-carbon | flights | 0.799 | 0.331 | 249 | 601 | 0.969 | 0 |
| gemini-4-carbon | beers | 0.431 | 0.420 | 531 | 545 | 1.411 | 0 |
| gemini-4-carbon | movies | 0.930 | 0.703 | 244 | 323 | 1.879 | 0 |
| gemini-4-carbon | hospital_json | 1.000 | 0.961 | 146 | 152 | 3.434 | 0 |

Records evaluated per dataset: [300].
