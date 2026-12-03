# FM-assisted data cleaning (DASC/CS 795, Fall 2026)

A tool that uses a foundation model (FM) to find data-quality issues and recommend fixes across data
formats (tabular, JSON, HTML, plain text), with the analyst approving every change.

```
upload -> load to common records -> profile (Python) -> A: semantic profile (FM)
       -> B: issue detection (FM) -> verify on full data (Python) -> C: recommend action (FM)
       -> analyst review -> apply approved changes (Python)
```

The FM only interprets; Python computes every count, runs every selector over the full data, checks
that cited evidence exists, and carries out the cleaning operations.

## Layout

```
fmclean/            the tool
  records.py        common representation: records -> fields -> values (cell ids "<record>:<path>")
  loaders/          tabular (CSV/TSV/Excel), JSON, HTML, plain text
  profile.py        targeted evidence per field (shapes, rare values, placeholders, numeric summary, JSON types)
  structure.py      structural statistics after Cocoon: types and units, patterns, typo variants, disguised
                    missing values, dependencies within a record or JSON array element, duplicates (not yet sent to the FM)
  selectors.py      how an issue says which cells it affects; run over the full data
  fm/client.py      one interface + adapters: Anthropic, OpenAI, Gemini, Ollama; disk cache; call log
  fm/prompts.py     Stage A/B/C prompts (PROMPT_VERSION)       fm/schemas.py  output JSON schemas
  detect.py         Stages A + B + verification               recommend.py   Stage C + "Why?"
  actions.py        cleaning operations: preview, apply, export baseline.py    rule-based detector (no FM)
  standardize.py    group values that mean the same thing into categories (FM knowledge)
  feedback.py       session feedback (decisions, reasons, questions, comments) fed into later prompts
  formats.py        type-specific format standardisers (dates, times, phones, e-mail, URLs, numbers, yes/no;
                    after CleanAgent): the FM picks standardiser + target per field, Python rewrites
  examples.py       few-shot demonstrations (after Narayan et al.): the analyst's decisions as labelled values
  json_repair.py    one-shot repair of broken JSON structure (after Mondal et al.), content check + diff
app.py              Streamlit analyst interface
eval/
  datasets.py       dataset specs and splits                  inject.py      error injector (exact ground truth)
  score.py          gold (labels / injected / benchmark dirty-vs-clean) + cell-level precision / recall / F1
  run_selection.py  FM comparison + decision rule             check_sheet.py 'check what is flagged' sheets (precision)
  decisions.py      recommendation usefulness from logs/decisions.jsonl (accept/modify/reject, before vs after feedback)
  check_models.py   one tiny request per candidate model      estimate.py       pre-run token/cost estimate
  few_shot.py       demonstrations for --few-shot K: benchmark records outside dev and test ("rest" split)
  grouping.py       scoring of category grouping (injected data; openFDA harmonised names) by variant type
  run_standardize.py  category grouping report + review sheets for real data
  models.json       candidate models and prices
scripts/            fetch_openfda, make_injected, make_splits, make_benchmark_json, make_label_sheets
                    audit_rayyan (the Rayyan ground truth audit -> eval/results/rayyan_audit.md)
                    audit_flights (Flights: errors, source accuracy, voting -> eval/results/flights_audit.md)
knowledge/          source documentation per dataset, given to the FM (petnames, openfda, vet_visits)
data/               raw/ (+ raw/raha: benchmark dirty/clean pairs, raw/docs: openFDA field reference),
                    samples/ (broken_contacts.json: synthetic broken JSON for the repair/format demo),
                    benchmark/ (Hospital as nested JSON), injected/, splits/, labels/
docs/               labelling_guide.md, data_sources.md
tests/              offline tests (no API keys needed)
```

## Setup

The virtual environment lives **outside** this folder (`~/.venvs/cs795`), because Documents is synced
and Python imports from inside it were extremely slow.

```bash
python3 -m venv ~/.venvs/cs795
~/.venvs/cs795/bin/pip install -r requirements.txt
cp .env.example .env   # then add your API keys to .env (never commit it)
~/.venvs/cs795/bin/python -m pytest
```

## Run the app

**Online demo:** https://dasc795-fm-cleaner.streamlit.app/ (offline demo model only: it has no API keys,
so it shows the workflow, not real model answers; it may take a minute to wake up).

Locally:

```bash
~/.venvs/cs795/bin/streamlit run app.py
```

Pick a sample or upload a file, click **Find issues**, then Accept / Modify / Reject / Why? each issue
and **Apply** the approved ones (Undo restores the previous version; the cleaned file and a change log can
be downloaded). Without API keys the app uses the **Offline demo** model, a rule-based stand-in for trying
the interface. With keys in `.env`, the models from `eval/models.json` appear under *Advanced settings*; the default is
Claude Opus 5.5, the best at writing fixes in the final test (and the most expensive).
Every decision is appended to `logs/decisions.jsonl` (acceptance / modification / rejection rates).

## Techniques from the reference papers

| Paper | Technique | Where |
|---|---|---|
| Cocoon (Huang & Wu; Zhang, Huang & Wu) | profile with statistics, then ask the FM narrow questions | `structure.py`, `candidates.py`, Stages A/B |
| Chiang & Miller | discover dependencies from the data | `structure.dependencies`, `B:deps` call |
| Baran / HoloClean | repair a dependency violation from the majority | `recommend.majority_fix` |
| Narayan et al. | few-shot demonstrations | `examples.py`; app: "Learn from my decisions"; eval: `--few-shot K` |
| CleanAgent (Qi, Miao & Wang) | type-specific standardisers chosen by the FM | `formats.py`; app tab "Standardise formats" |
| Mondal et al. | one-shot repair of broken semi-structured data | `json_repair.py`; app: shown when a JSON file doesn't parse |
| (ours, v15) | dependencies proposed from what the fields mean, checked against the data | `detect.proposed_dependencies`, `B:propose` call |
| (ours, v16) | sources authoritative for their own entities (e.g. a maker's own site), checked against the other sources; dependency fixes trust them | `authority.py`, `B:authority` call |

In every case the FM only chooses or proposes; Python checks the result over the full data (the
standardisers rewrite values themselves and leave unreadable values unchanged; a JSON repair must parse
and keep every word and number) and the analyst approves before anything changes. Few-shot
demonstrations never come from the records being judged: in the app they are the analyst's own decisions
in the session; in the evaluation they are benchmark records outside the dev and test splits.

## What the FM is for

Generic rules already catch missing values, stray spaces and typos (the `rule-baseline` rows). The FM's
contribution is **meaning**, from its pre-training: grouping `Lab`, `Labrador` and `Labrador Retriever`
into one category, seeing that `Pit bull` answers the breed question rather than the pet-type question,
reading `about 10 months` as a vague age. Results are therefore reported separately for **syntactic**
and **semantic** issue types (`eval/score.py`), and category grouping is evaluated on its own
(`eval/run_standardize.py`): the string-similarity baseline recovers all typo/case variants but only
10–18% of synonyms and none of the `Virginia`/`VA` style variants on the injected data.

In the app, **Group categories** proposes a category list for a field (you edit it), maps every distinct
value to one category (you correct any mapping), and writes a new `<field>_standardized` column.
**Analyst feedback** (accept/reject with a reason, modifications, questions, comments) is passed to the
model with its next suggestions in the same session; *Update suggestions* refreshes the ones not yet
reviewed. Feedback is not carried to other datasets (that would leak information between dev and test).

## Knowledge for the FM

The FM is not trained; it is given the data's **source documentation** in every stage: survey questions
(pet names), the official field definitions and code tables (openFDA: `801` = years, sex `1`/`2`), or a
data dictionary (vet visits). Files live in `knowledge/`; in the app the text is pre-filled for samples and
editable under *Knowledge for the model* (or add a .md/.txt file). Rule: knowledge describes the data; it
never contains labelling decisions or the errors to find, otherwise the evaluation would be inflated.

## Evaluation data

Every selection dataset already has ground truth, so no manual labelling is needed
(sources and licences: `docs/data_sources.md`):

| Dataset | Format | Ground truth | Used for |
|---|---|---|---|
| `hospital`, `flights`, `beers`, `movies` | tabular | Raha benchmark: a cell is an issue where `dirty.csv` differs from `clean.csv` | detection |
| `rayyan` | tabular | Raha benchmark, but its clean file is unreliable (`eval/results/rayyan_audit.md`) | not reported |
| `hospital_json` | JSON | Hospital converted to nested records (`scripts/make_benchmark_json.py`), dirty vs clean | detection |
| `injected_csv`, `injected_json` | tabular, JSON | injected errors (`eval/inject.py`) | detection + grouping |
| `openfda_grouping` | JSON | FDA's harmonised `openfda.generic_name` groups the raw `medicinalproduct` spellings (silver standard) | grouping only |
| `petnames` | tabular | none: case study, flagged cells checked by hand (`eval/check_sheet.py`) | precision only |

Benchmarks are split with seed 795 into dev 300 rows (FM selection) / test 600 rows (final evaluation,
used once) / rest, stratified by errors per row (`scripts/make_splits.py`); `hospital_json` uses
Hospital's split. `openfda_grouping` scores dev + openFDA's unused rest records (dev alone has too few
variant spellings). Benchmark errors carry no type, so only the mechanically decidable ones (missing,
whitespace/case) count towards syntactic recall; the rest are `unclassified` and count only in overall F1.

**Pet names** (case study): after the runs, `python -m eval.check_sheet make` writes the union of the
cells any configuration flagged to `data/labels/petnames_dev_check.csv` (blind: no model names); fill
`correct` with yes/no, then `python -m eval.check_sheet score` gives each configuration's precision.

## FM selection

Selection uses only data whose ground truth is provided: the Raha benchmark tables (Hospital, Beers,
Flights, Movies), Hospital-JSON and openFDA drug names. Rayyan is left out for the reason given under
*Cleaning evaluation*; earlier runs that included it are summarised without it (the winners did not change).
Results are reported per dataset, per format
(tabular vs JSON) and combined (formats weighted equally), with accuracy, precision, recall and F1. After a
run, `python -m eval.extract_cases --model <name>` pulls the three slide cases (Beers, Hospital, openFDA)
from the run: real errors, what the FM found and recommended, and whether the result matches.

1. The default datasets (dev splits) are tabular = the four benchmarks + `injected_csv`, JSON =
   `hospital_json` + `injected_json` + `openfda_grouping`. Nothing to label.
2. Fill model ids and prices in `eval/models.json` (from each provider's official pages; record the date).
   `python -m eval.check_models --list` shows the model ids your keys can use; then
   `python -m eval.check_models` sends one tiny request per model (wrong ids, missing keys or models that
   can't return the required JSON show up here, for a fraction of a cent).
   `python -m eval.run_selection --estimate --knowledge both` estimates tokens and cost without calling any
   model (calibrated from your earlier calls once you have some).
3. Develop prompts on the debug set only, then freeze `PROMPT_VERSION`:
   `python -m eval.run_selection --models <one model per provider> --datasets debug --runs 1 --tag debug`
4. Run the comparison (3 runs per model and dataset, with knowledge; `--knowledge both` adds the
   no-knowledge ablation):
   `python -m eval.run_selection --knowledge both`
5. Read `eval/results/selection_summary.md`. Each run measures **detection** (all datasets) and
   **category grouping** (injected datasets and openFDA, where the correct group of every value is known). The
   decision rule is applied **per format**: the cheapest configuration whose detection F1 *and* semantic
   grouping recovery (synonyms, alternative forms, misplaced values) are both within 0.05 of the best,
   with ≥ 95% schema-valid responses and median latency ≤ 10 s. Tabular and JSON data can each get their
   own FM; the winners are written to `eval/results/selected_models.json`, which the app uses as its
   default model for each format. Responses are cached, so re-running is free.

The rule baseline (`rule-baseline` row) is included automatically for comparison.

## Cleaning evaluation

`python -m eval.run_cleaning --models <names>` accepts every suggested change and scores the result
against the clean file (cleaning F1: a cell counts only if it was changed to the clean value; strict and
lenient, the latter with Cocoon's exceptions). Results go to `eval/results/<tag>_summary.md`.

Reported benchmarks: Hospital, Flights, Beers, Movies and Hospital-JSON. **Rayyan is left out** of the
reported results and means: its clean file reverses day and month in every changed creation date
(the dirty value is the right one), fills missing issue numbers with `-1`, deletes broken characters
instead of restoring them and keeps spreadsheet-mangled page ranges, so a cleaner without labelled
examples can reach at most F1 0.19 (`eval/results/rayyan_audit.md`). It can still be run with
`--datasets rayyan`; its rows stay in the runs CSV.

**Final results: test split** (strict cleaning F1, 600 records per dataset, prompt v16, one run per
model, run once with `--final`; 0 call errors; `eval/results/cleaning_test_summary.md`).
Each model has a role: the selected model (Haiku), the top model (Opus), the models the papers we compare
with used (Sonnet 4.6 as the closest available to Cocoon's Claude 3.5, and GPT-4o from CleanAgent), and the
two best at finding issues: GPT-6.1 Sol (selected for JSON) and Gemini 3.8 Flash (over the 10 s limit). Sol
and Flash (†) were added on 2026-12-03, after the main run, with the same frozen v16 prompts and test records
(`eval/results/cleaning_test_addition_summary.md`).

| Model | Hospital | Flights | Beers | Movies | Hospital-JSON | Mean | Cost (USD) |
|---|---|---|---|---|---|---|---|
| Claude Opus 5.5 | 0.850 | 0.605 | 0.855 | 0.820 | 0.845 | **0.795** | 7.75 |
| Gemini 3.8 Flash † | 0.852 | 0.589 | 0.396 | 0.835 | 0.829 | 0.700 | 2.04 |
| GPT-6.1 Sol † | 0.824 | 0.065 | 0.294 | 0.835 | 0.797 | 0.563 | 2.23 |
| Claude Sonnet 4.6 | 0.628 | 0.567 | 0.396 | 0.769 | 0.363 | 0.545 | 4.94 |
| Claude Haiku 5.5 | 0.657 | 0.391 | 0.180 | 0.012 | 0.820 | 0.412 | 0.24 |
| GPT-4o | 0.364 | 0.553 | 0.063 | 0.525 | 0.538 | 0.409 | 2.31 |

Lenient F1 and detection F1 are in the summary file. Haiku's Movies score is a fix-writing error, not a
detection one: it found the thousands separators in `rating_count` (detection F1 0.85) but wrote a
replacement that returns each match unchanged, so no cell changed (on dev the same fix was written
correctly and changed 226 cells).

Development results on dev (strict cleaning F1, 300 records per dataset; prompts were tuned on these):

| Model | Hospital | Flights | Beers | Movies | Hospital-JSON | Mean |
|---|---|---|---|---|---|---|
| Claude Opus 5.5 (v14; Flights v16) | 0.916 | 0.465 | 0.957 | 0.786 | 0.913 | 0.807 |
| Claude Haiku 5.5 (v15) | 0.862 | 0.323 | 0.389 | 0.798 | 0.659 | 0.606 |
| Claude Sonnet 4.6 (v15) | 0.842 | 0.311 | 0.408 | 0.721 | 0.707 | 0.598 |
| GPT-4o (v15; Flights v16) | 0.504 | 0.424 | 0.396 | 0.694 | 0.345 | 0.473 |

Sources: `cleaning_dev_summary.md` (v14), `cleaning_dev_v15_*_summary.md`, `cleaning_dev_v16_flights_summary.md`.

## Licence

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (see `LICENSE`): code, prompts, evaluation
scripts, results, documentation and the synthetic data. Third-party data keep their own terms: the Raha
benchmark (Apache-2.0), openFDA reports (open.fda.gov/license) and the pet names dataset (its README);
see `docs/data_sources.md` for citations.
