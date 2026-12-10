# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 10:31

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-4-carbon (few-shot 32) | 0.983 | 0.426 | 0.983 | 0.879 | 0.983 | 0.851 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-4-carbon (few-shot 32) | 0.983 | 0.429 | 0.979 | 0.250 | 0.983 | 0.725 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-4-carbon (few-shot 32) | 1.000 | 0.720 | 0.994 | 0.952 | 1.000 | 0.933 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gemini-4-carbon (few-shot 32) | hospital | 1.000 | 0.967 | 147 | 152 | 2.628 | 1 |
| gemini-4-carbon (few-shot 32) | flights | 0.816 | 0.288 | 212 | 601 | 1.158 | 0 |
| gemini-4-carbon (few-shot 32) | beers | 0.996 | 0.971 | 531 | 545 | 1.223 | 0 |
| gemini-4-carbon (few-shot 32) | movies | 0.960 | 0.811 | 273 | 323 | 2.760 | 0 |
| gemini-4-carbon (few-shot 32) | hospital_json | 1.000 | 0.967 | 147 | 152 | 3.587 | 0 |

Records evaluated per dataset: [300].
