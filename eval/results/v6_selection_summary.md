# FM selection results

Prompt version `v6` · datasets: hospital, flights, beers, rayyan, movies, hospital_json, openfda_grouping · generated 2026-10-22 13:50

Not reported: rayyan, because its clean file reverses day and month in the changed dates and uses conventions the data never shows, so a cleaner without labels can reach at most F1 0.19 (eval/results/rayyan_audit.md). Its rows stay in the runs CSV.

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | hospital | flights* | beers | movies* | hospital_json | openfda_grouping |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.275 | 0.193 | 0.484 | 0.168 | 0.686 | 0.789 |
| claude-haiku-5-5 (no knowledge) | 0.275 | 0.193 | 0.484 | 0.168 | 0.686 | 0.745 |
| claude-sonnet-5-5 | 0.268 | 0.211 | 0.792 | 0.214 | 0.685 | 0.688 |
| gpt-6-luna | 0.170 | 0.335 | 0.218 | 0.125 | 0.198 | 0.790 |
| gpt-6-luna (no knowledge) | 0.170 | 0.335 | 0.218 | 0.125 | 0.198 | 0.786 |
| gpt-6.1-sol | 0.870 | 0.064 | 0.337 | 0.181 | 0.876 | 0.791 |
| gemini-3.8-flash | 0.394 | 0.211 | 0.401 | 0.171 | 0.241 | 0.777 |
| gemini-3.1-pro | 0.321 | 0.550 | 0.842 | 0.159 | 0.239 | 0.667 |
| rule-baseline | 0.469 | 0.180 | 0.420 | 0.188 | 0.469 | 0.515 |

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
| claude-haiku-5-5 | 0.856 | 0.582 | 0.382 | 0.280 ± 0.136 | – | 0.280 | 1.000 | 0.020 | 0.0157 | – |
| claude-haiku-5-5 (no knowledge) | 0.856 | 0.582 | 0.382 | 0.280 ± 0.136 | – | 0.280 | 1.000 | 0.020 | 0.0157 | – |
| claude-sonnet-5-5 | 0.874 | 0.705 | 0.469 | 0.371 ± 0.282 | – | 0.371 | 1.000 | 0.026 | 0.1811 | – |
| gpt-6-luna | 0.833 | 0.670 | 0.339 | 0.212 ± 0.133 | – | 0.212 | 1.000 | 0.000 | 0.0084 | – |
| gpt-6-luna (no knowledge) | 0.833 | 0.670 | 0.339 | 0.212 ± 0.133 | – | 0.212 | 1.000 | 0.000 | 0.0084 | – |
| gpt-6.1-sol | 0.881 | 0.887 | 0.327 | 0.363 ± 0.356 | – | 0.363 | 1.000 | 0.000 | 0.1247 | – |
| gemini-3.8-flash | 0.870 | 0.710 | 0.361 | 0.294 ± 0.118 | – | 0.294 | 1.000 | 0.000 | 0.1620 | – |
| gemini-3.1-pro | 0.891 | 0.567 | 0.572 | 0.468 ± 0.296 | – | 0.468 | 1.000 | 0.030 | 0.3742 | – |
| rule-baseline | 0.881 | 0.695 | 0.242 | 0.314 ± 0.152 | – | 0.314 | – | – | 0.0000 | – |

Best for tabular data: **gemini-3.1-pro** (cheapest eligible; eligible: gemini-3.1-pro)

## Combined (tabular and JSON weighted equally)

| Configuration | Json score | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.737 | 0.280 | 0.509 | 1.000 | 0.0184 | – |
| claude-haiku-5-5 (no knowledge) | 0.715 | 0.280 | 0.498 | 1.000 | 0.0182 | – |
| claude-sonnet-5-5 | 0.687 | 0.371 | 0.529 | 1.000 | 0.2079 | – |
| gpt-6-luna | 0.494 | 0.212 | 0.353 | 1.000 | 0.0099 | – |
| gpt-6-luna (no knowledge) | 0.492 | 0.212 | 0.352 | 1.000 | 0.0100 | – |
| gpt-6.1-sol | 0.833 | 0.363 | 0.598 | 1.000 | 0.1631 | – |
| gemini-3.8-flash | 0.509 | 0.294 | 0.402 | 0.972 | 0.2051 | 62.7 |
| gemini-3.1-pro | 0.453 | 0.468 | 0.461 | 0.889 | 0.6259 | 77.4 |
| rule-baseline | 0.492 | 0.314 | 0.403 | – | 0.0000 | – |

Eligible: gpt-6.1-sol  
**Selected FM: gpt-6.1-sol** (cheapest eligible)

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
