# FM selection results

Prompt version `v10` · datasets: hospital, flights, beers, rayyan, movies, hospital_json · generated 2026-12-01 01:30

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | hospital | flights* | beers | rayyan | movies* | hospital_json |
|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.353 | 0.212 | 0.981 | 0.097 | 0.593 | 0.199 |

\* Many errors in these datasets come from conflicting sources and can't be verified from the data alone; they lower every model's scores.

## Json data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.796 | 0.111 | 1.000 | 0.199 | – | 0.199 | 1.000 | 0.000 | 0.3107 | 11.8 |

Best for json data: **gpt-6.1-sol** (no configuration met every condition; highest score chosen (report the trade-off); eligible: none)

## Tabular data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.891 | 0.548 | 0.594 | 0.447 ± 0.351 | – | 0.447 | 1.000 | 0.000 | 0.1923 | 10.1 |

Best for tabular data: **gpt-6.1-sol** (no configuration met every condition; highest score chosen (report the trade-off); eligible: none)

## Combined (tabular and JSON weighted equally)

| Configuration | Json score | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.199 | 0.447 | 0.323 | 1.000 | 0.2121 | 10.4 |

Eligible: none  
**Selected FM: gpt-6.1-sol** (no configuration met every condition; highest score chosen (report the trade-off))

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
