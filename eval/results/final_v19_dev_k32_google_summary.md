# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 03:24

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) | 0.983 | 0.469 | 0.948 | 0.885 | 0.983 | 0.854 |
| gemini-3.1-pro (few-shot 32) | 0.853 | 0.438 | 0.975 | 0.884 | 0.357 | 0.701 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) | 0.983 | 0.472 | 0.934 | 0.193 | 0.983 | 0.713 |
| gemini-3.1-pro (few-shot 32) | 0.853 | 0.441 | 0.967 | 0.227 | 0.357 | 0.569 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) | 0.997 | 0.567 | 0.989 | 0.946 | 1.000 | 0.900 |
| gemini-3.1-pro (few-shot 32) | 0.994 | 0.679 | 0.991 | 0.910 | 0.545 | 0.824 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gemini-3.8-flash (few-shot 32) | hospital | 1.000 | 0.967 | 147 | 152 | 0.510 | 0 |
| gemini-3.8-flash (few-shot 32) | flights | 0.824 | 0.328 | 239 | 601 | 0.185 | 0 |
| gemini-3.8-flash (few-shot 32) | beers | 0.959 | 0.938 | 533 | 545 | 0.214 | 0 |
| gemini-3.8-flash (few-shot 32) | movies | 0.992 | 0.799 | 260 | 323 | 0.362 | 0 |
| gemini-3.8-flash (few-shot 32) | hospital_json | 1.000 | 0.967 | 147 | 152 | 0.520 | 0 |
| gemini-3.1-pro (few-shot 32) | hospital | 1.000 | 0.743 | 113 | 152 | 1.006 | 79 |
| gemini-3.1-pro (few-shot 32) | flights | 0.729 | 0.313 | 258 | 601 | 0.639 | 1 |
| gemini-3.1-pro (few-shot 32) | beers | 0.987 | 0.963 | 532 | 545 | 0.580 | 2 |
| gemini-3.1-pro (few-shot 32) | movies | 0.981 | 0.805 | 265 | 323 | 0.536 | 7 |
| gemini-3.1-pro (few-shot 32) | hospital_json | 1.000 | 0.217 | 33 | 152 | 0.299 | 50 |

Records evaluated per dataset: [300].
