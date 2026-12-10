# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-10 01:44

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) | 0.941 | 0.459 | 0.975 | 0.829 | 0.893 | 0.820 |
| claude-sonnet-5-5 (few-shot 32) | 0.941 | 0.472 | 0.807 | 0.819 | 0.924 | 0.793 |
| claude-opus-5-5 (few-shot 32) | 0.977 | 0.461 | 0.978 | 0.878 | 0.983 | 0.855 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) | 0.941 | 0.462 | 0.969 | 0.296 | 0.893 | 0.712 |
| claude-sonnet-5-5 (few-shot 32) | 0.941 | 0.476 | 0.965 | 0.200 | 0.924 | 0.701 |
| claude-opus-5-5 (few-shot 32) | 0.977 | 0.464 | 0.972 | 0.217 | 0.983 | 0.723 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) | 0.906 | 0.634 | 0.973 | 0.873 | 0.884 | 0.854 |
| claude-sonnet-5-5 (few-shot 32) | 0.798 | 0.567 | 0.840 | 0.906 | 0.483 | 0.719 |
| claude-opus-5-5 (few-shot 32) | 0.997 | 0.566 | 0.993 | 0.910 | 1.000 | 0.893 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) | hospital | 0.935 | 0.947 | 154 | 152 | 0.067 | 0 |
| claude-haiku-5-5 (few-shot 32) | flights | 0.766 | 0.328 | 257 | 601 | 0.022 | 0 |
| claude-haiku-5-5 (few-shot 32) | beers | 0.980 | 0.971 | 540 | 545 | 0.024 | 0 |
| claude-haiku-5-5 (few-shot 32) | movies | 0.927 | 0.749 | 261 | 323 | 0.036 | 0 |
| claude-haiku-5-5 (few-shot 32) | hospital_json | 0.935 | 0.855 | 139 | 152 | 0.068 | 0 |
| claude-sonnet-5-5 (few-shot 32) | hospital | 0.935 | 0.947 | 154 | 152 | 0.990 | 0 |
| claude-sonnet-5-5 (few-shot 32) | flights | 0.804 | 0.334 | 250 | 601 | 0.256 | 0 |
| claude-sonnet-5-5 (few-shot 32) | beers | 0.928 | 0.714 | 419 | 545 | 0.334 | 0 |
| claude-sonnet-5-5 (few-shot 32) | movies | 0.933 | 0.731 | 253 | 323 | 0.465 | 0 |
| claude-sonnet-5-5 (few-shot 32) | hospital_json | 0.890 | 0.961 | 164 | 152 | 1.053 | 0 |
| claude-opus-5-5 (few-shot 32) | hospital | 0.987 | 0.967 | 149 | 152 | 2.050 | 0 |
| claude-opus-5-5 (few-shot 32) | flights | 0.742 | 0.334 | 271 | 601 | 0.632 | 0 |
| claude-opus-5-5 (few-shot 32) | beers | 0.985 | 0.971 | 537 | 545 | 0.726 | 0 |
| claude-opus-5-5 (few-shot 32) | movies | 0.967 | 0.805 | 269 | 323 | 1.196 | 0 |
| claude-opus-5-5 (few-shot 32) | hospital_json | 1.000 | 0.967 | 147 | 152 | 2.090 | 0 |

Records evaluated per dataset: [300].
