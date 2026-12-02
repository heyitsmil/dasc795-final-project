# Cleaning evaluation

Prompt version `v16` · 1 run(s) · policy: accept every suggested change · generated 2026-12-01 21:56

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | flights | Mean |
|---|---|---|
| claude-haiku-5-5 | 0.323 | 0.323 |
| claude-opus-5-5 | 0.465 | 0.465 |
| claude-sonnet-4-6 | 0.311 | 0.311 |
| gpt-4o | 0.424 | 0.424 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | flights | Mean |
|---|---|---|
| claude-haiku-5-5 | 0.326 | 0.326 |
| claude-opus-5-5 | 0.469 | 0.469 |
| claude-sonnet-4-6 | 0.314 | 0.314 |
| gpt-4o | 0.424 | 0.424 |

## Detection F1

| Configuration | flights | Mean |
|---|---|---|
| claude-haiku-5-5 | 0.401 | 0.401 |
| claude-opus-5-5 | 0.567 | 0.567 |
| claude-sonnet-4-6 | 0.503 | 0.503 |
| gpt-4o | 0.565 | 0.565 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | flights | 0.769 | 0.205 | 160 | 601 | 0.019 | 0 |
| claude-opus-5-5 | flights | 0.764 | 0.334 | 263 | 601 | 0.552 | 0 |
| claude-sonnet-4-6 | flights | 0.730 | 0.198 | 163 | 601 | 0.395 | 0 |
| gpt-4o | flights | 0.729 | 0.299 | 247 | 601 | 0.159 | 0 |

Records evaluated per dataset: [300].
