# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 14:49

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) (fix only) | 0.826 | 0.326 | 0.843 | 0.822 | 0.908 | 0.745 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) (fix only) | 0.826 | 0.328 | 0.969 | 0.188 | 0.908 | 0.644 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) (fix only) | 0.827 | 0.403 | 0.841 | 0.834 | 0.810 | 0.743 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) (fix only) | hospital | 0.740 | 0.934 | 192 | 152 | 0.067 | 0 |
| claude-haiku-5-5 (few-shot 32) (fix only) | flights | 0.852 | 0.201 | 142 | 601 | 0.020 | 0 |
| claude-haiku-5-5 (few-shot 32) (fix only) | beers | 0.974 | 0.743 | 416 | 545 | 0.023 | 0 |
| claude-haiku-5-5 (few-shot 32) (fix only) | movies | 0.944 | 0.728 | 249 | 323 | 0.034 | 0 |
| claude-haiku-5-5 (few-shot 32) (fix only) | hospital_json | 0.877 | 0.941 | 163 | 152 | 0.068 | 0 |

Records evaluated per dataset: [300].
