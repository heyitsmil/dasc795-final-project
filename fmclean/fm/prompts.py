"""Prompt templates for the three FM stages.

A: semantic profiling (once per dataset)   -> what each field means
B: issue detection (once per field)        -> issues with selectors + evidence
C: recommendation (once per verified issue)-> one cleaning operation + explanation + risk
"Why?" reuses the issue and its evidence; it never re-runs detection.

PROMPT_VERSION goes into every result file. Change it whenever a prompt changes, and freeze it
before the FM comparison.
"""
from __future__ import annotations

import json

from fmclean.fm.schemas import ACTION_OPS, ISSUE_TYPES
from fmclean.selectors import KINDS

PROMPT_VERSION = "v16"  # v2: domain knowledge in every stage; v3: neutral examples, analyst feedback, categories;
#                        v4: domain-neutral wording in the category prompt
#                        v5: output schemas use anyOf for nullable enums (Claude rejected enum + type list)
#                        v6: category prompt no longer excludes product names (v4 wording made every model
#                            decline to group drug names); only the grouping prompt changed
#                        v7: Stage B judges candidates found by structural statistics (after Cocoon) and may
#                            add issues they missed; a dataset-level call judges dependencies and duplicates
#                        v8: Stage B states the target, analysis-ready values (as Cocoon's type and
#                            missing-value steps assume): numbers without units, missing values empty
#                        v9: Stage A's expected format is that target too, not the forms it sees; Stage B
#                            also gets dependency candidates for empty values the other records can fill
#                        v10: the target is the field's own consistent convention (v9's analysis-ready target
#                            flagged conventions that benchmarks keep, e.g. "98%", "empty", lower-case codes);
#                            analysis-ready form only where a field mixes forms
#                        v11: whether a field mixes forms is decided by Python (a second form in >= 10% of its
#                            values) and stated in the candidates; v10 let the FM decide and it over-flagged
#                        v12: thousands separators are formatting, not a convention (target: the plain number);
#                            new candidates for broken encodings and separators; dependencies with a varied
#                            dependent may break up to 25% (scaled), e.g. several sources disagreeing
#                            (Stage A's expected format says the same about separators)
#                        v13: optional few-shot examples in Stages B and C (after Narayan et al.; without
#                            examples the B and C prompts are identical to v12); new prompts for format
#                            standardisers (F, after CleanAgent) and one-shot JSON structure repair (R, after
#                            Mondal et al.)
#                        v14: the analyst's feedback also goes to Stage A (semantic profile) and B:cross; without
#                            feedback every prompt is identical to v13
#                        v15: one new call (B:propose): the FM proposes, from what the fields mean, which field
#                            determines which; Python checks each against the data. Statistics alone miss real
#                            dependencies that the data breaks often (several sources disagreeing). All other
#                            prompts are unchanged
#                        v16: one new call (B:authority), only when dependency fixes exist: the FM says which
#                            sources are authoritative for which entities (an organisation's own site about its
#                            own products); Python checks it against the other sources. All other prompts are
#                            unchanged


def _feedback(feedback: str | None) -> str:
    """What the analyst decided, changed, asked or said earlier in this session."""
    if not feedback or not feedback.strip():
        return ""
    return ("Analyst feedback earlier in this session (follow these preferences and corrections in your "
            "answer; they override your defaults):\n<feedback>\n" + feedback.strip() + "\n</feedback>\n\n")


def _knowledge(knowledge: str | None) -> str:
    """Documentation supplied by the analyst (data dictionary, survey questions, code tables)."""
    if not knowledge or not knowledge.strip():
        return ""
    return ("Domain knowledge supplied by the analyst (documentation of this data; treat it as authoritative "
            "for field meanings, codes and valid values):\n<knowledge>\n" + knowledge.strip() + "\n</knowledge>\n\n")


def _examples(examples: list[dict] | None) -> str:
    """Few-shot demonstrations (after Narayan et al.): values of this field from OTHER records whose verdict a
    person gave (the analyst's decisions in this session, or labelled records outside the evaluation sample)."""
    if not examples:
        return ""
    return ("Labelled examples from this field (values from other records, judged by a person; use them to learn "
            "the field's conventions and which kinds of values are errors and how they are corrected. They are "
            "examples, not the values to judge):\n<examples>\n" + "\n".join(_j(e) for e in examples)
            + "\n</examples>\n\n")


def _j(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(", ", ": "), default=str)


# ------------------------------------------------------------------ Stage A: semantic profiling
SYSTEM_A = """You are a data analyst preparing to check a dataset for quality problems.
From field names, labels, statistics and example values, infer what the dataset is and what
each field means. Your profile will be used as the expectations against which values are checked.

For every field give: its meaning, a semantic type (e.g. "postal code", "currency amount",
"product category", "ISO date"), the expected format of a clean value: the convention most of the
field's values follow (its usual unit, symbol, case, abbreviation or word for missing); only where the
field clearly mixes several forms of the same thing (a second form in at least 10% of its values), the
analysis-ready form instead (a plain number when the unit is
part of the field's meaning, e.g. 12 for a field of ounces; an empty value for missing); thousands separators are
never part of the expected format (66807, not "66,807"), the allowed values if the
field is categorical (empty list otherwise), a plausible numeric range if numeric (null otherwise),
and whether an empty value is legitimate. Labels may be survey questions or coded API names:
use them. If a field holds codes, say what the codes mean when you know; say "unknown" otherwise.
List relationships between fields that values should satisfy (e.g. start date <= end date).
Describe expectations, not the problems you notice; problems are found in a later step.
If domain knowledge is supplied, base meanings, codes and allowed values on it.
Use the exact field identifiers given."""


def user_a(dataset_name: str, kind: str, n_records: int, fields: list[dict], knowledge: str | None = None,
           feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + f"Dataset: {dataset_name}\nFormat: {kind}\nRecords: {n_records}\n\n"
            f"Fields (with counts, most common values, and value shapes where digits=9 and letters=a):\n{_j(fields)}")


# ------------------------------------------------------------------ Stage B: issue detection
SYSTEM_B_RULES = f"""You are a data-quality analyst. You receive the semantic profile of one field (what it
means and what values to expect) and statistical evidence computed over ALL its values: value
shapes with counts, most common and rare values, placeholder-like values, whitespace/case variants,
numeric summary, and for JSON the type mix and key presence. Identify the data-quality issues in
this field.

Rules:
- Use only these issue types: {", ".join(ISSUE_TYPES)}.
- Describe WHICH values are affected with a selector; it is run over the full data. Do not list rows.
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
    capitalised word=Aa, e.g. "9.9 A.").
  * dependency_violation: values of `field` that differ from the usual value among records (or array items)
    that share the same value of `other_field`.
  Fill unused selector properties with null, [] or false.
- One issue per distinct problem. Make each selector precise: it should match the affected values
  and nothing else. Prefer value_in when the affected values are listed in the evidence.
- Every issue must cite evidence_ids copied exactly from the evidence (e.g. "12:age"). Never invent ids.
- Respect the profile and any domain knowledge: an empty value is not an issue if the field may
  legitimately be empty, and documented codes are valid values, not problems.
- The target is consistency with the field's own convention. A form that most values of the field use
  consistently is the convention, not an issue (e.g. every score written "98%", every missing address
  written "empty", every state code in lower case). Flag the values that break it. Where a field clearly
  mixes several forms of the same quantity, the target is the analysis-ready form (a plain number in the
  field's unit). Thousands separators ("66,807") are formatting, never a convention: the target is the plain
  number ("66807").
- A placeholder for missing ("N/A", "unknown", "-") is an issue when it is mixed into a field of numbers or
  dates, or when several placeholders, or placeholders and empty values, stand for the same thing; the
  target is then an empty value. Domain knowledge overrides all of this when it documents the intended form.
- Confidence is 0-1. Lower it when a value may be legitimate.
- Returning no issues is a valid answer when the field is clean."""

SYSTEM_B = SYSTEM_B_RULES + """

Candidates: statistics computed over ALL values single out groups of values (values that don't fit the
field's type, broken text encodings, thousands separators, each way of writing a unit, rare spellings close to
a common value, possible placeholders for missing values, rare patterns, repeats in an identifier). Judge EVERY candidate, in a judgement with its id:
- is_issue: true only if the candidate's values are a data-quality problem for this field, given its
  meaning, its expected format and any domain knowledge. Statistics only say the values are unusual: a rare
  value can be correct, and one unit or pattern can be the expected one while the others are not.
- issue_type: the type that fits (null when is_issue is false); explanation: one or two sentences.
- Whether a field mixes forms of the same quantity is decided by counting and stated in the candidates
  ("Form check"): only when a second unit, spelling of a unit, or plain numbers make up at least 10% of its
  values. A few odd values (typos, placeholders, an unusual spelling) never make a field mixed. If the form
  check says the field MIXES forms, the target is the analysis-ready form: a plain number in the field's unit
  ("12.0 oz", "12 ounce" and "12" are all 12 for a field of ounces), so every value with a unit or symbol is
  an issue. Otherwise the most common form is the convention, and only values that break it are issues.
The selector of an accepted candidate is built for you from its values. In `issues`, report only problems
that no candidate covers, with selectors and evidence as described above; leave it empty otherwise."""

SYSTEM_DEPENDENCIES = f"""You are a data-quality analyst. Statistics computed over ALL records found candidate
problems that involve whole records or several fields: dependencies ("A determines B": records that share a
value of A almost always share one value of B) with the values that break them, and groups of identical
records. Judge EVERY candidate, in a judgement with its id:
- is_issue: true only if the candidate is a real data-quality problem. For a dependency, that means A really
  determines B given what the fields mean (e.g. a postal code determines its city), so the values that break
  it are errors; false if the dependency is a coincidence of this data (e.g. two unrelated fields).
  For identical records, true only if they are duplicates of one entity rather than legitimate repeats.
- issue_type: one of {", ".join(ISSUE_TYPES)} (null when is_issue is false); explanation: one or two sentences.
Respect any domain knowledge. Leave `issues` empty."""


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


SYSTEM_B_CROSS = SYSTEM_B_RULES + """

This call is about RELATIONSHIPS BETWEEN FIELDS and DUPLICATE RECORDS only. Single-field problems
were already handled; report only cross_field_violation and duplicate_record issues."""


def user_b_cross(relationships: list[dict], field_list: list[str], samples: list[dict], kind: str,
                 knowledge: str | None = None, feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + f"Format: {kind}\nFields: {_j(field_list)}\n\nExpected relationships:\n{_j(relationships)}\n\n"
            f"Sample records (cell ids are '<record_id>:<path>'):\n{_j(samples)}")


# ------------------------------------------------------------------ Stage C: recommendation
SYSTEM_C = f"""You recommend ONE cleaning operation for a verified data-quality issue. A human analyst
reviews it before anything changes, and Python carries it out, so it must be precise.

Operations: {", ".join(ACTION_OPS)}.
* map_values: `mapping` lists each affected value ("from", copied exactly) and its replacement ("to",
  or null to make it empty). Best when there are few distinct affected values.
* regex_replace: Python re.sub with `pattern` and `replacement` (use \\1 for groups).
* trim_whitespace; change_case with `case` = lower|upper|title.
* set_null: make affected values empty. extract_number: keep only the first number.
* flag_only: leave values unchanged and flag them for the analyst (use when the correct value
  cannot be known, e.g. an implausible age).
* drop_records: remove duplicate records.
Fill unused properties with [] or null. Never invent information that is not in the data: if the
true value is unknown, prefer flag_only or set_null over guessing. Explain the change in one or
two sentences and state its risk (what could be lost or wrongly changed)."""


def user_c(issue: dict, semantic: dict | None, affected_values: list[dict], n_cells: int,
           knowledge: str | None = None, feedback: str | None = None, examples: list[dict] | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + _examples(examples) + f"Issue:\n{_j(issue)}\n\nField profile:\n{_j(semantic)}\n\n"
            f"Affected cells: {n_cells}. Distinct affected values with counts:\n{_j(affected_values)}")


# ------------------------------------------------------------------ "Why?"
SYSTEM_WHY = """An analyst asks a question or comments on a cleaning recommendation. Answer in 2-4
sentences using ONLY the evidence provided, citing cell ids. If the evidence is weak, say so plainly.
If the analyst states a preference or correction, acknowledge it and say how it changes the
recommendation (it will be applied to later suggestions)."""


def user_why(issue: dict, recommendation: dict, preview: list[dict], question: str,
             knowledge: str | None = None, feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + f"Issue:\n{_j(issue)}\n\nRecommendation:\n{_j(recommendation)}\n\n"
            f"Before/after preview:\n{_j(preview)}\n\nAnalyst's question: {question}")


# ------------------------------------------------------------------ category standardization
SYSTEM_S1 = """You design a standard set of categories for ONE free-text field, so that values that mean
the same thing can be grouped. You receive the field's label and meaning, and its distinct values
(after merging case/spacing/punctuation variants) with counts.

Use your general knowledge of the domain: recognise abbreviations, nicknames, synonyms, translations,
brand vs. generic names, and misspellings that refer to the same thing (e.g. "NYC", "New York City" and
"new york" are one place). Each category is one meaningful entity with its conventional full name,
not a spelling variant. Keep the list as short as the data allows while not merging different things.
Add one residual category, `unknown_label` (e.g. "Unknown"), for values that cannot be determined.

Optionally define up to 3 attributes for information that some values carry but the category alone
would lose (e.g. a qualifier such as "approximate" or a secondary entity mentioned in the value).
Leave attributes empty if nothing important would be lost.

Set applicable=false (with a reason) only if the values cannot be grouped: free-form sentences, unique
identifiers or codes, personal names of individual people, numbers or dates. Names of products,
organisations, places or other things that can be written in different ways (brand vs. generic names,
abbreviations, misspellings) ARE suitable: their categories are the standard names. Do not invent
categories that no value refers to."""


def user_s1(label: str, semantic: dict | None, n_values: int, groups: list[dict], n_groups: int,
            knowledge: str | None = None, feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback)
            + f"Field: {label}\nMeaning (from profiling): {_j(semantic) if semantic else 'not profiled'}\n"
            f"{n_values} values, {n_groups} distinct after merging case/spacing variants. "
            f"Most frequent {len(groups)} (with their variants):\n{_j(groups)}")


SYSTEM_S2 = """Assign each value of a free-text field to exactly ONE category from the given list.
Use your general knowledge to recognise abbreviations, synonyms, misspellings, brand vs. generic names
and translations. If a value matches no category, is ambiguous, or is not an answer to the field's
question, assign the unknown label. Never create new categories; copy category names exactly.
Return one mapping per input value, copying the value exactly as given. For every defined attribute
give a value (null if it does not apply). Confidence is 0-1."""


def user_s2(label: str, categories: list[dict], attributes: list[dict], unknown_label: str, values: list[dict],
            knowledge: str | None = None, feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback)
            + f"Field: {label}\nCategories:\n{_j(categories)}\nUnknown label: {unknown_label}\n"
            f"Attributes:\n{_j(attributes)}\n\nValues to assign ({len(values)}):\n{_j(values)}")


# ------------------------------------------------------------------ format standardisers (after CleanAgent)
SYSTEM_F = """You choose type-specific standardisers for the fields of a dataset. A library of standardisers
(listed below) rewrites values into one format; Python runs it over every value, leaves values it cannot read
unchanged, and the analyst approves each field before anything changes. You only choose.

For EVERY field you receive, give one entry:
- standardizer: the one whose type matches what the field MEANS (its label, meaning and examples), or null
  when none fits (names, codes, free text, identifiers, categories, measurements with units). A field of
  numbers that are identifiers or codes (postal codes, ids, order numbers) gets null: their leading zeros
  and digits are part of the value.
- target: one of that standardiser's targets. Prefer the format most of the field's values already use; use
  the standard form (ISO dates, E.164 phone numbers, 24-hour times) only when the field mixes formats.
- date_order (dates only): how numeric dates such as 03/04/2020 are written in this field: MDY, DMY or YMD.
  Use "date_order_shown_by_values" when given; otherwise the field's documentation or origin.
- country_code (phone, E.164 only): the calling code for numbers written without one (e.g. "1", "44"),
  only if the data or its documentation shows the country; null otherwise.
- decimal_mark (numbers only): "." or ",".
- reason: one sentence.
Fill unused properties with null. Respect any domain knowledge and analyst feedback."""


def user_f(menu: list[dict], fields: list[dict], kind: str, knowledge: str | None = None,
           feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + f"Format: {kind}\n\nStandardisers:\n{_j(menu)}\n\n"
            f"Fields (with example values, most common first, then rare ones):\n{_j(fields)}")


# ------------------------------------------------------------------ JSON structure repair (after Mondal et al.)
SYSTEM_R = """You repair the STRUCTURE of broken JSON text so that it parses, changing as little as possible.
Fix only syntax: missing or extra commas, brackets and braces; single quotes or missing quotes around keys and
strings; unescaped quotes, backslashes or line breaks inside strings; comments; Python or JavaScript literals
(True, False, None, undefined, NaN) -> true, false, null. Never change, add, drop, reorder or translate any key or
value; keep numbers exactly as written. If a value's boundaries are truly unclear, keep its text inside one
string. Return the repaired text of exactly the part you were given (no surrounding text, no code fences) and
list each change in a few words.

Example (one-shot):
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


# ------------------------------------------------------------------ dependencies proposed from meaning (v15)
SYSTEM_P = """You know what the fields of a dataset mean. List the functional dependencies that hold in the real
world: field A determines field B when every record about the same A must have the same B (a postal code
determines its city; an order id determines its order date; an entity's identifier determines its fixed
attributes). Include dependencies the data may break often, e.g. when several sources report on the same entity
and disagree: those breaks are the errors to find. Do not list coincidences of this data, a field that only
narrows the other down, or pairs where B legitimately varies for one A (a patient id does not determine a visit
date). Use the exact field identifiers given; A must be a field whose values repeat. At most 10, most certain
first, each with a one-sentence reason and a confidence 0-1. An empty list is a valid answer."""


def user_p(fields: list[dict], kind: str, knowledge: str | None = None, feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + f"Format: {kind}\n\n"
            f"Fields (meaning from profiling; counts from the data):\n{_j(fields)}")


SYSTEM_S = """Some datasets combine records from several sources that report on the same entities, and the sources
disagree. Decide from what the fields and their values mean whether one field names each record's source, and
whether some sources are authoritative for some entities: the entity's own owner, operator, issuer or maker
reporting about its own entity (its own website, registry or system), which others copy, estimate or report later.
Answer with the source field, the entity field (one of the given determinant fields: the one identifying the
entity), and rules: each rule lists source values (exactly as they appear in the source field's values) and a
regular expression matched against the entity field's values, selecting the entities those sources are
authoritative for ('.*' only if they are authoritative for every entity). Use only what the values themselves
show (a name or code shared by a source and its entities); do not guess a source's general reputation. If no
field names a source, or no source is authoritative, answer with an empty source_field and no rules. Give a
one-sentence reason per rule."""


def user_s(fields: list[dict], determinants: list[str], kind: str, knowledge: str | None = None,
           feedback: str | None = None) -> str:
    return (_knowledge(knowledge) + _feedback(feedback) + f"Format: {kind}\n\n"
            f"Determinant fields (each identifies the entity that other fields' values depend on): {_j(determinants)}\n\n"
            f"Fields (meaning from profiling; values with counts, or examples):\n{_j(fields)}")
