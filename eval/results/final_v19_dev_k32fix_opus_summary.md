# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 14:06

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-opus-5-5 (few-shot 32) (fix only) | 0.967 | 0.461 | 0.978 | 0.833 | 0.974 | 0.842 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-opus-5-5 (few-shot 32) (fix only) | 0.967 | 0.464 | 0.972 | 0.186 | 0.974 | 0.713 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-opus-5-5 (few-shot 32) (fix only) | 0.907 | 0.567 | 0.973 | 0.880 | 0.910 | 0.848 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-opus-5-5 (few-shot 32) (fix only) | hospital | 0.973 | 0.961 | 150 | 152 | 2.042 | 0 |
| claude-opus-5-5 (few-shot 32) (fix only) | flights | 0.742 | 0.334 | 271 | 601 | 0.585 | 0 |
| claude-opus-5-5 (few-shot 32) (fix only) | beers | 0.985 | 0.971 | 537 | 545 | 0.714 | 0 |
| claude-opus-5-5 (few-shot 32) (fix only) | movies | 0.979 | 0.725 | 239 | 323 | 0.889 | 0 |
| claude-opus-5-5 (few-shot 32) (fix only) | hospital_json | 0.980 | 0.967 | 150 | 152 | 2.068 | 0 |

Records evaluated per dataset: [300].
