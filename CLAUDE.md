# Analyst-in-the-Loop Data Cleaning with Foundation Models for Tables and Nested JSON

DASC/CS 795 project. An analyst-in-the-loop cleaning tool for tables and nested JSON: a foundation model
(FM) interprets the data and proposes checks and fixes, rule-based verification checks them on the full
data, and only the changes the analyst approves are applied. Loaders for HTML and plain text also exist but
are not evaluated. See README.md for the layout and commands.

The method has three stages (names as in the paper):
- Stage A, meaning: the FM says what each field means.
- Stage B, find issues, then verify: the FM judges the candidates found by statistics, may add issues, and
  every issue is run on the full data; issues whose cited evidence does not exist are dropped.
- Stage C, fix, then approve: the FM proposes one fix per verified issue (fixes for broken dependencies
  are computed by rules, from the majority value); the analyst approves each fix.
Labelled examples (few-shot) are optional in Stages B and C.

## Design rules

- The FM only interprets. Rule-based code does the counting, runs every check on the full data, verifies
  the cited evidence and applies the fixes. Nothing changes without the analyst's approval.
- The tool stays dataset-agnostic: no dataset-specific wording in `fmclean/` prompts or logic. Dataset
  specifics belong in `knowledge/*.md` (optional) and `eval/`.
- Examples in prompts must not match the benchmark data (a test checks this). Pick examples no benchmark
  contains (weights in kg, ISBNs, phone numbers).
- The FM's value is meaning (synonyms, abbreviations, misplaced values), not typos; report syntactic and
  semantic results separately.
- Docstrings and comments in plain words.

## Evaluation integrity

- `knowledge/*.md` holds source documentation only (data dictionaries, survey questions, code tables),
  never labelling decisions or the errors to find.
- Splits are fixed (seed 795). Every choice (prompts, models, number of labelled examples) is made on the
  debug set and the dev split. The test split is run with `--final`, only for frozen choices. Never pre-fill
  label sheets with model output.
- Labelled examples come only from records outside dev and test (the "rest" split).
- Analyst feedback is per session; never carry it across datasets or between dev and test.
- Prompts are frozen at v19. Any prompt change means a new `PROMPT_VERSION` in `fmclean/fm/prompts.py`, a
  line in `docs/prompt_versions.md`, and new dev runs.

## Working conventions

- Use `~/.venvs/cs795/bin/python`.
- API keys only in `.env` (git-ignored). Never print, log or commit them.
- Run the tests after every change; add tests for new behaviour (offline, with the fake model).
- Ask before any run that costs API credit; check `--estimate` first (it underestimates).
- The user commits and pushes.
