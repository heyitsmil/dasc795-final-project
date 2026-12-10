# Recommendation usefulness (analyst decisions in the app)

89 logged events from 1 dataset x model session(s); 48 decisions on recommended fixes. Source: logs/decisions.jsonl.

**Overall:** 85% accepted as suggested, 15% modified, 0% rejected (kept in some form: 100%).

### By model

| Model | Decisions | Accepted | Modified | Rejected | Kept (acc. + mod.) |
|---|---|---|---|---|---|
| gemini-3.8-flash | 48 | 85% | 15% | 0% | 100% |

### By issue type

| Issue type | Decisions | Accepted | Modified | Rejected | Kept (acc. + mod.) |
|---|---|---|---|---|---|
| missing_value | 13 | 77% | 23% | 0% | 100% |
| disguised_missing | 13 | 100% | 0% | 0% | 100% |
| typo_variant | 9 | 100% | 0% | 0% | 100% |
| whitespace_or_case | 6 | 100% | 0% | 0% | 100% |
| multiple_values | 3 | 0% | 100% | 0% | 100% |
| format_inconsistency | 2 | 50% | 50% | 0% | 100% |
| cross_field_violation | 1 | 100% | 0% | 0% | 100% |
| duplicate_record | 1 | 100% | 0% | 0% | 100% |

### By dataset

| Dataset | Decisions | Accepted | Modified | Rejected | Kept (acc. + mod.) |
|---|---|---|---|---|---|
| PetNames | 48 | 85% | 15% | 0% | 100% |

### Learning from feedback (observational: later suggestions are about other issues)

| Suggestion made | Decisions | Accepted | Modified | Rejected | Kept (acc. + mod.) |
|---|---|---|---|---|---|
| no earlier feedback | 24 | 88% | 12% | 0% | 100% |
| after feedback | 24 | 83% | 17% | 0% | 100% |

### How the analyst modified suggestions

- operation changed (flag_only -> set_null): 7

### Time spent

| Round | Total (min) | Waiting for the model | Reviewing | Issues | Model calls |
|---|---|---|---|---|---|
| PetNames / gemini-3.8-flash / round 1 | 30.6 | 18.0 | 12.6 | 24 | 44 |
| PetNames / gemini-3.8-flash / round 2 | 25.4 | 16.2 | 9.2 | 11 | 31 |
| PetNames / gemini-3.8-flash / round 3 | 12.7 | 8.6 | 4.1 | 9 | 21 |
| PetNames / gemini-3.8-flash / round 4 | 21.1 | 16.3 | 4.8 | 4 | 24 |
| PetNames / gemini-3.8-flash / round 5 | 68.2 | 61.6 | 6.6 | 24 | 84 |
| **All rounds** | 158.0 | 120.7 | 37.3 | 72 | 204 |

Each Find issues run is a round. Only active time counts: model calls, and gaps of at most 5 minutes between the analyst's actions; longer gaps are breaks. Model calls include grouping and "why" questions when the call log is given.

### Excluded

- 2026-12-09T21:52:21 to 2026-12-09T22:19:59: third breed grouping, interrupted by the provider's monthly spending cap (429); redone after the app stopped on provider errors

### Other review steps

- Questions asked ("Why?"): 5; comments: 0; rejections with a reason: 0
- Re-analysed with feedback: 0
- Category grouping: 27 field(s) applied, 0 of 19702 value mappings corrected by the analyst (0%)
- Format standardisers: 0 applied, 0 skipped
- JSON repairs used: 0 (0 with every word and number kept)

### Breed grouping (second session, round 5)

From the cached model answers (`fmclean/standardize.py`, prompt v19) and `logs/fm_calls.jsonl` (not in the repository).

- Field: `pets_breed_if_applicable`, 1,522 non-empty answers, 827 distinct values, 636 after merging case and punctuation.
- First mapping (21:35–21:52): 86 categories proposed by the model; 107 spellings mapped to Unknown, many of them real breeds and pets. Applied.
- An attempt from 21:52 to 22:20 was stopped by the provider's monthly spending cap (429) and is excluded (see "Excluded").
- Final mapping (22:28–23:16): the analyst's list of 96 categories (the model's 86 plus 10 broader ones: Other dog breed, Other cat breed, Rabbit, Small mammal, Reptile, Bird, Fish, Horse, Other animal, Not a breed). 37 model calls, 16 cut off at the output limit and split, 0 errors, $1.62. Applied at 23:16 to a new column; 0 mappings corrected by the analyst.
- Result: 627 of 636 spellings mapped; 8 real unknowns (19 answers, e.g. `n/a`, `who knows? (foster)`); 9 left unmapped (9 answers). Of 134 answers containing "mix", 64 went to Mixed Breed and 70 to their main breed.
