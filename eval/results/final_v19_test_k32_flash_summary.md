# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 18:34

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) | 0.925 | 0.605 | 0.903 | 0.914 | 0.918 | 0.853 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) | 0.925 | 0.607 | 0.871 | 0.112 | 0.918 | 0.687 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) | 0.985 | 0.730 | 0.913 | 0.953 | 0.978 | 0.912 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) | hospital | 1.000 | 0.861 | 261 | 303 | 0.771 | 0 |
| gemini-3.8-flash (few-shot 32) | flights | 0.799 | 0.487 | 756 | 1240 | 0.232 | 0 |
| gemini-3.8-flash (few-shot 32) | beers | 0.994 | 0.827 | 896 | 1077 | 0.242 | 0 |
| gemini-3.8-flash (few-shot 32) | movies | 0.998 | 0.843 | 512 | 606 | 0.346 | 0 |
| gemini-3.8-flash (few-shot 32) | hospital_json | 1.000 | 0.848 | 257 | 303 | 0.834 | 0 |

Records evaluated per dataset: [600].
