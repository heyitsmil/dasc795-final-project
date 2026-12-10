# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 13:57

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) (find only) | 0.862 | 0.321 | 0.191 | 0.824 | 0.938 | 0.627 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) (find only) | 0.930 | 0.323 | 0.907 | 0.206 | 0.938 | 0.661 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) (find only) | 0.886 | 0.505 | 0.999 | 0.897 | 0.958 | 0.849 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gpt-6-luna (few-shot 32) (find only) | hospital | 0.809 | 0.921 | 173 | 152 | 0.032 | 0 |
| gpt-6-luna (few-shot 32) (find only) | flights | 0.762 | 0.203 | 160 | 601 | 0.012 | 0 |
| gpt-6-luna (few-shot 32) (find only) | beers | 0.224 | 0.167 | 406 | 545 | 0.013 | 0 |
| gpt-6-luna (few-shot 32) (find only) | movies | 0.944 | 0.731 | 250 | 323 | 0.017 | 0 |
| gpt-6-luna (few-shot 32) (find only) | hospital_json | 0.986 | 0.895 | 138 | 152 | 0.033 | 0 |

Records evaluated per dataset: [300].
