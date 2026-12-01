# Cleaning evaluation

Prompt version `v14` · 1 run(s) · policy: accept every suggested change · generated 2026-12-01 15:19

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | rayyan | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.822 | 0.323 | 0.393 | 0.000 | 0.798 | 0.616 | 0.492 |
| claude-opus-5-5 | 0.916 | 0.323 | 0.957 | 0.000 | 0.786 | 0.913 | 0.649 |
| claude-sonnet-4-6 | 0.738 | 0.311 | 0.410 | 0.000 | 0.721 | 0.648 | 0.471 |
| gpt-4o | 0.447 | 0.260 | 0.396 | 0.000 | 0.694 | 0.310 | 0.351 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | rayyan | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.822 | 0.326 | 0.937 | 0.000 | 0.021 | 0.792 | 0.483 |
| claude-opus-5-5 | 0.916 | 0.326 | 0.946 | 0.000 | 0.038 | 0.913 | 0.523 |
| claude-sonnet-4-6 | 0.738 | 0.314 | 0.956 | 0.000 | 0.038 | 0.779 | 0.471 |
| gpt-4o | 0.531 | 0.260 | 0.699 | 0.000 | 0.011 | 0.640 | 0.357 |

## Detection F1

| Configuration | hospital | flights | beers | rayyan | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.752 | 0.401 | 0.981 | 0.097 | 0.844 | 0.646 | 0.620 |
| claude-opus-5-5 | 0.997 | 0.405 | 0.994 | 0.104 | 0.882 | 0.997 | 0.730 |
| claude-sonnet-4-6 | 0.804 | 0.503 | 0.976 | 0.091 | 0.779 | 0.719 | 0.645 |
| gpt-4o | 0.405 | 0.403 | 0.969 | 0.125 | 0.558 | 0.451 | 0.485 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | hospital | 0.796 | 0.849 | 162 | 152 | 0.061 | 0 |
| claude-haiku-5-5 | flights | 0.769 | 0.205 | 160 | 601 | 0.018 | 0 |
| claude-haiku-5-5 | beers | 0.398 | 0.387 | 530 | 545 | 0.019 | 0 |
| claude-haiku-5-5 | rayyan | 0.000 | 0.000 | 180 | 285 | 0.029 | 0 |
| claude-haiku-5-5 | movies | 0.923 | 0.703 | 246 | 323 | 0.026 | 0 |
| claude-haiku-5-5 | hospital_json | 0.490 | 0.829 | 257 | 152 | 0.060 | 0 |
| claude-opus-5-5 | hospital | 0.978 | 0.862 | 134 | 152 | 1.746 | 0 |
| claude-opus-5-5 | flights | 0.769 | 0.205 | 160 | 601 | 0.521 | 0 |
| claude-opus-5-5 | beers | 0.970 | 0.945 | 531 | 545 | 0.649 | 0 |
| claude-opus-5-5 | rayyan | 0.000 | 0.000 | 295 | 285 | 1.205 | 0 |
| claude-opus-5-5 | movies | 0.887 | 0.706 | 257 | 323 | 0.866 | 0 |
| claude-opus-5-5 | hospital_json | 0.964 | 0.868 | 137 | 152 | 1.819 | 0 |
| claude-sonnet-4-6 | hospital | 0.702 | 0.776 | 168 | 152 | 1.145 | 0 |
| claude-sonnet-4-6 | flights | 0.730 | 0.198 | 163 | 601 | 0.379 | 0 |
| claude-sonnet-4-6 | beers | 0.413 | 0.407 | 538 | 545 | 0.385 | 0 |
| claude-sonnet-4-6 | rayyan | 0.000 | 0.000 | 223 | 285 | 0.605 | 0 |
| claude-sonnet-4-6 | movies | 0.734 | 0.709 | 312 | 323 | 0.588 | 0 |
| claude-sonnet-4-6 | hospital_json | 0.524 | 0.849 | 246 | 152 | 1.173 | 0 |
| gpt-4o | hospital | 0.329 | 0.697 | 322 | 152 | 0.529 | 0 |
| gpt-4o | flights | 0.701 | 0.160 | 137 | 601 | 0.151 | 0 |
| gpt-4o | beers | 0.397 | 0.395 | 542 | 545 | 0.201 | 0 |
| gpt-4o | rayyan | 0.000 | 0.000 | 139 | 285 | 0.227 | 0 |
| gpt-4o | movies | 0.689 | 0.700 | 328 | 323 | 0.304 | 0 |
| gpt-4o | hospital_json | 0.202 | 0.658 | 494 | 152 | 0.532 | 0 |

Records evaluated per dataset: [300].
