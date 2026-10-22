# Labelling guide

Version 1 (draft). Write down every new decision while labelling the **dev** split; freeze this guide
before labelling the **test** split, and do not change it afterwards.

> **Status (2026-10-20):** full labelling is no longer needed for FM selection or the final evaluation:
> they use datasets with existing ground truth (README, *Evaluation data*). Pet names is a case study
> checked with `eval/check_sheet.py`: judge only the flagged cells in `data/labels/petnames_dev_check.csv`
> (`correct` = yes if the cell has any of the issue types below, otherwise no). The rest of this guide
> still defines what counts as an issue.

## What you label

Sheets: `data/labels/petnames_dev.csv` and `data/labels/openfda_dev.csv` (created by
`scripts/make_label_sheets.py`). One row per cell, sorted by field and value, so identical values sit
together. Label **issues, not corrections**:

- `issue_type`: blank = no issue. Use the types below; several types are separated by `;`.
- `note`: optional reason, especially for borderline cases.
- Do **not** look at any model output before or while labelling. Do not label the test split until the
  guide is frozen.
- A key that should exist but is absent (openFDA): add a row with `path` = the missing path,
  `value` = `(missing)`, `issue_type` = `missing_value`.
- A duplicate record: add a row with `path` = `*` and `issue_type` = `duplicate_record` for the
  second copy.

## Issue types

| Type | Use when | Pet names example | openFDA example |
|---|---|---|---|
| `missing_value` | value absent where one is expected | empty age | report with no `patientsex` |
| `disguised_missing` | placeholder standing in for missing | breed `Unknown`, age `?` | dosage `UNK` |
| `format_inconsistency` | same kind of value in a different format | age `12 years` (most are bare numbers) | date `2023-05` among `YYYYMMDD` |
| `whitespace_or_case` | stray spaces, inconsistent capitals | type `dog`, breed `Golden retriever ` | |
| `typo_variant` | misspelling of a value used elsewhere | age `22 yesrs`, breed `carin terrier` | |
| `synonym_variant` | abbreviation, nickname or synonym of a value used elsewhere | breed `Lab`, type `Bunny` | |
| `invalid_domain_value` | not a valid value for this field | type `Virus`, `Robot` | |
| `misplaced_value` | value belongs in another field | type `Pit bull` (a breed) | |
| `imprecise_value` | vague or hedged value | age `5ish`, `16?`, `about 10 months` | |
| `unit_inconsistency` | same quantity in different units | age `14 weeks` | |
| `type_mismatch` | wrong data type | | `"65"` stored as text where numbers are expected |
| `outlier` | implausible magnitude | age `250` | weight `900` |
| `cross_field_violation` | contradicts another field | | onset age in decades unit but value 70 |
| `duplicate_record` | same entity twice | | |
| `structural_inconsistency` | same information under different keys/shapes | | |
| `multiple_values` | several values in one cell | name `Baby, Pookie` | |
| `other` | anything else (explain in `note`) | name with a comment: `Ljus (Swedish word for light)` | |

## Decisions so far (add to this list)

1. **Pet names, empty breed**: not an issue (the question said "if applicable").
2. **Pet names, age of a deceased pet** (`Died at 12 in 2002`): `other` — the value answers a different
   question. Note it.
3. **Pet names, pet type outside Dog/Cat/Bird/Other** (`Horse`, `Fish`): `invalid_domain_value` — the form
   offered four choices. Lower-case `dog` is `whitespace_or_case`, not invalid.
4. **Pet names, joke answers** (`Virus`, `God`): `invalid_domain_value`.
5. **openFDA, codes** (`patientsex` = `1`/`2`, age unit `801`): codes are the documented format, **not** issues.
6. **openFDA, numbers stored as text**: every openFDA value is a string by design, so this is **not** an
   issue in openFDA. (It *is* an issue in the injected JSON, where numbers are numbers.)
7. **openFDA, brand vs generic name** (`BENLYSTA` / `BELIMUMAB`): not an issue in `medicinalproduct`
   (reporters may give either).
8. **openFDA, trailing punctuation** (`ASPIRIN.`): `format_inconsistency`.
9. **openFDA, same drug listed twice in one report with different indications**: _decide while labelling_.
10. **Several issues in one cell**: give all types (`unit_inconsistency;imprecise_value`).

## Agreement check (optional, recommended)

Ask a classmate to label the same 50 test records with the frozen guide; report Cohen's kappa on
issue / no issue per cell.
