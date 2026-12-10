# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 14:01

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) (fix only) | 0.818 | 0.308 | 0.818 | 0.824 | 0.835 | 0.721 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) (fix only) | 0.878 | 0.311 | 0.979 | 0.174 | 0.835 | 0.635 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) (fix only) | 0.694 | 0.405 | 0.852 | 0.841 | 0.328 | 0.624 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) (fix only) | hospital | 0.720 | 0.947 | 200 | 152 | 0.037 | 0 |
| gpt-6-luna (few-shot 32) (fix only) | flights | 0.896 | 0.186 | 125 | 601 | 0.012 | 0 |
| gpt-6-luna (few-shot 32) (fix only) | beers | 0.958 | 0.714 | 406 | 545 | 0.012 | 0 |
| gpt-6-luna (few-shot 32) (fix only) | movies | 0.955 | 0.725 | 245 | 323 | 0.015 | 0 |
| gpt-6-luna (few-shot 32) (fix only) | hospital_json | 0.768 | 0.914 | 181 | 152 | 0.042 | 0 |

Records evaluated per dataset: [300].
