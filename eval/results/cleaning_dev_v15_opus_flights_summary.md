# Cleaning evaluation

Prompt version `v15` · 1 run(s) · policy: accept every suggested change · generated 2026-12-01 15:59

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | flights | Mean |
|---|---|---|
| claude-opus-5-5 | 0.392 | 0.392 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | flights | Mean |
|---|---|---|
| claude-opus-5-5 | 0.395 | 0.395 |

## Detection F1

| Configuration | flights | Mean |
|---|---|---|
| claude-opus-5-5 | 0.499 | 0.499 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | flights | 0.720 | 0.270 | 225 | 601 | 0.530 | 0 |

Records evaluated per dataset: [300].
