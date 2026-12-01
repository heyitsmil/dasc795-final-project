# FM selection results

Prompt version `v13` · datasets: hospital, flights, beers, rayyan, movies, hospital_json, openfda_grouping · generated 2026-12-01 11:24

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | hospital | flights* | beers | rayyan | movies* | hospital_json | openfda_grouping |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 8) | 0.722 | 0.403 | 0.989 | 0.147 | 0.853 | 0.751 | 0.789 |

\* Many errors in these datasets come from conflicting sources and can't be verified from the data alone; they lower every model's scores.

## Json data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 8) | 0.983 | 0.615 | 0.974 | 0.751 ± 0.061 | 0.789 | 0.770 | 1.000 | 0.000 | 0.0261 | 4.6 |

Best for json data: **claude-haiku-5-5 (few-shot 8)** (cheapest eligible; eligible: claude-haiku-5-5 (few-shot 8))

## Tabular data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 8) | 0.919 | 0.708 | 0.640 | 0.623 ± 0.319 | – | 0.623 | 1.000 | 0.014 | 0.0186 | 4.7 |

Best for tabular data: **claude-haiku-5-5 (few-shot 8)** (cheapest eligible; eligible: claude-haiku-5-5 (few-shot 8))

## Combined (tabular and JSON weighted equally)

| Configuration | Json score | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 (few-shot 8) | 0.770 | 0.623 | 0.697 | 1.000 | 0.0207 | 4.6 |

Eligible: claude-haiku-5-5 (few-shot 8)  
**Selected FM: claude-haiku-5-5 (few-shot 8)** (cheapest eligible)

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
