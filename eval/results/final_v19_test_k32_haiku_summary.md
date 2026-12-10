# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 18:05

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) | 0.827 | 0.604 | 0.952 | 0.853 | 0.877 | 0.822 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) | 0.871 | 0.606 | 0.938 | 0.241 | 0.877 | 0.706 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) | 0.817 | 0.730 | 0.989 | 0.906 | 0.926 | 0.874 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 32) | hospital | 0.843 | 0.812 | 292 | 303 | 0.097 | 0 |
| claude-haiku-5-5 (few-shot 32) | flights | 0.795 | 0.487 | 760 | 1240 | 0.023 | 0 |
| claude-haiku-5-5 (few-shot 32) | beers | 0.958 | 0.946 | 1064 | 1077 | 0.027 | 0 |
| claude-haiku-5-5 (few-shot 32) | movies | 0.951 | 0.772 | 492 | 606 | 0.040 | 0 |
| claude-haiku-5-5 (few-shot 32) | hospital_json | 0.923 | 0.835 | 274 | 303 | 0.101 | 0 |

Records evaluated per dataset: [600].
