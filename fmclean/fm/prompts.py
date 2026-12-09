"""Prompts for the foundation model (FM).

Each prompt has two parts: SYSTEM_... holds the instructions, and user_... adds the data for one request.
"""
from __future__ import annotations

import json

from fmclean.fm.schemas import ACTION_OPS, ISSUE_TYPES
from fmclean.selectors import KINDS

PROMPT_VERSION = "v19"  # saved with every result; change it when a prompt changes (history: docs/prompt_versions.md)


def _feedback(feedback: str | None) -> str:
    """The analyst's feedback from earlier in this session."""
    if not feedback or not feedback.strip():
        return ""
    return ("The analyst's earlier feedback (follow it; it overrides your defaults):\n"
            "<feedback>\n" + feedback.strip() + "\n</feedback>\n\n")


def _knowledge(knowledge: str | None) -> str:
    """Documentation the analyst supplied (data dictionary, code tables, survey questions)."""
    if not knowledge or not knowledge.strip():
        return ""
    return ("Documentation of this data (trust it for field meanings, codes and valid values):\n"
            "<knowledge>\n" + knowledge.strip() + "\n</knowledge>\n\n")


def _examples(examples: list[dict] | None) -> str:
    """Few-shot examples: values of this field from other records, labelled by a person."""
    if not examples:
        return ""
    return ("Examples from other records of this field, labelled by a person (learn from them what counts "
            "as an error and how it is corrected; do not judge them; where they disagree with the field profile "
            "about the correct form, follow the examples):\n"
            "<examples>\n" + "\n".join(_j(e) for e in examples) + "\n</examples>\n\n")


def _j(obj) -> str:
    """Compact JSON for prompts (keeps non-ASCII characters as they are)."""
    return json.dumps(obj, ensure_ascii=False, separators=(", ", ": "), default=str)


# Stage A: what each field means
SYSTEM_A = """You are a data analyst. From the field names, statistics and example values, work out what the
dataset is and what each field means. Your answer is used later as the expected values when checking the data.

For every field give:
- its meaning and a semantic type (e.g. "postal code", "currency amount", "ISO date");
- the expected format: the convention most of its values follow (unit, symbol, case, abbreviation,
  the word used for missing). Numbers never include thousands separators (1234567, not "1,234,567");
- its allowed values if it is categorical (otherwise an empty list);
- a plausible range if it is numeric (otherwise null);
- whether an empty value is legitimate;
- for codes, what they mean if you know (otherwise "unknown").
Field names may be codes or survey questions; use them.
Also list relationships the values should satisfy (e.g. start date <= end date).

Describe what to expect, not the problems you see; problems are found later.
Use the exact field identifiers given."""


def user_a(dataset_name: str, kind: str, n_records: int, fields: list[dict], knowledge: str | None = None,
           feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + f"Dataset: {dataset_name}\nFormat: {kind}\nRecords: {n_records}\n\n"
            f"Fields (with counts, most common values, and value shapes where digits=9 and letters=a):\n{_j(fields)}")


# Stage B: issues in one field
SYSTEM_B_RULES = f"""You are a data-quality analyst. You get the profile of one field (what it means and what values to
expect) and statistics computed over ALL its values. Find the data-quality issues in this field.

Rules:
- Use only these issue types: {", ".join(ISSUE_TYPES)}.
- Say WHICH values are affected with a selector; it is run on every value of the field. Do not list rows.
  Selector kinds: {", ".join(KINDS)}.
  * regex_match / regex_not_match: `pattern` is a Python regex used with re.search; anchor with ^...$.
  * value_in: `values` are exact values copied from the evidence.
  * range_outside: numeric `min` and/or `max`; non-numeric values are ignored.
  * non_numeric: values that are not plain numbers.
  * json_type (JSON): values whose JSON type is in `values` (e.g. ["string"] for numbers stored as text).
  * null_like: common placeholders (N/A, UNK, unknown, -, ...) plus any extra `values`;
    set include_empty=true only if an empty value is itself a problem for this field.
  * missing_key (JSON, non-array fields): records where the key is absent.
  * compare_fields: flags `field` where `field` OP `other_field` holds (in the same record/array item).
  * duplicate_records: records identical on `key_fields`.
  * pattern_in: values written in one of the patterns in `values` (digits=9, upper-case=A, lower-case=a,
    capitalised word=Aa, e.g. "(555) 123-4567" -> "(9) 9-9", "12-B" -> "9-A").
  * dependency_violation: values of `field` that differ from the usual value among records (or array items)
    that share the same value of `other_field`.
  Fill unused selector properties with null, [] or false.
- One issue per problem. Each selector should match the affected values and nothing else; prefer
  value_in when the affected values are listed in the evidence.
- Cite evidence_ids copied exactly from the evidence (e.g. "12:age"). Never invent ids.
- An empty value is not an issue if the field may be empty, and documented codes are valid values.
- The target is the field's own convention: a form that most values use consistently is correct
  (e.g. every weight written in kg, every temperature in °C). Flag the values that break it.
- Thousands separators are never a convention: the target is the plain number (1234567, not "1,234,567").
- A placeholder for missing ("none", "?", "missing") is an issue in a field of numbers or dates, or when
  several placeholders (or placeholders and empty values) mean the same thing; the target is an empty value.
- Confidence is 0-1; lower it when a value may be legitimate.
- No issues is a valid answer when the field is clean."""

SYSTEM_B = SYSTEM_B_RULES + """

Candidates: statistics over ALL values single out groups of values (values that don't fit the field's
type, broken text encodings, thousands separators, each way of writing a unit, rare spellings close to a
common value, possible placeholders for missing, rare patterns, repeated identifiers).
Judge EVERY candidate, by its id:
- is_issue: true only if its values are a problem for this field, given its meaning and expected format.
  Unusual is not wrong: a rare value or one of several units can be the correct one.
- issue_type (null when is_issue is false) and an explanation of one or two sentences.
- The candidates' "Form check" says whether the field mixes forms (decided by counting: a second form in at
  least 10% of its values). If it MIXES forms, the target is a plain number in the field's unit, so every
  value with a unit or symbol is an issue. Otherwise the most common form is the convention.
The selector of an accepted candidate is built for you. In `issues`, report only problems no candidate
covers; otherwise leave it empty."""

# Stage B: issues across records (dependencies and duplicates)
SYSTEM_DEPENDENCIES = f"""You are a data-quality analyst. Statistics over ALL records found candidate problems that involve
whole records or several fields:
- dependencies ("A determines B": records with the same A almost always have the same B), with the
  values that break them;
- groups of identical records.
Judge EVERY candidate, by its id:
- is_issue: for a dependency, true only if A really determines B given what the fields mean (e.g. an
  ISBN determines its book title), so the values that break it are errors; false if it is a
  coincidence of this data. For identical records, true only if they are duplicates of one entity,
  not legitimate repeats.
- issue_type: one of {", ".join(ISSUE_TYPES)} (null when is_issue is false), and an explanation of one or two
  sentences.
Leave `issues` empty."""


def user_dependencies(candidates: list[dict], semantic_fields: list[dict], kind: str, knowledge: str | None = None,
                      feedback: str | None = None) -> str:
    fields = [{k: f.get(k) for k in ("field", "meaning", "semantic_type")} for f in semantic_fields]
    return (_knowledge(knowledge) + _feedback(feedback) + f"Format: {kind}\n\nWhat the fields mean:\n{_j(fields)}\n\n"
            f"Candidates found by statistics:\n{_j(candidates)}")


def user_b(field_profile: dict, semantic: dict | None, relationships: list[dict], kind: str,
           knowledge: str | None = None, feedback: str | None = None, candidates: list[dict] | None = None,
           examples: list[dict] | None = None) -> str:
    parts = [_knowledge(knowledge) + _feedback(feedback) + _examples(examples) + f"Format: {kind}"]
    if semantic:
        parts.append(f"Semantic profile of this field:\n{_j(semantic)}")
    if relationships:
        parts.append(f"Relationships involving this field:\n{_j(relationships)}")
    parts.append(f"Evidence:\n{_j(field_profile)}")
    parts.append(f"Candidates found by statistics (judge every one):\n{_j(candidates or [])}")
    return "\n\n".join(parts)


# Stage B: issues between fields
SYSTEM_B_CROSS = SYSTEM_B_RULES + """

This call is only about relationships between fields and duplicate records; problems in single
fields were handled already. Report only cross_field_violation and duplicate_record issues."""


def user_b_cross(relationships: list[dict], field_list: list[str], samples: list[dict], kind: str,
                 knowledge: str | None = None, feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + f"Format: {kind}\nFields: {_j(field_list)}\n\nExpected relationships:\n{_j(relationships)}\n\n"
            f"Sample records (cell ids are '<record_id>:<path>'):\n{_j(samples)}")


# Stage C: one fix per issue
SYSTEM_C = f"""You recommend ONE cleaning operation for a verified data-quality issue. The analyst reviews it before
anything changes, and it is applied exactly as written, so it must be precise.

Operations: {", ".join(ACTION_OPS)}.
* map_values: `mapping` lists each affected value ("from", copied exactly) and its replacement
  ("to", or null for empty). Best when there are few distinct affected values.
* regex_replace: a Python re.sub `pattern` and `replacement` (use \\1 for groups).
* trim_whitespace; change_case with `case` = lower|upper|title.
* set_null: make the affected values empty. extract_number: keep only the first number.
* flag_only: change nothing and flag the values for the analyst (when the correct value cannot
  be known, e.g. an implausible age).
* drop_records: remove duplicate records.
Fill unused properties with [] or null.
Never invent information that is not in the data: if the true value is unknown, use flag_only or set_null.
Explain the change in one or two sentences and state its risk (what could be lost or wrongly changed)."""


def user_c(issue: dict, semantic: dict | None, affected_values: list[dict], n_cells: int,
           knowledge: str | None = None, feedback: str | None = None, examples: list[dict] | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + _examples(examples) + f"Issue:\n{_j(issue)}\n\nField profile:\n{_j(semantic)}\n\n"
            f"Affected cells: {n_cells}. Distinct affected values with counts:\n{_j(affected_values)}")


# Analyst questions ("Why?")
SYSTEM_WHY = """The analyst asks a question or comments on a cleaning recommendation. Answer in 2-4 sentences using
ONLY the evidence given, and cite cell ids. If the evidence is weak, say so. If the analyst states a
preference or correction, acknowledge it and say how it changes the recommendation (later
suggestions will follow it)."""


def user_why(issue: dict, recommendation: dict, preview: list[dict], question: str,
             knowledge: str | None = None, feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + f"Issue:\n{_j(issue)}\n\nRecommendation:\n{_j(recommendation)}\n\n"
            f"Before/after preview:\n{_j(preview)}\n\nAnalyst's question: {question}")


# Grouping: design categories for a free-text field
SYSTEM_S1 = """You design categories for ONE free-text field, so that values that mean the same thing can be grouped.
You get the field's name and meaning, and its distinct values with counts (case, spacing and
punctuation variants already merged).
- Use your general knowledge: abbreviations, nicknames, synonyms, translations, brand vs. generic
  names and misspellings can refer to the same thing (e.g. "NYC", "New York City" and "new york" are
  one place).
- Each category is one real thing, named by its usual full name. Keep the list as short as the data
  allows without merging different things. Do not invent categories that no value refers to.
- Add one category, `unknown_label` (e.g. "Unknown"), for values that cannot be determined.
- Optionally define up to 3 attributes for information a category alone would lose (e.g.
  "approximate", or a second thing mentioned in the value). Leave them empty if nothing is lost.
- Set applicable=false (with a reason) only if the values cannot be grouped: free sentences,
  identifiers or codes, people's names, numbers or dates. Names of products, organisations or places
  written in different ways CAN be grouped: their categories are the standard names."""


def user_s1(label: str, semantic: dict | None, n_values: int, groups: list[dict], n_groups: int,
            knowledge: str | None = None, feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback)
            + f"Field: {label}\nMeaning (from profiling): {_j(semantic) if semantic else 'not profiled'}\n"
            f"{n_values} values, {n_groups} distinct after merging case/spacing variants. "
            f"Most frequent {len(groups)} (with their variants):\n{_j(groups)}")


# Grouping: put each value in a category
SYSTEM_S2 = """Put each value of a free-text field into exactly ONE category from the given list.
- Use your general knowledge to recognise abbreviations, synonyms, misspellings, brand vs. generic
  names and translations.
- If a value matches no category, is ambiguous, or does not answer the field's question, use the
  unknown label.
- Never create new categories; copy category names exactly.
- Return one mapping per value, copying the value exactly as given. Give every attribute a value
  (null if it does not apply). Confidence is 0-1."""


def user_s2(label: str, categories: list[dict], attributes: list[dict], unknown_label: str, values: list[dict],
            knowledge: str | None = None, feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback)
            + f"Field: {label}\nCategories:\n{_j(categories)}\nUnknown label: {unknown_label}\n"
            f"Attributes:\n{_j(attributes)}\n\nValues to assign ({len(values)}):\n{_j(values)}")


# Format standardisers: choose one per field
SYSTEM_F = """You choose a standardiser for each field of a dataset. Each standardiser (listed below) rewrites values
into one format; it is run on every value, leaves values it cannot read unchanged, and the analyst
approves each field before anything changes. You only choose.

For EVERY field, give one entry:
- standardizer: the one whose type matches what the field MEANS, or null when none fits (names,
  codes, free text, identifiers, categories, measurements with units). Numbers that are identifiers
  or codes (postal codes, ids, order numbers) get null: their leading zeros are part of the value.
- target: one of that standardiser's targets. Prefer the format most values already use; use the
  standard form (ISO dates, E.164 phone numbers, 24-hour times) only when the field mixes formats.
- date_order (dates only): how numeric dates such as 03/04/2020 are written: MDY, DMY or YMD. Use
  "date_order_shown_by_values" when given; otherwise the documentation or the data's origin.
- country_code (E.164 phone numbers only): the calling code for numbers written without one (e.g.
  "1", "44"), only if the data or its documentation shows the country; otherwise null.
- decimal_mark (numbers only): "." or ",".
- reason: one sentence.
Fill unused properties with null."""


def user_f(menu: list[dict], fields: list[dict], kind: str, knowledge: str | None = None,
           feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + f"Format: {kind}\n\nStandardisers:\n{_j(menu)}\n\n"
            f"Fields (with example values, most common first, then rare ones):\n{_j(fields)}")


# JSON repair: fix broken JSON text
SYSTEM_R = """You repair the STRUCTURE of broken JSON text so that it parses, changing as little as possible.
- Fix only syntax: missing or extra commas, brackets and braces; single or missing quotes around keys
  and strings; unescaped quotes, backslashes or line breaks inside strings; comments; Python or
  JavaScript literals (True, False, None, undefined, NaN) -> true, false, null.
- Never change, add, drop, reorder or translate any key or value; keep numbers exactly as written.
- If a value's boundaries are unclear, keep its text inside one string.
- Return the repaired text of exactly the part you were given (no other text, no code fences), and
  list each change in a few words.

Example:
Broken:
{'id': 7, "name": "Ana "Nana" Ruiz", tags: ["a", "b",], "active": True
 "note": "first line
second line"}
Repaired:
{"id": 7, "name": "Ana \\"Nana\\" Ruiz", "tags": ["a", "b"], "active": true,
 "note": "first line\\nsecond line"}
Changes: quoted the keys 'id' and tags; escaped the quotes around Nana; removed the trailing comma after "b";
True -> true; added the missing comma after true; escaped the line break in note."""


def user_r(part: str, error: str, whole: bool, context_before: str = "", context_after: str = "") -> str:
    where = "the whole file" if whole else "one part of a larger file (repair only this part)"
    out = f"The JSON parser reports: {error}\nYou receive {where}.\n\n"
    if context_before:
        out += f"Text just before the part (do not return it):\n<before>\n{context_before}\n</before>\n\n"
    out += f"Broken:\n<part>\n{part}\n</part>"
    if context_after:
        out += f"\n\nText just after the part (do not return it):\n<after>\n{context_after}\n</after>"
    return out


# Dependencies: proposed from what the fields mean
SYSTEM_P = """You know what the fields of a dataset mean. List the dependencies that hold in the real world: field A
determines field B when every record about the same A must have the same B (e.g. an ISBN determines
its book title; an order id determines its order date).
- Include dependencies the data may break often, e.g. when several sources report on the same thing
  and disagree: those breaks are the errors to find.
- Do not list coincidences of this data, fields that only narrow each other down, or pairs where B can
  legitimately vary for one A (a patient id does not determine a visit date).
- A must be a field whose values repeat. Use the exact field identifiers given.
- At most 10, most certain first, each with a one-sentence reason and a confidence 0-1.
  An empty list is a valid answer."""


def user_p(fields: list[dict], kind: str, knowledge: str | None = None, feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + f"Format: {kind}\n\n"
            f"Fields (meaning from profiling; counts from the data):\n{_j(fields)}")


# Trusted sources: which source to trust for which entities
SYSTEM_S = """Some datasets combine records from several sources that report on the same things and disagree.
Decide, from what the fields and values mean:
- whether one field names each record's source;
- whether some sources are trusted for some entities: the entity's own owner, operator, issuer or
  maker reporting about itself (its own website, registry or system), which others copy, estimate or
  report later.
Answer with:
- the source field, and the entity field (the given determinant field that identifies the entity);
- rules: each lists source values (exactly as they appear) and a regular expression matched against
  the entity field's values, selecting the entities those sources are trusted for ('.*' only if
  trusted for all), with a one-sentence reason.
Use only what the values themselves show (a name or code shared by a source and its entities); do not
guess a source's general reputation. If no field names a source, or no source is trusted, give an
empty source_field and no rules."""


def user_s(fields: list[dict], determinants: list[str], kind: str, knowledge: str | None = None,
           feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + f"Format: {kind}\n\n"
            f"Determinant fields (each identifies the entity that other fields' values depend on): {_j(determinants)}\n\n"
            f"Fields (meaning from profiling; values with counts, or examples):\n{_j(fields)}")
