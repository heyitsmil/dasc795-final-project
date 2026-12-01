# FM selection results

Prompt version `v7` · datasets: hospital, beers · generated 2026-11-30 18:12

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | hospital | beers |
|---|---|---|
| gpt-6.1-sol | 0.889 | 0.364 |
## Tabular data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.932 | 0.884 | 0.612 | 0.626 ± 0.371 | – | 0.626 | 1.000 | 0.000 | 0.2152 | 6.9 |

Best for tabular data: **gpt-6.1-sol** (cheapest eligible; eligible: gpt-6.1-sol)

## Combined (tabular and JSON weighted equally)

| Configuration | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|
| gpt-6.1-sol | 0.626 | 0.626 | 1.000 | 0.2152 | 6.9 |

Eligible: gpt-6.1-sol  
**Selected FM: gpt-6.1-sol** (cheapest eligible)

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
