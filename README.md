# Analyst-in-the-Loop Data Cleaning with Foundation Models for Tables and Nested JSON

DASC/CS 795 project. An analyst-in-the-loop cleaning tool for tables and nested JSON: a foundation model
(FM) interprets the data and proposes checks and fixes, rule-based verification checks them on the full
data, and only the changes the analyst approves are applied.

```
load -> statistics -> Stage A: meaning (FM)
     -> Stage B: find issues (FM) -> verify on the full data (rules)
     -> Stage C: fix (FM) -> analyst approves -> apply (rules)
```

- **Stage A, meaning:** the FM says what each field means.
- **Stage B, find issues, then verify:** the FM judges the candidates found by statistics and may add
  issues; every issue is run on the full data, and issues whose cited evidence does not exist are dropped.
- **Stage C, fix, then approve:** the FM proposes one fix per verified issue (fixes for broken
  dependencies are computed by rules, from the majority value); the analyst approves each fix.

## Try it

**Online:** https://dasc795-fm-cleaner.streamlit.app/ runs the tool with Gemini 3.8 Flash, the default
model, on files of up to 2,000 records.

On your own computer (larger files, other models, your own API keys):

```bash
git clone https://github.com/heyitsmil/dasc795-final-project.git
cd dasc795-final-project
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

To use a real model, copy `.env.example` to `.env` and add your API keys; the models then appear under
*Advanced settings*. Without keys the app runs the demo model.

1. Upload a file or pick a sample.
2. Click **Find issues**.
3. For each issue: Accept, Modify, Reject, or ask Why?
4. Click **Apply**. Undo restores the previous version; the cleaned file and a change log can be downloaded.

A step-by-step guide to every tab is in [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## Layout

```
app.py              the Streamlit app
fmclean/            the tool
  structure.py      statistics: types, patterns, typos, hidden missing values, dependencies
  candidates.py     the statistics turned into questions for the FM
  detect.py         Stage A (meaning) and Stage B (find issues, then verify)
  recommend.py      Stage C (fixes) and "Why?" answers
  actions.py        preview and apply the approved fixes
  fm/               model clients, prompts, cache, demo model
  loaders/          CSV/Excel and JSON (also HTML and plain text, not evaluated)
  (others)          app tools: category grouping, format standardizers, JSON repair, feedback
eval/               evaluation scripts; models and prices in models.json
scripts/            data preparation, benchmark audits, result breakdowns
knowledge/          source documentation per dataset (optional input to the FM)
data/               datasets, splits, labels
docs/               data sources, references, labeling guide, prompt versions
tests/              offline tests
```

## Evaluation

| Dataset | Format | Ground truth | Used for |
|---|---|---|---|
| Hospital, Flights, Beers, Movies | table | Raha benchmark (dirty vs clean file) | finding and fixing errors |
| Hospital-JSON | nested JSON | Hospital as nested records | finding and fixing errors |
| openFDA drug reports | nested JSON | FDA's harmonized drug names | grouping by meaning (brand vs generic) |
| Vet visits (injected) | table and nested JSON | errors we injected, each with its type | semantic vs syntactic errors |

Rayyan is left out because its clean file is unreliable (`eval/results/rayyan_audit.md`). Sources and
licenses: `docs/data_sources.md`.

- **Splits:** each benchmark is split once (seed 795) into dev (300 records), test (600) and rest. Every
  choice is made on dev; the test split reports the frozen setup (prompt history:
  `docs/prompt_versions.md`). Labeled examples come only from rest.
- **Scores:** detection F1 (are the right cells found?) and cleaning F1 (are they changed to the correct
  value?), with syntactic and semantic errors reported apart.

```bash
python -m eval.run_cleaning --models <names> --split dev --estimate     # cost estimate, no model called
python -m eval.run_cleaning --models <names> --split dev --few-shot 32  # dev, with 32 labeled examples
python -m eval.run_cleaning --models <names> --split test --final       # the final test run
```

Results go to `eval/results/`. Model answers are cached, so rerunning a finished run is free.

## Results

Prompts frozen at v19. Each finalist was run once on the test splits (600 records per dataset) at the
setting chosen on dev, with 32 labeled examples per field. Every recommended change is accepted. The
score is strict cleaning F1: a cell counts as cleaned only if it now holds exactly the clean value.

| Model (examples in) | Hospital | Flights | Beers | Movies | Hospital-JSON | Mean | Cost (5 datasets) | Time (5 datasets) |
|---|---|---|---|---|---|---|---|---|
| **Gemini 3.8 Flash** (both stages), default | .926 | .605 | .903 | .914 | .918 | .853 | $2.43 | 44 min |
| Claude Opus 5.5 (fixing) | .934 | .571 | .989 | .856 | .929 | .856 | $8.75 | 18 min |
| Claude Haiku 5.5 (both stages), budget option | .827 | .604 | .952 | .853 | .877 | .822 | $0.29 | 15 min |
| GPT-6 Luna (both stages) | .882 | .421 | .725 | .849 | .897 | .755 | $0.16 | 14 min |

- **Default model:** chosen on dev, where Gemini 3.8 Flash (0.854) and Claude Opus 5.5 (0.842) are within
  0.02 and Flash costs 28% as much. On test, Flash is 0.003 below Opus. Claude Haiku 5.5, the budget option,
  is 0.031 lower, at an eighth of the cost and a third of the time.
- **Semantic errors:** every finalist finds 62–76% of the injected semantic errors in the vet-visit
  table and 92–98% in the nested JSON, against 40% for the rule baseline. On openFDA, every finalist places 36
  of the 44 drug names that differ semantically from their group name in the correct group; the baseline places 1.
- **Tables and nested JSON:** each finalist's Hospital and Hospital-JSON scores are at most 0.05 apart.
- **Labeled examples:** on dev, 32 examples per field raise every model's mean by 0.12 to 0.26, more than
  the gap between models.
- **What is left for the analyst:** mainly fixes that need other records (Flights: times only another
  site's record holds), a value inside another field, and formats the examples did not settle.
- **Case study:** one analyst (the author) cleaned a pet-name survey (1,784 responses) with no clean version. The
  four review rounds took 90 active minutes (59 waiting for the model, 31 reviewing) and cost $2.19; the
  analyst rejected no fix and edited seven. A breed grouping session followed
  (68 minutes, $2.15); after the analyst added ten categories, 627 of the 636 distinct spellings were mapped.

Files in `eval/results/`:

| What | File |
|---|---|
| Test runs | `final_v19_test_k32*_summary.md` (one per finalist) |
| Dev runs (model choice) | `final_v19_dev_*_summary.md` |
| Semantic vs syntactic errors, openFDA | `final_v19_semantic_summary.md` |
| What is left, per dataset | `final_v19_test_gaps.md` |
| Case study | `case_study_petnames.md`, `case_study_decisions.jsonl` |
| Rayyan audit | `rayyan_audit.md` |

Older files (`cleaning_*`, `fewshot_*`, `debug_*`, `cases_*`) come from earlier prompt versions and development and are not reported.

## Techniques

| Source | Technique | Stage | Code |
|---|---|---|---|
| Cocoon | statistics first, then narrow questions to the FM | A and B | `structure.py`, `candidates.py` |
| Chiang & Miller | dependencies found in the data | B | `structure.py` |
| Baran / HoloClean | fix a broken dependency from the majority value | C | `recommend.py` |
| Narayan et al. | labeled examples (few-shot) | B and C | `examples.py` |
| CleanAgent | format standardizers chosen by the FM | app tool | `formats.py` |
| Mondal et al. | one-shot repair of broken JSON | app tool | `json_repair.py` |
| Ours | dependencies proposed from meaning | B | `detect.py` |
| Ours | trusted sources | B | `authority.py` |

## Acknowledgments

This project was built with the help of Claude (Anthropic), used through Claude Code for writing and
reviewing code, tests and documentation. The design, the evaluation choices and the results were decided
and checked by the author.

## License

Code, prompts and documentation: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (`LICENSE`).
Third-party data keep their own licenses (Raha benchmark: Apache-2.0; openFDA; pet names dataset); see
`docs/data_sources.md`.
