"""JSON Schema that both AI providers must follow (structured output).

One schema is shared by Gemini (primary) and Groq (fallback). Groq's strict mode
needs every property listed as required and additionalProperties false, so
strict_schema() derives that variant from the same definition.

The completeness breakdown and the project brief are not requested from the AI:
the server builds them from the validated requirements (validation/normalize.py),
so they always agree with the evidence-checked items.

Kept deliberately lean for speed: constrained decoding gets slower and less
reliable as a schema grows, so this has no descriptions or item-count
constraints. Sizes and wording rules live in the prompt, and the server
enforces every limit again in validation/normalize.py.
"""

import copy

from ..validation.categories import (
    PRIORITIES,
    REQUIREMENT_CATEGORIES,
    REQUIREMENT_STATUSES,
)

_STR = {"type": "string"}
_STR_LIST = {"type": "array", "items": _STR}


def _obj(properties, required=None):
    return {"type": "object", "properties": properties, "required": required or list(properties)}


ANALYSIS_SCHEMA = _obj(
    {
        "projectTitle": _STR,
        "requirements": {
            "type": "array",
            "items": _obj(
                {
                    "id": _STR,
                    "status": {"type": "string", "enum": REQUIREMENT_STATUSES},
                    "category": {"type": "string", "enum": REQUIREMENT_CATEGORIES},
                    "title": _STR,
                    "detail": _STR,
                    "reason": _STR,
                    "evidence": _STR_LIST,
                },
                ["id", "status", "category", "title", "detail", "evidence"],
            ),
        },
        "conflicts": {
            "type": "array",
            "items": _obj(
                {
                    "id": _STR,
                    "category": {"type": "string", "enum": REQUIREMENT_CATEGORIES},
                    "title": _STR,
                    "explanation": _STR,
                    "evidence": _STR_LIST,
                    "question": _STR,
                }
            ),
        },
        "questions": {
            "type": "array",
            "items": _obj(
                {
                    "priority": {"type": "string", "enum": PRIORITIES},
                    "question": _STR,
                    "impact": _STR,
                    "relatedIds": _STR_LIST,
                }
            ),
        },
        "checklist": {"type": "array", "items": _obj({"text": _STR, "requirementIds": _STR_LIST})},
    }
)


def strict_schema(schema):
    """Copy of `schema` for strict structured outputs: all properties required, no extras."""
    result = copy.deepcopy(schema)

    def visit(node):
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                node["required"] = list(node["properties"])
                node["additionalProperties"] = False
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    visit(result)
    return result
