# Reducing Manual Data Cleaning Effort Using Foundation Models for Tables and JSON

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

Other tabs: **Group categories** (values that mean the same thing, e.g. `Lab` and `Labrador`),
**Standardise formats** (dates, phone numbers, ...) and **Feedback** (reasons, questions and comments,
passed to the model within the session). *Learn from my decisions* uses the values you accepted, changed
or rejected as labelled examples. A JSON file that doesn't parse is offered a repair.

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
  (others)          app tools: category grouping, format standardisers, JSON repair, feedback
eval/               evaluation scripts; models and prices in models.json
scripts/            data preparation, benchmark audits, result breakdowns
knowledge/          source documentation per dataset (optional input to the FM)
data/               datasets, splits, labels
docs/               data sources, references, labelling guide, prompt versions
tests/              offline tests
```

## Evaluation

| Dataset | Format | Ground truth | Used for |
|---|---|---|---|
| Hospital, Flights, Beers, Movies | table | Raha benchmark (dirty vs clean file) | finding and fixing errors |
| Hospital-JSON | nested JSON | Hospital as nested records | finding and fixing errors |
| openFDA drug reports | nested JSON | FDA's harmonised drug names | grouping by meaning (brand vs generic) |
| Vet visits (injected) | table and nested JSON | errors we injected, each with its type | semantic vs syntactic errors |

Rayyan is left out because its clean file is unreliable (`eval/results/rayyan_audit.md`). Sources and
licences: `docs/data_sources.md`.

- **Splits:** each benchmark is split once (seed 795) into dev (300 records), test (600) and rest. All
  choices are made on dev; test is run once, at the end. Labelled examples come only from rest.
- **Scores:** detection F1 (are the right cells found?) and cleaning F1 (are they changed to the correct
  value?), with syntactic and semantic errors reported apart.

```bash
python -m eval.run_cleaning --models <names> --split dev --estimate     # cost estimate, no model called
python -m eval.run_cleaning --models <names> --split dev --few-shot 32  # dev, with 32 labelled examples
python -m eval.run_cleaning --models <names> --split test --final       # the final test run
```

Results go to `eval/results/`. Model answers are cached, so rerunning a finished run is free.

**Results:** to be added after the final run.

## Techniques

| Source | Technique | Stage | Code |
|---|---|---|---|
| Cocoon | statistics first, then narrow questions to the FM | A and B | `structure.py`, `candidates.py` |
| Chiang & Miller | dependencies found in the data | B | `structure.py` |
| Baran / HoloClean | fix a broken dependency from the majority value | C | `recommend.py` |
| Narayan et al. | labelled examples (few-shot) | B and C | `examples.py` |
| CleanAgent | format standardisers chosen by the FM | app tool | `formats.py` |
| Mondal et al. | one-shot repair of broken JSON | app tool | `json_repair.py` |
| Ours | dependencies proposed from meaning | B | `detect.py` |
| Ours | trusted sources | B | `authority.py` |

## Acknowledgments

This project was built with the help of Claude (Anthropic), used through Claude Code for writing and
reviewing code, tests and documentation. The design, the evaluation choices and the results were decided
and checked by the author.

## Licence

Code, prompts and documentation: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (`LICENSE`).
Third-party data keep their own licences (Raha benchmark: Apache-2.0; openFDA; pet names dataset); see
`docs/data_sources.md`.
