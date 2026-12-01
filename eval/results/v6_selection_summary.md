# FM selection results

Prompt version `v6` · datasets: hospital, flights, beers, rayyan, movies, hospital_json, openfda_grouping · generated 2026-10-22 13:50

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | hospital | flights* | beers | rayyan | movies* | hospital_json | openfda_grouping |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.275 | 0.193 | 0.484 | 0.406 | 0.168 | 0.686 | 0.789 |
| claude-haiku-5-5 (no knowledge) | 0.275 | 0.193 | 0.484 | 0.406 | 0.168 | 0.686 | 0.745 |
| claude-sonnet-5-5 | 0.268 | 0.211 | 0.792 | 0.092 | 0.214 | 0.685 | 0.688 |
| gpt-6-luna | 0.170 | 0.335 | 0.218 | 0.046 | 0.125 | 0.198 | 0.790 |
| gpt-6-luna (no knowledge) | 0.170 | 0.335 | 0.218 | 0.046 | 0.125 | 0.198 | 0.786 |
| gpt-6.1-sol | 0.870 | 0.064 | 0.337 | 0.110 | 0.181 | 0.876 | 0.791 |
| gemini-3.8-flash | 0.394 | 0.211 | 0.401 | 0.025 | 0.171 | 0.241 | 0.777 |
| gemini-3.1-pro | 0.321 | 0.550 | 0.842 | 0.075 | 0.159 | 0.239 | 0.667 |
| rule-baseline | 0.469 | 0.180 | 0.420 | 0.006 | 0.188 | 0.469 | 0.515 |

\* Many errors in these datasets come from conflicting sources and can't be verified from the data alone; they lower every model's scores.

## Json data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.978 | 0.532 | 0.967 | 0.686 ± 0.030 | 0.789 | 0.737 | 1.000 | 0.000 | 0.0237 | – |
| claude-haiku-5-5 (no knowledge) | 0.978 | 0.532 | 0.967 | 0.686 ± 0.030 | 0.745 | 0.715 | 1.000 | 0.000 | 0.0231 | – |
| claude-sonnet-5-5 | 0.978 | 0.531 | 0.967 | 0.685 | 0.688 | 0.687 | 1.000 | 0.000 | 0.2616 | – |
| gpt-6-luna | 0.801 | 0.110 | 0.961 | 0.198 ± 0.022 | 0.790 | 0.494 | 1.000 | 0.000 | 0.0129 | – |
| gpt-6-luna (no knowledge) | 0.801 | 0.110 | 0.961 | 0.198 ± 0.022 | 0.786 | 0.492 | 1.000 | 0.000 | 0.0130 | – |
| gpt-6.1-sol | 0.993 | 0.796 | 0.974 | 0.876 | 0.791 | 0.833 | 1.000 | 0.000 | 0.2399 | – |
| gemini-3.8-flash | 0.844 | 0.137 | 0.974 | 0.241 ± 0.001 | 0.777 | 0.509 | 0.917 | 0.000 | 0.2913 | 62.7 |
| gemini-3.1-pro | 0.843 | 0.137 | 0.974 | 0.239 | 0.667 | 0.453 | 0.667 | 0.000 | 1.1293 | 77.4 |
| rule-baseline | 0.973 | 0.459 | 0.480 | 0.469 | 0.515 | 0.492 | – | – | 0.0000 | – |

Best for json data: **gpt-6.1-sol** (cheapest eligible; eligible: gpt-6.1-sol)

## Tabular data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.856 | 0.531 | 0.416 | 0.305 ± 0.133 | – | 0.305 | 1.000 | 0.016 | 0.0163 | – |
| claude-haiku-5-5 (no knowledge) | 0.856 | 0.531 | 0.416 | 0.305 ± 0.133 | – | 0.305 | 1.000 | 0.016 | 0.0163 | – |
| claude-sonnet-5-5 | 0.847 | 0.577 | 0.406 | 0.316 ± 0.274 | – | 0.316 | 1.000 | 0.021 | 0.1853 | – |
| gpt-6-luna | 0.846 | 0.558 | 0.277 | 0.179 ± 0.138 | – | 0.179 | 1.000 | 0.000 | 0.0084 | – |
| gpt-6-luna (no knowledge) | 0.846 | 0.558 | 0.277 | 0.179 ± 0.138 | – | 0.179 | 1.000 | 0.000 | 0.0084 | – |
| gpt-6.1-sol | 0.884 | 0.753 | 0.276 | 0.312 ± 0.328 | – | 0.312 | 1.000 | 0.000 | 0.1285 | – |
| gemini-3.8-flash | 0.873 | 0.577 | 0.292 | 0.240 ± 0.154 | – | 0.240 | 1.000 | 0.000 | 0.1721 | – |
| gemini-3.1-pro | 0.869 | 0.466 | 0.478 | 0.389 ± 0.311 | – | 0.389 | 1.000 | 0.024 | 0.3839 | – |
| rule-baseline | 0.884 | 0.560 | 0.194 | 0.252 ± 0.191 | – | 0.252 | – | – | 0.0000 | – |

Best for tabular data: **gemini-3.1-pro** (cheapest eligible; eligible: gemini-3.1-pro)

## Combined (tabular and JSON weighted equally)

| Configuration | Json score | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.737 | 0.305 | 0.521 | 1.000 | 0.0184 | – |
| claude-haiku-5-5 (no knowledge) | 0.715 | 0.305 | 0.510 | 1.000 | 0.0183 | – |
| claude-sonnet-5-5 | 0.687 | 0.316 | 0.501 | 1.000 | 0.2071 | – |
| gpt-6-luna | 0.494 | 0.179 | 0.336 | 1.000 | 0.0097 | – |
| gpt-6-luna (no knowledge) | 0.492 | 0.179 | 0.335 | 1.000 | 0.0098 | – |
| gpt-6.1-sol | 0.833 | 0.312 | 0.573 | 1.000 | 0.1603 | – |
| gemini-3.8-flash | 0.509 | 0.240 | 0.375 | 0.976 | 0.2061 | 62.7 |
| gemini-3.1-pro | 0.453 | 0.389 | 0.421 | 0.905 | 0.5969 | 77.4 |
| rule-baseline | 0.492 | 0.252 | 0.372 | – | 0.0000 | – |

Eligible: gpt-6.1-sol  
**Selected FM: gpt-6.1-sol** (cheapest eligible)

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
