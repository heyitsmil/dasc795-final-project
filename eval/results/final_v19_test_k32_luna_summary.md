# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 18:04

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) | 0.882 | 0.421 | 0.725 | 0.849 | 0.897 | 0.755 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) | 0.882 | 0.423 | 0.989 | 0.213 | 0.897 | 0.681 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) | 0.939 | 0.607 | 1.000 | 0.883 | 0.941 | 0.874 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) | hospital | 0.930 | 0.838 | 273 | 303 | 0.053 | 0 |
| gpt-6-luna (few-shot 32) | flights | 0.845 | 0.281 | 412 | 1240 | 0.020 | 0 |
| gpt-6-luna (few-shot 32) | beers | 0.731 | 0.720 | 1060 | 1077 | 0.017 | 0 |
| gpt-6-luna (few-shot 32) | movies | 0.947 | 0.769 | 492 | 606 | 0.022 | 0 |
| gpt-6-luna (few-shot 32) | hospital_json | 0.973 | 0.832 | 259 | 303 | 0.053 | 0 |

Records evaluated per dataset: [600].
