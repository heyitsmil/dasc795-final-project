# CS795 project: FM-assisted data cleaning

DASC/CS 795, Fall 2026. A tool that uses a foundation model (FM) to find data-quality issues, group
values into meaningful categories and recommend fixes across formats (tabular, JSON, HTML, text). The
analyst approves every change. Deliverables: working prototype by 2026-11-14, evaluation by 11-27,
paper and repo by 12-10. See README.md for layout and commands.

## Environment

- Python venv lives at `~/.venvs/cs795`, NOT in this folder: Documents is synced and imports from
  inside it took minutes. Run everything with `~/.venvs/cs795/bin/python` (tests:
  `~/.venvs/cs795/bin/python -m pytest`; app: `~/.venvs/cs795/bin/streamlit run app.py`).
- API keys only in `.env` (git-ignored). Never print, log or commit them.
- The offline demo model (`provider: "fake"`) lets the pipeline and app run without keys.

## Design rules

- The FM only interprets. Python computes counts, runs selectors over the full data, verifies cited
  evidence, and carries out cleaning operations. Nothing changes without analyst approval.
- The tool must stay dataset-agnostic: no dataset-specific wording in `fmclean/` prompts or logic.
  Dataset specifics belong in `knowledge/*.md` (optional) and `eval/`.
- The FM's value is meaning (synonyms, abbreviations, misplaced values), not typos; keep reporting
  syntactic vs semantic results separately.

## Evaluation integrity

- `knowledge/*.md` holds source documentation only (data dictionaries, survey questions, code tables),
  never labelling decisions or the errors to find.
- Splits are fixed (seed 795). Develop prompts on the debug set and dev split only; the test split is
  used once, for the final evaluation. Never pre-fill label sheets with model output.
- Analyst feedback is per session; never carry it across datasets or between dev and test.
- Change `PROMPT_VERSION` in `fmclean/fm/prompts.py` whenever a prompt changes; freeze it before the FM
  comparison. Model ids/prices in `eval/models.json` come from providers' official pages (record the date).

## Working conventions

- Run the tests after every change; add tests for new behaviour (offline, using the fake model).
- Work on short branches (e.g. `fm-selection`, `labelling`, `evaluation`) and merge into `main`;
  `main` should always be a working demo.
