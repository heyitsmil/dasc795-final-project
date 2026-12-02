# FM selection results

Prompt version `v12` · datasets: hospital, flights, beers, rayyan, movies, hospital_json, openfda_grouping · generated 2026-12-01 06:36

Not reported: rayyan, because its clean file reverses day and month in the changed dates and uses conventions the data never shows, so a cleaner without labels can reach at most F1 0.19 (eval/results/rayyan_audit.md). Its rows stay in the runs CSV.

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | hospital | flights* | beers | movies* | hospital_json | openfda_grouping |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.718 | 0.403 | 0.984 | 0.834 | 0.712 | 0.789 |

\* Many errors in these datasets come from conflicting sources and can't be verified from the data alone; they lower every model's scores.

## Json data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.979 | 0.566 | 0.974 | 0.712 ± 0.084 | 0.789 | 0.750 | 1.000 | 0.000 | 0.0260 | – |

Best for json data: **claude-haiku-5-5** (cheapest eligible; eligible: claude-haiku-5-5)

## Tabular data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.934 | 0.838 | 0.760 | 0.735 ± 0.224 | – | 0.735 | 1.000 | 0.019 | 0.0185 | – |

Best for tabular data: **claude-haiku-5-5** (cheapest eligible; eligible: claude-haiku-5-5)

## Combined (tabular and JSON weighted equally)

| Configuration | Json score | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.750 | 0.735 | 0.742 | 1.000 | 0.0210 | – |

Eligible: claude-haiku-5-5  
**Selected FM: claude-haiku-5-5** (cheapest eligible)

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
