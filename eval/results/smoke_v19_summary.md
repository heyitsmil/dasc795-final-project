# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 02:10

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | beers | Mean |
|---|---|---|
| claude-haiku-5-5 (few-shot 32) | 0.975 | 0.975 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | beers | Mean |
|---|---|---|
| claude-haiku-5-5 (few-shot 32) | 0.969 | 0.969 |

## Detection F1

| Configuration | beers | Mean |
|---|---|---|
| claude-haiku-5-5 (few-shot 32) | 0.973 | 0.973 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) | beers | 0.980 | 0.971 | 540 | 545 | 0.024 | 0 |

Records evaluated per dataset: [300].
