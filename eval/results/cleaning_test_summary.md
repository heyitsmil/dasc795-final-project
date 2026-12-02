# Cleaning evaluation

Prompt version `v16` · 1 run(s) · policy: accept every suggested change · generated 2026-12-02 13:14

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.657 | 0.391 | 0.180 | 0.012 | 0.820 | 0.412 |
| claude-opus-5-5 | 0.850 | 0.605 | 0.855 | 0.820 | 0.845 | 0.795 |
| claude-sonnet-4-6 | 0.628 | 0.567 | 0.396 | 0.769 | 0.363 | 0.545 |
| gpt-4o | 0.364 | 0.553 | 0.063 | 0.525 | 0.538 | 0.409 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.785 | 0.392 | 0.934 | 0.057 | 0.820 | 0.598 |
| claude-opus-5-5 | 0.850 | 0.606 | 0.987 | 0.065 | 0.845 | 0.670 |
| claude-sonnet-4-6 | 0.807 | 0.567 | 0.937 | 0.052 | 0.777 | 0.628 |
| gpt-4o | 0.697 | 0.555 | 0.878 | 0.012 | 0.636 | 0.556 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.716 | 0.524 | 0.853 | 0.848 | 0.858 | 0.760 |
| claude-opus-5-5 | 0.915 | 0.730 | 0.866 | 0.897 | 0.910 | 0.864 |
| claude-sonnet-4-6 | 0.728 | 0.725 | 0.987 | 0.809 | 0.421 | 0.734 |
| gpt-4o | 0.260 | 0.733 | 0.750 | 0.468 | 0.591 | 0.560 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | hospital | 0.564 | 0.785 | 422 | 303 | 0.080 | 0 |
| claude-haiku-5-5 | flights | 0.787 | 0.260 | 409 | 1240 | 0.021 | 0 |
| claude-haiku-5-5 | beers | 0.209 | 0.158 | 813 | 1077 | 0.025 | 0 |
| claude-haiku-5-5 | movies | 0.098 | 0.007 | 41 | 606 | 0.033 | 0 |
| claude-haiku-5-5 | hospital_json | 0.814 | 0.825 | 307 | 303 | 0.083 | 0 |
| claude-opus-5-5 | hospital | 0.851 | 0.848 | 302 | 303 | 2.616 | 0 |
| claude-opus-5-5 | flights | 0.777 | 0.495 | 790 | 1240 | 0.695 | 0 |
| claude-opus-5-5 | beers | 0.994 | 0.750 | 813 | 1077 | 0.754 | 0 |
| claude-opus-5-5 | movies | 0.901 | 0.752 | 506 | 606 | 0.940 | 0 |
| claude-opus-5-5 | hospital_json | 0.852 | 0.838 | 298 | 303 | 2.748 | 0 |
| claude-sonnet-4-6 | hospital | 0.538 | 0.756 | 426 | 303 | 1.675 | 0 |
| claude-sonnet-4-6 | flights | 0.713 | 0.471 | 819 | 1240 | 0.462 | 0 |
| claude-sonnet-4-6 | beers | 0.398 | 0.394 | 1065 | 1077 | 0.462 | 0 |
| claude-sonnet-4-6 | movies | 0.784 | 0.754 | 583 | 606 | 0.708 | 0 |
| claude-sonnet-4-6 | hospital_json | 0.236 | 0.795 | 1023 | 303 | 1.634 | 0 |
| gpt-4o | hospital | 0.241 | 0.739 | 928 | 303 | 0.750 | 0 |
| gpt-4o | flights | 0.678 | 0.467 | 854 | 1240 | 0.189 | 0 |
| gpt-4o | beers | 0.084 | 0.051 | 659 | 1077 | 0.224 | 0 |
| gpt-4o | movies | 0.405 | 0.746 | 1115 | 606 | 0.367 | 0 |
| gpt-4o | hospital_json | 0.443 | 0.686 | 470 | 303 | 0.783 | 0 |

Records evaluated per dataset: [600].
