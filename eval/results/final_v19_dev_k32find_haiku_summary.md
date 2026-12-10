# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 14:45

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) (find only) | 0.912 | 0.321 | 0.450 | 0.031 | 0.912 | 0.525 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) (find only) | 0.912 | 0.323 | 0.269 | 0.056 | 0.912 | 0.494 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) (find only) | 0.909 | 0.404 | 0.973 | 0.873 | 0.944 | 0.821 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) (find only) | hospital | 0.874 | 0.954 | 166 | 152 | 0.059 | 0 |
| claude-haiku-5-5 (few-shot 32) (find only) | flights | 0.762 | 0.203 | 160 | 601 | 0.020 | 0 |
| claude-haiku-5-5 (few-shot 32) (find only) | beers | 0.494 | 0.413 | 455 | 545 | 0.023 | 0 |
| claude-haiku-5-5 (few-shot 32) (find only) | movies | 0.036 | 0.028 | 251 | 323 | 0.032 | 0 |
| claude-haiku-5-5 (few-shot 32) (find only) | hospital_json | 0.874 | 0.954 | 166 | 152 | 0.060 | 0 |

Records evaluated per dataset: [300].
