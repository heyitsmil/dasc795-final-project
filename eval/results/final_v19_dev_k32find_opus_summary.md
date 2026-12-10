# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 14:00

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-opus-5-5 (few-shot 32) (find only) | 0.970 | 0.461 | 0.423 | 0.853 | 0.973 | 0.736 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-opus-5-5 (few-shot 32) (find only) | 0.970 | 0.464 | 0.509 | 0.182 | 0.973 | 0.620 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-opus-5-5 (few-shot 32) (find only) | 0.997 | 0.566 | 0.993 | 0.945 | 1.000 | 0.900 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-opus-5-5 (few-shot 32) (find only) | hospital | 0.974 | 0.967 | 151 | 152 | 1.788 | 0 |
| claude-opus-5-5 (few-shot 32) (find only) | flights | 0.742 | 0.334 | 271 | 601 | 0.579 | 0 |
| claude-opus-5-5 (few-shot 32) (find only) | beers | 0.426 | 0.420 | 537 | 545 | 0.690 | 0 |
| claude-opus-5-5 (few-shot 32) (find only) | movies | 0.906 | 0.805 | 287 | 323 | 1.016 | 0 |
| claude-opus-5-5 (few-shot 32) (find only) | hospital_json | 0.987 | 0.961 | 148 | 152 | 1.835 | 0 |

Records evaluated per dataset: [300].
