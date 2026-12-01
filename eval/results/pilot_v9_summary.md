# FM selection results

Prompt version `v9` · datasets: hospital, beers · generated 2026-11-30 20:00

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | hospital | beers |
|---|---|---|
| gpt-6.1-sol | 0.168 | 0.981 |
## Tabular data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.871 | 0.542 | 0.985 | 0.575 ± 0.575 | – | 0.575 | 1.000 | 0.000 | 0.2200 | 7.7 |

Best for tabular data: **gpt-6.1-sol** (cheapest eligible; eligible: gpt-6.1-sol)

## Combined (tabular and JSON weighted equally)

| Configuration | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|
| gpt-6.1-sol | 0.575 | 0.575 | 1.000 | 0.2200 | 7.7 |

Eligible: gpt-6.1-sol  
**Selected FM: gpt-6.1-sol** (cheapest eligible)

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
