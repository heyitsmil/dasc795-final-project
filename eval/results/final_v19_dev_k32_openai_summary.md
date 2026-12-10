# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 03:08

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) | 0.869 | 0.308 | 0.954 | 0.826 | 0.935 | 0.778 |
| gpt-6.1-sol (few-shot 32) | 0.966 | 0.109 | 0.983 | 0.786 | 0.952 | 0.759 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) | 0.937 | 0.311 | 0.979 | 0.225 | 0.935 | 0.677 |
| gpt-6.1-sol (few-shot 32) | 0.966 | 0.110 | 0.979 | 0.047 | 0.952 | 0.611 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) | 0.886 | 0.505 | 0.999 | 0.897 | 0.958 | 0.849 |
| gpt-6.1-sol (few-shot 32) | 0.974 | 0.654 | 0.998 | 0.855 | 0.978 | 0.892 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) | hospital | 0.811 | 0.934 | 175 | 152 | 0.037 | 0 |
| gpt-6-luna (few-shot 32) | flights | 0.896 | 0.186 | 125 | 601 | 0.013 | 0 |
| gpt-6-luna (few-shot 32) | beers | 0.968 | 0.941 | 530 | 545 | 0.014 | 0 |
| gpt-6-luna (few-shot 32) | movies | 0.944 | 0.734 | 251 | 323 | 0.019 | 0 |
| gpt-6-luna (few-shot 32) | hospital_json | 0.929 | 0.941 | 154 | 152 | 0.037 | 0 |
| gpt-6.1-sol (few-shot 32) | hospital | 0.993 | 0.941 | 144 | 152 | 0.643 | 0 |
| gpt-6.1-sol (few-shot 32) | flights | 0.600 | 0.060 | 60 | 601 | 0.196 | 0 |
| gpt-6.1-sol (few-shot 32) | beers | 0.996 | 0.971 | 531 | 545 | 0.228 | 0 |
| gpt-6.1-sol (few-shot 32) | movies | 0.824 | 0.752 | 295 | 323 | 0.342 | 0 |
| gpt-6.1-sol (few-shot 32) | hospital_json | 1.000 | 0.908 | 138 | 152 | 0.672 | 0 |

Records evaluated per dataset: [300].
