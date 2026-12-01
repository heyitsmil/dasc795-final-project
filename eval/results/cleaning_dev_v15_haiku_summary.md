# Cleaning evaluation

Prompt version `v15` · 1 run(s) · policy: accept every suggested change · generated 2026-12-01 15:59

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | rayyan | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.862 | 0.323 | 0.389 | 0.000 | 0.798 | 0.659 | 0.505 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | rayyan | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.862 | 0.326 | 0.927 | 0.000 | 0.021 | 0.840 | 0.496 |

## Detection F1

| Configuration | hospital | flights | beers | rayyan | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.752 | 0.401 | 0.972 | 0.097 | 0.844 | 0.649 | 0.619 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | hospital | 0.809 | 0.921 | 173 | 152 | 0.061 | 0 |
| claude-haiku-5-5 | flights | 0.769 | 0.205 | 160 | 601 | 0.018 | 0 |
| claude-haiku-5-5 | beers | 0.392 | 0.387 | 539 | 545 | 0.019 | 0 |
| claude-haiku-5-5 | rayyan | 0.000 | 0.000 | 180 | 285 | 0.030 | 0 |
| claude-haiku-5-5 | movies | 0.923 | 0.703 | 246 | 323 | 0.027 | 0 |
| claude-haiku-5-5 | hospital_json | 0.515 | 0.914 | 270 | 152 | 0.060 | 0 |

Records evaluated per dataset: [300].
