# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 03:08

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna | 0.449 | 0.323 | 0.191 | 0.801 | 0.823 | 0.518 |
| gpt-6.1-sol | 0.817 | 0.000 | 0.191 | 0.788 | 0.857 | 0.531 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna | 0.847 | 0.326 | 0.907 | 0.022 | 0.823 | 0.585 |
| gpt-6.1-sol | 0.817 | 0.000 | 0.946 | 0.039 | 0.857 | 0.532 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna | 0.481 | 0.405 | 0.851 | 0.832 | 0.476 | 0.609 |
| gpt-6.1-sol | 0.907 | 0.076 | 0.849 | 0.857 | 0.907 | 0.719 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gpt-6-luna | hospital | 0.301 | 0.888 | 449 | 152 | 0.031 | 0 |
| gpt-6-luna | flights | 0.769 | 0.205 | 160 | 601 | 0.011 | 0 |
| gpt-6-luna | beers | 0.224 | 0.167 | 407 | 545 | 0.013 | 0 |
| gpt-6-luna | movies | 0.930 | 0.703 | 244 | 323 | 0.015 | 0 |
| gpt-6-luna | hospital_json | 0.767 | 0.888 | 176 | 152 | 0.035 | 0 |
| gpt-6.1-sol | hospital | 0.799 | 0.836 | 159 | 152 | 0.542 | 0 |
| gpt-6.1-sol | flights | 0.000 | 0.000 | 30 | 601 | 0.152 | 0 |
| gpt-6.1-sol | beers | 0.224 | 0.167 | 407 | 545 | 0.195 | 0 |
| gpt-6.1-sol | movies | 0.891 | 0.706 | 256 | 323 | 0.245 | 0 |
| gpt-6.1-sol | hospital_json | 0.812 | 0.908 | 170 | 152 | 0.535 | 0 |

Records evaluated per dataset: [300].
