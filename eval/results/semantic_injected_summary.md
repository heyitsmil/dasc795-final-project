# FM selection results

Prompt version `v16` · datasets: injected_csv, injected_json · generated 2026-12-02 15:34

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | injected_csv | injected_json |
|---|---|---|
| claude-haiku-5-5 | 0.941 | 0.969 |
| claude-opus-5-5 | 0.970 | 0.955 |
| rule-baseline | 0.772 | 0.814 |
## Json data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.997 | 1.000 | 0.940 | 0.969 | 0.998 | 0.984 | 1.000 | 0.069 | 0.0258 | – |
| claude-opus-5-5 | 0.995 | 0.960 | 0.950 | 0.955 | 0.998 | 0.977 | 1.000 | 0.041 | 0.8738 | 6.1 |
| rule-baseline | 0.983 | 1.000 | 0.687 | 0.814 | 0.984 | 0.899 | – | – | 0.0000 | – |

Best for json data: **claude-haiku-5-5** (cheapest eligible; eligible: claude-haiku-5-5, claude-opus-5-5)

## Tabular data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.994 | 0.995 | 0.893 | 0.941 | 0.999 | 0.970 | 1.000 | 0.000 | 0.0235 | – |
| claude-opus-5-5 | 0.997 | 0.995 | 0.946 | 0.970 | 0.999 | 0.985 | 1.000 | 0.000 | 0.8042 | 5.4 |
| rule-baseline | 0.979 | 1.000 | 0.629 | 0.772 | 0.985 | 0.879 | – | – | 0.0000 | – |

Best for tabular data: **claude-haiku-5-5** (cheapest eligible; eligible: claude-haiku-5-5, claude-opus-5-5)

## Combined (tabular and JSON weighted equally)

| Configuration | Json score | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.984 | 0.970 | 0.977 | 1.000 | 0.0246 | – |
| claude-opus-5-5 | 0.977 | 0.985 | 0.981 | 1.000 | 0.8390 | 5.8 |
| rule-baseline | 0.899 | 0.879 | 0.889 | – | 0.0000 | – |

Eligible: claude-haiku-5-5, claude-opus-5-5  
**Selected FM: claude-haiku-5-5** (cheapest eligible)

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
