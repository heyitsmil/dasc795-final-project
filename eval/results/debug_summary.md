# FM selection results

Prompt version `v5` · datasets: debug · generated 2026-10-22 07:41

## Tabular data

| Configuration | F1 | Precision | Recall | Recall (syntactic) | Recall (semantic) | Grouping: semantic | Grouping: synonyms | Schema-valid | Hallucinated | Cost / dataset (USD) | Median latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 0.877 | 0.862 | 0.893 | 0.964 | 0.759 | – | – | 1.000 | 0.000 | 0.0138 | 5.8 |
| gpt-6-luna | 0.964 | 0.964 | 0.964 | 0.964 | 0.966 | – | – | 1.000 | 0.000 | 0.0084 | 6.4 |
| gemini-3.8-flash | 0.982 | 1.000 | 0.964 | 0.964 | 0.966 | – | – | 1.000 | 0.000 | 0.1937 | 15.6 |
| rule-baseline | 0.552 | 1.000 | 0.381 | 0.436 | 0.276 | – | – | – | – | 0.0000 | – |

Eligible: gpt-6-luna  
**Selected for tabular: gpt-6-luna** (cheapest eligible)

## Decision rule

Applied to each format separately: the cheapest configuration whose detection F1 is within 0.05 of the best on that format and whose semantic grouping recovery (synonyms, alternative forms, misplaced values; injected data and openFDA harmonised names) is within 0.05 of the best, with schema-valid rate >= 0.95 and median latency <= 10.0 s. Detection F1 and grouping come from different datasets (grouping is only measurable where the correct groups are known). Cost includes both detection and grouping calls.
