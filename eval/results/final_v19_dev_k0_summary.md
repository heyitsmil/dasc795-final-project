# Cleaning evaluation

Prompt version `v19` · 1 run(s) · policy: accept every suggested change · generated 2026-12-10 01:44

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.837 | 0.307 | 0.231 | 0.802 | 0.819 | 0.599 |
| claude-sonnet-5-5 | 0.844 | 0.472 | 0.210 | 0.783 | 0.899 | 0.642 |
| claude-opus-5-5 | 0.950 | 0.461 | 0.245 | 0.779 | 0.872 | 0.661 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.837 | 0.309 | 0.269 | 0.063 | 0.819 | 0.460 |
| claude-sonnet-5-5 | 0.844 | 0.475 | 0.252 | 0.019 | 0.899 | 0.498 |
| claude-opus-5-5 | 0.950 | 0.464 | 0.295 | 0.019 | 0.872 | 0.520 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.827 | 0.403 | 0.841 | 0.834 | 0.810 | 0.743 |
| claude-sonnet-5-5 | 0.817 | 0.567 | 0.821 | 0.838 | 0.869 | 0.782 |
| claude-opus-5-5 | 0.997 | 0.567 | 0.860 | 0.880 | 0.910 | 0.843 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | hospital | 0.772 | 0.914 | 180 | 152 | 0.058 | 0 |
| claude-haiku-5-5 | flights | 0.803 | 0.190 | 142 | 601 | 0.018 | 0 |
| claude-haiku-5-5 | beers | 0.305 | 0.185 | 331 | 545 | 0.021 | 0 |
| claude-haiku-5-5 | movies | 0.923 | 0.709 | 248 | 323 | 0.030 | 0 |
| claude-haiku-5-5 | hospital_json | 0.737 | 0.921 | 190 | 152 | 0.060 | 0 |
| claude-sonnet-5-5 | hospital | 0.765 | 0.941 | 187 | 152 | 0.835 | 0 |
| claude-sonnet-5-5 | flights | 0.801 | 0.334 | 251 | 601 | 0.224 | 0 |
| claude-sonnet-5-5 | beers | 0.283 | 0.167 | 322 | 545 | 0.276 | 0 |
| claude-sonnet-5-5 | movies | 0.883 | 0.703 | 257 | 323 | 0.363 | 0 |
| claude-sonnet-5-5 | hospital_json | 0.861 | 0.941 | 166 | 152 | 0.880 | 0 |
| claude-opus-5-5 | hospital | 0.972 | 0.928 | 145 | 152 | 1.801 | 0 |
| claude-opus-5-5 | flights | 0.742 | 0.334 | 271 | 601 | 0.527 | 0 |
| claude-opus-5-5 | beers | 0.338 | 0.193 | 311 | 545 | 0.683 | 0 |
| claude-opus-5-5 | movies | 0.873 | 0.703 | 260 | 323 | 0.811 | 0 |
| claude-opus-5-5 | hospital_json | 0.812 | 0.941 | 176 | 152 | 1.811 | 0 |

Records evaluated per dataset: [300].
