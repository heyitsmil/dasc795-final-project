# FM selection results

Prompt version `v11` · datasets: hospital, flights, beers, rayyan, movies, hospital_json · generated 2026-12-01 02:09

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | hospital | flights* | beers | rayyan | movies* | hospital_json |
|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.889 | 0.212 | 0.849 | 0.121 | 0.228 | 0.891 |

\* Many errors in these datasets come from conflicting sources and can't be verified from the data alone; they lower every model's scores.

## Json data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.994 | 0.804 | 1.000 | 0.891 | – | 0.891 | 1.000 | 0.000 | 0.3153 | 10.1 |

Best for json data: **gpt-6.1-sol** (no configuration met every condition; highest score chosen (report the trade-off); eligible: none)

## Tabular data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.906 | 0.742 | 0.416 | 0.460 ± 0.376 | – | 0.460 | 1.000 | 0.000 | 0.1876 | 10.1 |

Best for tabular data: **gpt-6.1-sol** (no configuration met every condition; highest score chosen (report the trade-off); eligible: none)

## Combined (tabular and JSON weighted equally)

| Configuration | Json score | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.891 | 0.460 | 0.676 | 1.000 | 0.2089 | 10.1 |

Eligible: none  
**Selected FM: gpt-6.1-sol** (no configuration met every condition; highest score chosen (report the trade-off))

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
