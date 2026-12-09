# Prompt versions

History of `PROMPT_VERSION` in `fmclean/fm/prompts.py`. Every result file records the version it was made with.
The first test run used v16 (frozen); the final rerun uses v19 (frozen before the dev screening).

| Version | What changed |
|---|---|
| v2 | domain knowledge in every stage |
| v3 | neutral examples, analyst feedback, categories |
| v4 | domain-neutral wording in the category prompt |
| v5 | output schemas use anyOf for nullable enums (Claude rejected enum + type list) |
| v6 | category prompt no longer excludes product names (v4 wording made every model decline to group drug names); only the grouping prompt changed |
| v7 | Stage B judges candidates found by structural statistics (after Cocoon) and may add issues they missed; a dataset-level call judges dependencies and duplicates |
| v8 | Stage B states the target, analysis-ready values (as Cocoon's type and missing-value steps assume): numbers without units, missing values empty |
| v9 | Stage A's expected format is that target too, not the forms it sees; Stage B also gets dependency candidates for empty values the other records can fill |
| v10 | the target is the field's own consistent convention (v9's analysis-ready target flagged conventions that benchmarks keep, e.g. "98%", "empty", lower-case codes); analysis-ready form only where a field mixes forms |
| v11 | whether a field mixes forms is decided by Python (a second form in >= 10% of its values) and stated in the candidates; v10 let the FM decide and it over-flagged |
| v12 | thousands separators are formatting, not a convention (target: the plain number); new candidates for broken encodings and separators; dependencies with a varied dependent may break up to 25% (scaled), e.g. several sources disagreeing (Stage A's expected format says the same about separators) |
| v13 | optional few-shot examples in Stages B and C (after Narayan et al.; without examples the B and C prompts are identical to v12); new prompts for format standardisers (F, after CleanAgent) and one-shot JSON structure repair (R, after Mondal et al.) |
| v14 | the analyst's feedback also goes to Stage A (semantic profile) and B:cross; without feedback every prompt is identical to v13 |
| v15 | one new call (B:propose): the FM proposes, from what the fields mean, which field determines which; Python checks each against the data. Statistics alone miss real dependencies that the data breaks often (several sources disagreeing). All other prompts are unchanged |
| v16 | one new call (B:authority), only when dependency fixes exist: the FM says which sources are authoritative for which entities (an organisation's own site about its own products); Python checks it against the other sources. All other prompts are unchanged |
| v17 | after the final test: simpler wording for the documentation, feedback and examples blocks; Stage A shortened to a list, without the mixed-forms rule (Python decides it for Stage B) and without the ounces example; Stage B shortened, without dataset examples (ounces, "98%", "empty", lower-case states) and with the mixed-forms rule stated once; dependency and duplicate judging written as a list; B:cross, C and Why in plainer words (C: "applied exactly as written"); grouping prompts S1 and S2 written as lists; F and R in plainer words (R keeps its one-shot example); P and S written as lists (S: "trusted" instead of "authoritative") |
| v18 | before the final rerun (no model called yet): examples that matched benchmark data replaced by ones that match none. Stage B convention example: weights in kg and temperatures in °C (was "%" and lower-case codes: Hospital, Beers); thousands-separator example in Stages A and B: 1234567 / "1,234,567" (was a Movies value); placeholder examples in Stage B: "none", "?", "missing" (was "N/A": Beers); dependency example in B:dependencies and B:propose: an ISBN determines its book title (was postal code → city: Hospital); pattern example in Stage B selectors: "(555) 123-4567" -> "(9) 9-9", "12-B" -> "9-A" (was "9.9 A.", the shape of 154 Beers values). No rule changed. |
| v19 | before the final rerun, after one dev smoke run (Claude Haiku 5.5, Beers, 32 examples) and a look at the earlier dev runs: one rule added to the labelled-examples block (Stages B and C): where the examples disagree with the field profile about the correct form, follow the examples. In 2 of 4 dev runs the fix followed Stage A's format instead of the labelled corrections (`12.0` or `12.0 oz` where the examples show `12`). Same principle as the feedback block (a person's input overrides the model's defaults). No other change. |
