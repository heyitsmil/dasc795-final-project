"""JSON schemas for each stage's output.

Written to satisfy the strictest provider (OpenAI strict mode): every property is required,
additionalProperties is false everywhere, and "optional" values are nullable instead of absent.
"""
from fmclean.selectors import KINDS, OPS

ISSUE_TYPES = [
    "missing_value",        # value absent where one is expected
    "disguised_missing",    # placeholder standing in for missing ("N/A", "UNK", 0000-00-00, 999)
    "format_inconsistency", # same kind of value written in different formats
    "whitespace_or_case",   # stray spaces, inconsistent capitalisation
    "typo_variant",         # misspelling of a value that appears elsewhere
    "synonym_variant",      # abbreviation, nickname or synonym of a value used elsewhere (same meaning)
    "invalid_domain_value", # outside the set/range of valid values for the field's meaning
    "misplaced_value",      # value belongs in another field
    "imprecise_value",      # vague or hedged value ("5ish", "about 10 months", "16?")
    "unit_inconsistency",   # same quantity in different units ("14 weeks" vs "3")
    "type_mismatch",        # wrong data type (text in a numeric field, number stored as string in JSON)
    "outlier",              # implausible magnitude
    "cross_field_violation",# contradicts another field in the same record
    "duplicate_record",     # the same entity recorded twice
    "structural_inconsistency",  # JSON: same information under different keys/shapes
    "multiple_values",      # several values packed into one cell ("Baby, Pookie")
    "other",
]


def _nullable(t: str) -> dict:
    return {"type": [t, "null"]}


def _nullable_enum(values: list[str]) -> dict:
    """One of `values`, or null. Written as anyOf: Claude's structured outputs reject an enum combined
    with a type list (["string", "null"]); anyOf is accepted by Claude, OpenAI strict mode and Gemini."""
    return {"anyOf": [{"type": "string", "enum": list(values)}, {"type": "null"}]}


SEMANTIC_PROFILE = {
    "type": "object",
    "additionalProperties": False,
    "required": ["dataset_description", "fields", "relationships"],
    "properties": {
        "dataset_description": {"type": "string"},
        "fields": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["field", "meaning", "semantic_type", "expected_format", "allowed_values",
                             "plausible_min", "plausible_max", "can_be_empty", "notes"],
                "properties": {
                    "field": {"type": "string"},
                    "meaning": {"type": "string"},
                    "semantic_type": {"type": "string"},
                    "expected_format": _nullable("string"),
                    "allowed_values": {"type": "array", "items": {"type": "string"}},
                    "plausible_min": _nullable("number"),
                    "plausible_max": _nullable("number"),
                    "can_be_empty": {"type": "boolean"},
                    "notes": _nullable("string"),
                },
            },
        },
        "relationships": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["fields", "description"],
                "properties": {"fields": {"type": "array", "items": {"type": "string"}},
                               "description": {"type": "string"}},
            },
        },
    },
}

SELECTOR = {
    "type": "object",
    "additionalProperties": False,
    "required": ["kind", "field", "pattern", "values", "min", "max", "other_field", "op", "key_fields",
                 "include_empty"],
    "properties": {
        "kind": {"type": "string", "enum": KINDS},
        "field": {"type": "string"},
        "pattern": _nullable("string"),
        "values": {"type": "array", "items": {"type": "string"}},
        "min": _nullable("number"),
        "max": _nullable("number"),
        "other_field": _nullable("string"),
        "op": _nullable_enum(list(OPS)),
        "key_fields": {"type": "array", "items": {"type": "string"}},
        "include_empty": {"type": "boolean"},
    },
}

ISSUES = {
    "type": "object",
    "additionalProperties": False,
    "required": ["issues"],
    "properties": {
        "issues": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["issue_type", "selector", "explanation", "evidence_ids", "confidence"],
                "properties": {
                    "issue_type": {"type": "string", "enum": ISSUE_TYPES},
                    "selector": SELECTOR,
                    "explanation": {"type": "string"},
                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                    "confidence": {"type": "number"},
                },
            },
        }
    },
}

# v7: Stage B judges the candidates Python found (fmclean/candidates.py) and may add issues they missed.
JUDGED_ISSUES = {
    "type": "object",
    "additionalProperties": False,
    "required": ["judgements", "issues"],
    "properties": {
        "judgements": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["candidate", "is_issue", "issue_type", "explanation", "confidence"],
                "properties": {
                    "candidate": {"type": "string"},
                    "is_issue": {"type": "boolean"},
                    "issue_type": _nullable_enum(ISSUE_TYPES),
                    "explanation": {"type": "string"},
                    "confidence": {"type": "number"},
                },
            },
        },
        "issues": ISSUES["properties"]["issues"],
    },
}

ACTION_OPS = ["map_values", "regex_replace", "trim_whitespace", "change_case", "set_null", "extract_number",
              "flag_only", "drop_records"]

RECOMMENDATION = {
    "type": "object",
    "additionalProperties": False,
    "required": ["op", "mapping", "pattern", "replacement", "case", "explanation", "risk"],
    "properties": {
        "op": {"type": "string", "enum": ACTION_OPS},
        "mapping": {
            "type": "array",
            "items": {"type": "object", "additionalProperties": False, "required": ["from", "to"],
                      "properties": {"from": {"type": "string"}, "to": _nullable("string")}},
        },
        "pattern": _nullable("string"),
        "replacement": _nullable("string"),
        "case": _nullable_enum(["lower", "upper", "title"]),
        "explanation": {"type": "string"},
        "risk": {"type": "string"},
    },
}

EXPLANATION = {
    "type": "object",
    "additionalProperties": False,
    "required": ["answer", "cited_ids"],
    "properties": {"answer": {"type": "string"}, "cited_ids": {"type": "array", "items": {"type": "string"}}},
}

# ------------------------------------------------------------------ category standardization
CATEGORY_PROPOSAL = {
    "type": "object",
    "additionalProperties": False,
    "required": ["applicable", "reason", "categories", "attributes", "unknown_label"],
    "properties": {
        "applicable": {"type": "boolean"},
        "reason": {"type": "string"},
        "categories": {
            "type": "array",
            "items": {"type": "object", "additionalProperties": False, "required": ["name", "description"],
                      "properties": {"name": {"type": "string"}, "description": {"type": "string"}}},
        },
        "attributes": {
            "type": "array",
            "items": {"type": "object", "additionalProperties": False, "required": ["name", "description", "kind"],
                      "properties": {"name": {"type": "string"}, "description": {"type": "string"},
                                     "kind": {"type": "string", "enum": ["text", "yes_no"]}}},
        },
        "unknown_label": {"type": "string"},
    },
}

CATEGORY_MAPPING = {
    "type": "object",
    "additionalProperties": False,
    "required": ["mappings"],
    "properties": {
        "mappings": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["value", "category", "attributes", "confidence"],
                "properties": {
                    "value": {"type": "string"},
                    "category": {"type": "string"},
                    "attributes": {
                        "type": "array",
                        "items": {"type": "object", "additionalProperties": False, "required": ["name", "value"],
                                  "properties": {"name": {"type": "string"}, "value": {"type": ["string", "null"]}}},
                    },
                    "confidence": {"type": "number"},
                },
            },
        }
    },
}

# ------------------------------------------------------------------ format standardisers (after CleanAgent)
STANDARDIZER_NAMES = ["date", "time", "phone", "email", "url", "number", "boolean"]

FORMAT_PLAN = {
    "type": "object",
    "additionalProperties": False,
    "required": ["fields"],
    "properties": {
        "fields": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["field", "standardizer", "target", "date_order", "country_code", "decimal_mark", "reason"],
                "properties": {
                    "field": {"type": "string"},
                    "standardizer": _nullable_enum(STANDARDIZER_NAMES),
                    "target": _nullable("string"),
                    "date_order": _nullable_enum(["MDY", "DMY", "YMD"]),
                    "country_code": _nullable("string"),
                    "decimal_mark": _nullable_enum([".", ","]),
                    "reason": {"type": "string"},
                },
            },
        }
    },
}

# ------------------------------------------------------------------ JSON structure repair (after Mondal et al.)
JSON_REPAIR = {
    "type": "object",
    "additionalProperties": False,
    "required": ["repaired", "changes"],
    "properties": {"repaired": {"type": "string"}, "changes": {"type": "array", "items": {"type": "string"}}},
}

# ------------------------------------------------------------------ dependencies proposed from meaning (prompt v15)
DEPENDENCY_PROPOSALS = {
    "type": "object",
    "additionalProperties": False,
    "required": ["dependencies"],
    "properties": {
        "dependencies": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["determinant", "dependent", "reason", "confidence"],
                "properties": {"determinant": {"type": "string"}, "dependent": {"type": "string"},
                               "reason": {"type": "string"}, "confidence": {"type": "number"}},
            },
        }
    },
}


SOURCE_AUTHORITY = {
    "type": "object",
    "additionalProperties": False,
    "required": ["source_field", "entity_field", "rules"],
    "properties": {
        "source_field": {"type": "string"},
        "entity_field": {"type": "string"},
        "rules": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["sources", "entity_pattern", "reason"],
                "properties": {"sources": {"type": "array", "items": {"type": "string"}},
                               "entity_pattern": {"type": "string"}, "reason": {"type": "string"}},
            },
        },
    },
}
