# FM selection results

Prompt version `v11` · datasets: hospital, flights, beers, rayyan, movies, hospital_json, openfda_grouping · generated 2026-12-01 04:39

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | hospital | flights* | beers | rayyan | movies* | hospital_json | openfda_grouping |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.747 | 0.311 | 0.940 | 0.162 | 0.618 | 0.823 | 0.789 |
| claude-haiku-5-5 (no knowledge) | 0.747 | 0.311 | 0.940 | 0.162 | 0.618 | 0.823 | 0.745 |
| claude-sonnet-5-5 | 0.817 | 0.310 | 0.978 | 0.092 | 0.178 | 0.817 | 0.688 |
| claude-opus-5-5 | 0.907 | 0.311 | 0.993 | 0.076 | 0.203 | 0.907 | 0.792 |
| claude-sonnet-4-6 | 0.637 | 0.310 | 0.974 | 0.019 | 0.199 | 0.288 | 0.769 |
| gpt-6-luna | 0.439 | 0.311 | 0.895 | 0.034 | 0.177 | 0.279 | 0.790 |
| gpt-6-luna (no knowledge) | 0.439 | 0.311 | 0.895 | 0.034 | 0.177 | 0.282 | 0.786 |
| gpt-6.1-sol | 0.889 | 0.212 | 0.849 | 0.121 | 0.228 | 0.891 | 0.791 |
| gpt-4o | 0.333 | 0.419 | 0.978 | 0.009 | 0.140 | 0.247 | 0.301 |
| gemini-3.8-flash | 0.997 | 0.311 | 0.979 | 0.025 | 0.206 | 0.997 | 0.777 |
| gemini-3.1-pro | 0.168 | 0.311 | 0.975 | 0.020 | 0.877 | 0.418 | 0.667 |
| rule-baseline | 0.469 | 0.180 | 0.420 | 0.006 | 0.188 | 0.469 | 0.515 |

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
| claude-haiku-5-5 | 0.903 | 0.674 | 0.577 | 0.556 ± 0.334 | – | 0.556 | 1.000 | 0.009 | 0.0186 | 5.5 |
| claude-haiku-5-5 (no knowledge) | 0.903 | 0.674 | 0.577 | 0.556 ± 0.334 | – | 0.556 | 1.000 | 0.009 | 0.0186 | – |
| claude-sonnet-5-5 | 0.909 | 0.718 | 0.468 | 0.475 ± 0.397 | – | 0.475 | 1.000 | 0.002 | 0.2509 | 3.2 |
| claude-opus-5-5 | 0.905 | 0.748 | 0.477 | 0.498 ± 0.422 | – | 0.498 | 1.000 | 0.017 | 0.5769 | 5.7 |
| claude-sonnet-4-6 | 0.897 | 0.532 | 0.466 | 0.428 ± 0.379 | – | 0.428 | 1.000 | 0.031 | 0.3569 | 10.2 |
| gpt-6-luna | 0.885 | 0.574 | 0.424 | 0.371 ± 0.318 | – | 0.371 | 1.000 | 0.004 | 0.0119 | 4.7 |
| gpt-6-luna (no knowledge) | 0.885 | 0.574 | 0.424 | 0.371 ± 0.318 | – | 0.371 | 1.000 | 0.004 | 0.0119 | – |
| gpt-6.1-sol | 0.906 | 0.742 | 0.416 | 0.460 ± 0.376 | – | 0.460 | 1.000 | 0.000 | 0.1876 | – |
| gpt-4o | 0.863 | 0.463 | 0.447 | 0.376 ± 0.373 | – | 0.376 | 1.000 | 0.067 | 0.1825 | 3.3 |
| gemini-3.8-flash | 0.916 | 0.739 | 0.458 | 0.504 ± 0.428 | – | 0.504 | 0.986 | 0.009 | 0.1608 | 20.2 |
| gemini-3.1-pro | 0.868 | 0.595 | 0.600 | 0.470 ± 0.430 | – | 0.470 | 1.000 | 0.000 | 0.5489 | 15.7 |
| rule-baseline | 0.884 | 0.560 | 0.194 | 0.252 ± 0.191 | – | 0.252 | – | – | 0.0000 | – |

Best for tabular data: **claude-haiku-5-5** (cheapest eligible; eligible: claude-haiku-5-5, claude-haiku-5-5 (no knowledge))

## Combined (tabular and JSON weighted equally)

| Configuration | Json score | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.806 | 0.556 | 0.681 | 1.000 | 0.0207 | 5.5 |
| claude-haiku-5-5 (no knowledge) | 0.784 | 0.556 | 0.670 | 1.000 | 0.0205 | – |
| claude-sonnet-5-5 | 0.753 | 0.475 | 0.614 | 1.000 | 0.2725 | 3.3 |
| claude-opus-5-5 | 0.850 | 0.498 | 0.674 | 1.000 | 0.6798 | 6.7 |
| claude-sonnet-4-6 | 0.529 | 0.428 | 0.478 | 1.000 | 0.4153 | 10.2 |
| gpt-6-luna | 0.535 | 0.371 | 0.453 | 0.998 | 0.0130 | 4.8 |
| gpt-6-luna (no knowledge) | 0.534 | 0.371 | 0.453 | 1.000 | 0.0131 | 13.4 |
| gpt-6.1-sol | 0.841 | 0.460 | 0.650 | 1.000 | 0.2201 | – |
| gpt-4o | 0.274 | 0.376 | 0.325 | 1.000 | 0.1882 | 3.3 |
| gemini-3.8-flash | 0.887 | 0.504 | 0.695 | 0.969 | 0.1943 | 21.4 |
| gemini-3.1-pro | 0.542 | 0.470 | 0.506 | 0.905 | 0.7521 | 14.8 |
| rule-baseline | 0.492 | 0.252 | 0.372 | – | 0.0000 | – |

Eligible: claude-haiku-5-5, claude-haiku-5-5 (no knowledge), claude-opus-5-5, gpt-6.1-sol  
**Selected FM: claude-haiku-5-5 (no knowledge)** (cheapest eligible)

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
