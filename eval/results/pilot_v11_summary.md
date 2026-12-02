# FM selection results

Prompt version `v11` · datasets: hospital, flights, beers, rayyan, movies, hospital_json · generated 2026-12-01 02:09

Not reported: rayyan, because its clean file reverses day and month in the changed dates and uses conventions the data never shows, so a cleaner without labels can reach at most F1 0.19 (eval/results/rayyan_audit.md). Its rows stay in the runs CSV.

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | hospital | flights* | beers | movies* | hospital_json |
|---|---|---|---|---|---|
| gpt-6.1-sol | 0.889 | 0.212 | 0.849 | 0.228 | 0.891 |

\* Many errors in these datasets come from conflicting sources and can't be verified from the data alone; they lower every model's scores.

## Json data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.994 | 0.804 | 1.000 | 0.891 | – | 0.891 | 1.000 | 0.000 | 0.3153 | 10.1 |

Best for json data: **gpt-6.1-sol** (no configuration met every condition; highest score chosen (report the trade-off); eligible: none)

## Tabular data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.909 | 0.874 | 0.499 | 0.544 ± 0.375 | – | 0.544 | 1.000 | 0.000 | 0.1905 | 8.3 |

Best for tabular data: **gpt-6.1-sol** (cheapest eligible; eligible: gpt-6.1-sol)

## Combined (tabular and JSON weighted equally)

| Configuration | Json score | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.891 | 0.544 | 0.718 | 1.000 | 0.2155 | 10.1 |

Eligible: none  
**Selected FM: gpt-6.1-sol** (no configuration met every condition; highest score chosen (report the trade-off))

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
