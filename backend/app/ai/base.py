"""Provider-independent AI service abstraction.

Every extraction engine returns the same *raw extraction* shape (``RAW_SCHEMA``
below, a flat JSON structure that LLM structured-output modes handle well).
``app.ai.normalize`` turns it into the strict universal ``FormSchema``. Swapping
providers therefore never touches the processing pipeline.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.document_processing.parser import ParsedDocument
from app.schemas.form_schema import DOCUMENT_TYPES, QuestionType

QTYPES = [t.value for t in QuestionType if t != QuestionType.section]


class AIProviderError(Exception):
    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.message = message
        self.retryable = retryable


@dataclass
class ExtractionResult:
    raw: dict
    engine: str
    model: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    notes: list[str] = field(default_factory=list)


class ExtractionProvider(ABC):
    name: str = "base"
    sends_data_to_third_party: bool = False

    @abstractmethod
    def extract(self, parsed: ParsedDocument, original: bytes | None = None) -> ExtractionResult: ...


_Q = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "number": {"type": "string", "description": "Question number exactly as printed, or empty."},
        "text": {"type": "string", "description": "Question text verbatim from the document."},
        "description": {"type": "string", "description": "Helper text / instruction attached to this question, or empty."},
        "type": {"type": "string", "enum": QTYPES},
        "required": {"type": "boolean"},
        "options": {"type": "array", "items": {"type": "string"}, "description": "Response options verbatim, in order. Empty if none are printed."},
        "allow_other": {"type": "boolean"},
        "scale_min": {"type": "integer"},
        "scale_max": {"type": "integer"},
        "scale_labels": {"type": "array", "items": {"type": "string"}},
        "statements": {"type": "array", "items": {"type": "string"}, "description": "For Likert grids: the statements sharing one scale."},
        "correct_answers": {"type": "array", "items": {"type": "string"}, "description": "Only if an answer key is printed in the document."},
        "points": {"type": "number"},
        "confidence": {"type": "number", "description": "0..1 confidence in this extraction."},
        "source_excerpt": {"type": "string"},
        "page": {"type": "integer", "description": "Source page number or 0 if unknown."},
        "notes": {"type": "array", "items": {"type": "string"}, "description": "Ambiguities or problems with this question."},
    },
    "required": [
        "number", "text", "description", "type", "required", "options", "allow_other", "scale_min",
        "scale_max", "scale_labels", "statements", "correct_answers", "points", "confidence",
        "source_excerpt", "page", "notes",
    ],
}

RAW_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
        "document_type": {"type": "string", "enum": list(DOCUMENT_TYPES)},
        "instructions": {"type": "string"},
        "is_quiz": {"type": "boolean"},
        "sections": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "questions": {"type": "array", "items": _Q},
                },
                "required": ["title", "description", "questions"],
            },
        },
        "unsupported": {"type": "array", "items": {"type": "string"}, "description": "Document structures that cannot be represented as form questions."},
    },
    "required": ["title", "description", "document_type", "instructions", "is_quiz", "sections", "unsupported"],
}


def empty_question(**kw) -> dict:
    q = {
        "number": "", "text": "", "description": "", "type": "short_text", "required": False,
        "options": [], "allow_other": False, "scale_min": 0, "scale_max": 0, "scale_labels": [],
        "statements": [], "correct_answers": [], "points": 0, "confidence": 0.8,
        "source_excerpt": "", "page": 0, "notes": [],
    }
    q.update(kw)
    return q
