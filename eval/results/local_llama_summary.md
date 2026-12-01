# FM selection results

Prompt version `v11` · datasets: hospital, flights, beers, rayyan, movies, hospital_json, openfda_grouping · generated 2026-12-01 06:54

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | hospital | flights* | beers | rayyan | movies* | hospital_json | openfda_grouping |
|---|---|---|---|---|---|---|---|
| llama-3.1-8b | 0.186 | 0.520 | 0.828 | 0.010 | 0.126 | 0.156 | 0.000 |

\* Many errors in these datasets come from conflicting sources and can't be verified from the data alone; they lower every model's scores.

## Json data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| llama-3.1-8b | 0.821 | 0.088 | 0.651 | 0.156 | 0.000 | 0.078 | 0.528 | 0.007 | 0.0000 | 216.5 |

Best for json data: **llama-3.1-8b** (no configuration met every condition; highest score chosen (report the trade-off); eligible: none)

## Tabular data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| llama-3.1-8b | 0.834 | 0.327 | 0.485 | 0.334 ± 0.335 | – | 0.334 | 0.941 | 0.060 | 0.0000 | 71.3 |

Best for tabular data: **llama-3.1-8b** (no configuration met every condition; highest score chosen (report the trade-off); eligible: none)

## Combined (tabular and JSON weighted equally)

| Configuration | Json score | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|
| llama-3.1-8b | 0.078 | 0.334 | 0.206 | 0.823 | 0.0000 | 81.0 |

Eligible: none  
**Selected FM: llama-3.1-8b** (no configuration met every condition; highest score chosen (report the trade-off))

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
