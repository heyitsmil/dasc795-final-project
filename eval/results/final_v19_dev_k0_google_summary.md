# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-09 03:23

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash | 0.963 | 0.472 | 0.182 | 0.799 | 0.963 | 0.676 |
| gemini-3.1-pro | 0.844 | 0.438 | 0.550 | 0.702 | 0.357 | 0.578 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash | 0.963 | 0.475 | 0.895 | 0.022 | 0.963 | 0.664 |
| gemini-3.1-pro | 0.844 | 0.438 | 0.342 | 0.023 | 0.357 | 0.401 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gemini-3.8-flash | 0.997 | 0.567 | 0.839 | 0.847 | 0.997 | 0.849 |
| gemini-3.1-pro | 0.850 | 0.487 | 0.581 | 0.535 | 0.357 | 0.562 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gemini-3.8-flash | hospital | 0.986 | 0.941 | 145 | 152 | 0.445 | 0 |
| gemini-3.8-flash | flights | 0.801 | 0.334 | 251 | 601 | 0.142 | 0 |
| gemini-3.8-flash | beers | 0.213 | 0.160 | 409 | 545 | 0.195 | 0 |
| gemini-3.8-flash | movies | 0.926 | 0.703 | 245 | 323 | 0.258 | 0 |
| gemini-3.8-flash | hospital_json | 0.986 | 0.941 | 145 | 152 | 0.514 | 0 |
| gemini-3.1-pro | hospital | 1.000 | 0.730 | 111 | 152 | 0.482 | 49 |
| gemini-3.1-pro | flights | 0.825 | 0.298 | 217 | 601 | 0.164 | 6 |
| gemini-3.1-pro | beers | 0.907 | 0.395 | 237 | 545 | 0.458 | 2 |
| gemini-3.1-pro | movies | 0.697 | 0.706 | 327 | 323 | 0.587 | 4 |
| gemini-3.1-pro | hospital_json | 1.000 | 0.217 | 33 | 152 | 0.147 | 22 |

Records evaluated per dataset: [300].
