# FM selection results

Prompt version `v19` · datasets: injected_csv, injected_json, openfda_grouping · generated 2026-12-09 17:20

## Per dataset (detection F1; grouping accuracy for openFDA)

| Configuration | injected_csv | injected_json | openfda_grouping |
|---|---|---|---|
| claude-haiku-5-5 | 0.893 | 0.939 | 0.789 |
| claude-opus-5-5 | 0.956 | 0.552 | 0.777 |
| gpt-6-luna | 0.917 | 0.886 | 0.789 |
| gemini-3.8-flash | 0.910 | 0.915 | 0.774 |
| rule-baseline | 0.772 | 0.814 | 0.515 |
## Json data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.993 | 0.968 | 0.910 | 0.939 | 0.894 | 0.916 | 1.000 | 0.042 | 0.0249 | – |
| claude-opus-5-5 | 0.916 | 0.393 | 0.930 | 0.552 | 0.887 | 0.720 | 1.000 | 0.090 | 0.9162 | – |
| gpt-6-luna | 0.989 | 1.000 | 0.796 | 0.886 | 0.894 | 0.890 | 1.000 | 0.081 | 0.0132 | – |
| gemini-3.8-flash | 0.991 | 0.983 | 0.856 | 0.915 | 0.763 | 0.839 | 0.964 | 0.101 | 0.3415 | 4.7 |
| rule-baseline | 0.983 | 1.000 | 0.687 | 0.814 | 0.749 | 0.782 | – | – | 0.0000 | – |

Best for json data: **gpt-6-luna** (cheapest eligible; eligible: claude-haiku-5-5, gpt-6-luna)

## Tabular data

| Configuration | Accuracy | Precision | Recall | F1 | Grouping accuracy | Format score | Valid JSON | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.988 | 0.874 | 0.912 | 0.893 | 0.999 | 0.946 | 1.000 | 0.000 | 0.0239 | – |
| claude-opus-5-5 | 0.995 | 0.965 | 0.946 | 0.956 | 0.999 | 0.977 | 1.000 | 0.013 | 0.7809 | – |
| gpt-6-luna | 0.991 | 0.983 | 0.859 | 0.917 | 0.999 | 0.958 | 1.000 | 0.000 | 0.0147 | – |
| gemini-3.8-flash | 0.991 | 0.994 | 0.839 | 0.910 | 0.999 | 0.955 | 0.960 | 0.000 | 0.3437 | – |
| rule-baseline | 0.979 | 1.000 | 0.629 | 0.772 | 0.985 | 0.879 | – | – | 0.0000 | – |

Best for tabular data: **gpt-6-luna** (cheapest eligible; eligible: claude-haiku-5-5, claude-opus-5-5, gpt-6-luna, gemini-3.8-flash)

## Combined (tabular and JSON weighted equally)

| Configuration | Json score | Tabular score | Combined | Valid JSON | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.916 | 0.946 | 0.931 | 1.000 | 0.0246 | – |
| claude-opus-5-5 | 0.720 | 0.977 | 0.849 | 1.000 | 0.8711 | – |
| gpt-6-luna | 0.890 | 0.958 | 0.924 | 1.000 | 0.0137 | – |
| gemini-3.8-flash | 0.839 | 0.955 | 0.897 | 0.963 | 0.3422 | 4.7 |
| rule-baseline | 0.782 | 0.879 | 0.830 | – | 0.0000 | – |

Eligible: claude-haiku-5-5, gpt-6-luna, gemini-3.8-flash  
**Selected FM: gpt-6-luna** (cheapest eligible)

## Decision rule

Fixed before running. Format score: tabular = mean detection F1; JSON = mean of detection F1 (Hospital-JSON) and grouping accuracy (openFDA). Combined = mean of the format scores. The selected FM is the cheapest configuration whose combined score is within 0.05 of the best, with valid-JSON rate >= 0.95 and median latency <= 10.0 s. Configurations that didn't run every format have no combined score. The best configuration per format is reported as well. Cost includes detection and grouping calls.
