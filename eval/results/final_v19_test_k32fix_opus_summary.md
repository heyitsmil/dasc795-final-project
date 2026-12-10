# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 18:07

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-opus-5-5 (few-shot 32) (fix only) | 0.934 | 0.571 | 0.989 | 0.856 | 0.929 | 0.856 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-opus-5-5 (few-shot 32) (fix only) | 0.934 | 0.572 | 0.987 | 0.217 | 0.929 | 0.728 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-opus-5-5 (few-shot 32) (fix only) | 0.912 | 0.725 | 0.998 | 0.898 | 0.912 | 0.889 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-opus-5-5 (few-shot 32) (fix only) | hospital | 0.989 | 0.884 | 271 | 303 | 3.059 | 0 |
| claude-opus-5-5 (few-shot 32) (fix only) | flights | 0.711 | 0.477 | 831 | 1240 | 0.765 | 0 |
| claude-opus-5-5 (few-shot 32) (fix only) | beers | 0.995 | 0.983 | 1064 | 1077 | 0.830 | 0 |
| claude-opus-5-5 (few-shot 32) (fix only) | movies | 0.969 | 0.767 | 480 | 606 | 1.009 | 0 |
| claude-opus-5-5 (few-shot 32) (fix only) | hospital_json | 0.982 | 0.881 | 272 | 303 | 3.083 | 0 |

Records evaluated per dataset: [600].
