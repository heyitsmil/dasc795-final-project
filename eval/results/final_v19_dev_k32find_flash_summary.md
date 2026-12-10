# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 14:02

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) (find only) | 0.983 | 0.469 | 0.392 | 0.863 | 0.963 | 0.734 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) (find only) | 0.983 | 0.472 | 0.895 | 0.048 | 0.963 | 0.672 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) (find only) | 0.997 | 0.567 | 0.989 | 0.946 | 1.000 | 0.900 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) (find only) | hospital | 1.000 | 0.967 | 147 | 152 | 0.505 | 0 |
| gemini-3.8-flash (few-shot 32) (find only) | flights | 0.824 | 0.328 | 239 | 601 | 0.162 | 0 |
| gemini-3.8-flash (few-shot 32) (find only) | beers | 0.396 | 0.387 | 533 | 545 | 0.199 | 0 |
| gemini-3.8-flash (few-shot 32) (find only) | movies | 0.966 | 0.780 | 261 | 323 | 0.323 | 0 |
| gemini-3.8-flash (few-shot 32) (find only) | hospital_json | 0.986 | 0.941 | 145 | 152 | 0.494 | 0 |

Records evaluated per dataset: [300].
