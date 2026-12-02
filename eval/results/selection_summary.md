# FM selection results

Prompt version `v11` · datasets: hospital, flights, beers, rayyan, movies, hospital_json, openfda_grouping · generated 2026-12-01 04:39

Not reported: rayyan, because its clean file reverses day and month in the changed dates and uses conventions the data never shows, so a cleaner without labels can reach at most F1 0.19 (eval/results/rayyan_audit.md). Its rows stay in the runs CSV.

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | hospital | flights* | beers | movies* | hospital_json | openfda_grouping |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.747 | 0.311 | 0.940 | 0.618 | 0.823 | 0.789 |
| claude-haiku-5-5 (no knowledge) | 0.747 | 0.311 | 0.940 | 0.618 | 0.823 | 0.745 |
| claude-sonnet-5-5 | 0.817 | 0.310 | 0.978 | 0.178 | 0.817 | 0.688 |
| claude-opus-5-5 | 0.907 | 0.311 | 0.993 | 0.203 | 0.907 | 0.792 |
| claude-sonnet-4-6 | 0.637 | 0.310 | 0.974 | 0.199 | 0.288 | 0.769 |
| gpt-6-luna | 0.439 | 0.311 | 0.895 | 0.177 | 0.279 | 0.790 |
| gpt-6-luna (no knowledge) | 0.439 | 0.311 | 0.895 | 0.177 | 0.282 | 0.786 |
| gpt-6.1-sol | 0.889 | 0.212 | 0.849 | 0.228 | 0.891 | 0.791 |
| gpt-4o | 0.333 | 0.419 | 0.978 | 0.140 | 0.247 | 0.301 |
| gemini-3.8-flash | 0.997 | 0.311 | 0.979 | 0.206 | 0.997 | 0.777 |
| gemini-3.1-pro | 0.168 | 0.311 | 0.975 | 0.877 | 0.418 | 0.667 |
| rule-baseline | 0.469 | 0.180 | 0.420 | 0.188 | 0.469 | 0.515 |

\* Many errors in these datasets come from conflicting sources and can't be verified from the data alone; they lower every model's scores.

## Json data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.989 | 0.710 | 0.980 | 0.823 ± 0.006 | 0.789 | 0.806 | 1.000 | 0.003 | 0.0260 | 5.0 |
| claude-haiku-5-5 (no knowledge) | 0.989 | 0.710 | 0.980 | 0.823 ± 0.006 | 0.745 | 0.784 | 1.000 | 0.003 | 0.0254 | – |
| claude-sonnet-5-5 | 0.989 | 0.691 | 1.000 | 0.817 | 0.688 | 0.753 | 1.000 | 0.009 | 0.3266 | 4.1 |
| claude-opus-5-5 | 0.995 | 0.831 | 1.000 | 0.907 | 0.792 | 0.850 | 1.000 | 0.000 | 0.9370 | 29.1 |
| claude-sonnet-4-6 | 0.875 | 0.169 | 1.000 | 0.288 | 0.769 | 0.529 | 1.000 | 0.000 | 0.5612 | 35.1 |
| gpt-6-luna | 0.870 | 0.164 | 0.965 | 0.279 ± 0.046 | 0.790 | 0.535 | 0.993 | 0.000 | 0.0157 | 5.7 |
| gpt-6-luna (no knowledge) | 0.870 | 0.166 | 0.976 | 0.282 ± 0.050 | 0.786 | 0.534 | 1.000 | 0.000 | 0.0160 | 13.4 |
| gpt-6.1-sol | 0.994 | 0.804 | 1.000 | 0.891 | 0.791 | 0.841 | 1.000 | 0.000 | 0.3014 | – |
| gpt-4o | 0.874 | 0.146 | 0.816 | 0.247 | 0.301 | 0.274 | 1.000 | 0.009 | 0.2026 | 7.6 |
| gemini-3.8-flash | 1.000 | 0.994 | 1.000 | 0.997 ± 0.000 | 0.777 | 0.887 | 0.929 | 0.000 | 0.2778 | 23.4 |
| gemini-3.1-pro | 0.929 | 0.264 | 1.000 | 0.418 | 0.667 | 0.542 | 0.667 | 0.000 | 1.2601 | 13.8 |
| rule-baseline | 0.973 | 0.459 | 0.480 | 0.469 | 0.515 | 0.492 | – | – | 0.0000 | – |

Best for json data: **gpt-6.1-sol** (cheapest eligible; eligible: gpt-6.1-sol)

## Tabular data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.923 | 0.811 | 0.664 | 0.654 ± 0.283 | – | 0.654 | 1.000 | 0.011 | 0.0187 | 5.5 |
| claude-haiku-5-5 (no knowledge) | 0.923 | 0.811 | 0.664 | 0.654 ± 0.283 | – | 0.654 | 1.000 | 0.011 | 0.0187 | – |
| claude-sonnet-5-5 | 0.922 | 0.873 | 0.564 | 0.571 ± 0.387 | – | 0.571 | 1.000 | 0.002 | 0.2587 | 3.1 |
| claude-opus-5-5 | 0.925 | 0.917 | 0.575 | 0.604 ± 0.404 | – | 0.604 | 1.000 | 0.021 | 0.5798 | 5.1 |
| claude-sonnet-4-6 | 0.911 | 0.660 | 0.579 | 0.530 ± 0.350 | – | 0.530 | 1.000 | 0.039 | 0.3676 | 9.0 |
| gpt-6-luna | 0.898 | 0.709 | 0.521 | 0.455 ± 0.300 | – | 0.455 | 1.000 | 0.005 | 0.0123 | 4.7 |
| gpt-6-luna (no knowledge) | 0.898 | 0.709 | 0.521 | 0.455 ± 0.300 | – | 0.455 | 1.000 | 0.005 | 0.0123 | – |
| gpt-6.1-sol | 0.909 | 0.874 | 0.499 | 0.544 ± 0.375 | – | 0.544 | 1.000 | 0.000 | 0.1905 | – |
| gpt-4o | 0.899 | 0.578 | 0.555 | 0.467 ± 0.360 | – | 0.467 | 1.000 | 0.061 | 0.1891 | 3.3 |
| gemini-3.8-flash | 0.925 | 0.909 | 0.568 | 0.623 ± 0.392 | – | 0.623 | 0.982 | 0.011 | 0.1518 | 19.6 |
| gemini-3.1-pro | 0.873 | 0.739 | 0.746 | 0.583 ± 0.403 | – | 0.583 | 1.000 | 0.000 | 0.5380 | 13.1 |
| rule-baseline | 0.881 | 0.695 | 0.242 | 0.314 ± 0.152 | – | 0.314 | – | – | 0.0000 | – |

Best for tabular data: **claude-haiku-5-5** (cheapest eligible; eligible: claude-haiku-5-5, claude-haiku-5-5 (no knowledge))

## Combined (tabular and JSON weighted equally)

| Configuration | Json score | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.806 | 0.654 | 0.730 | 1.000 | 0.0212 | 5.4 |
| claude-haiku-5-5 (no knowledge) | 0.784 | 0.654 | 0.719 | 1.000 | 0.0210 | – |
| claude-sonnet-5-5 | 0.753 | 0.571 | 0.662 | 1.000 | 0.2813 | 3.5 |
| claude-opus-5-5 | 0.850 | 0.604 | 0.727 | 1.000 | 0.6989 | 6.2 |
| claude-sonnet-4-6 | 0.529 | 0.530 | 0.529 | 1.000 | 0.4321 | 9.8 |
| gpt-6-luna | 0.535 | 0.455 | 0.495 | 0.998 | 0.0134 | 4.8 |
| gpt-6-luna (no knowledge) | 0.534 | 0.455 | 0.495 | 1.000 | 0.0135 | 13.4 |
| gpt-6.1-sol | 0.841 | 0.544 | 0.693 | 1.000 | 0.2275 | – |
| gpt-4o | 0.274 | 0.467 | 0.371 | 1.000 | 0.1936 | 3.3 |
| gemini-3.8-flash | 0.887 | 0.623 | 0.755 | 0.964 | 0.1938 | 20.2 |
| gemini-3.1-pro | 0.542 | 0.583 | 0.563 | 0.889 | 0.7787 | 13.8 |
| rule-baseline | 0.492 | 0.314 | 0.403 | – | 0.0000 | – |

Eligible: claude-haiku-5-5, claude-haiku-5-5 (no knowledge), claude-opus-5-5  
**Selected FM: claude-haiku-5-5 (no knowledge)** (cheapest eligible)

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
