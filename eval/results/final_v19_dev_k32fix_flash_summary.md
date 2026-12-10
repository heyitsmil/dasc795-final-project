# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 14:10

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) (fix only) | 0.977 | 0.469 | 0.841 | 0.816 | 0.977 | 0.816 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) (fix only) | 0.977 | 0.472 | 0.967 | 0.000 | 0.977 | 0.679 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) (fix only) | 0.997 | 0.567 | 0.839 | 0.847 | 0.997 | 0.849 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) (fix only) | hospital | 0.987 | 0.967 | 149 | 152 | 0.560 | 0 |
| gemini-3.8-flash (few-shot 32) (fix only) | flights | 0.824 | 0.328 | 239 | 601 | 0.172 | 0 |
| gemini-3.8-flash (few-shot 32) (fix only) | beers | 0.980 | 0.736 | 409 | 545 | 0.196 | 0 |
| gemini-3.8-flash (few-shot 32) (fix only) | movies | 0.978 | 0.700 | 231 | 323 | 0.309 | 0 |
| gemini-3.8-flash (few-shot 32) (fix only) | hospital_json | 0.987 | 0.967 | 149 | 152 | 0.559 | 0 |

Records evaluated per dataset: [300].
