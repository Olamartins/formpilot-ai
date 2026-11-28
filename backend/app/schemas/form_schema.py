"""Universal form schema (versioned).

This is the central contract between the document-intelligence engine, the
editor UI and every publishing/export provider. It is deliberately independent
of Google Forms and Microsoft Forms.

Versioning: ``schema_version`` is stored with every form. Breaking changes must
bump the version and add an upgrader in ``upgrade_schema``.
"""
from __future__ import annotations

import re
from enum import Enum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION = "1.0"


class QuestionType(str, Enum):
    short_text = "short_text"
    long_text = "long_text"
    single_choice = "single_choice"
    multiple_choice = "multiple_choice"
    dropdown = "dropdown"
    rating = "rating"
    likert = "likert"
    date = "date"
    number = "number"
    true_false = "true_false"
    section = "section"


CHOICE_TYPES = {QuestionType.single_choice, QuestionType.multiple_choice, QuestionType.dropdown}
DOCUMENT_TYPES = ("survey", "questionnaire", "quiz", "exam", "assessment", "evaluation", "feedback", "form", "other")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class WarningCode(str, Enum):
    missing_text = "missing_text"
    duplicate_question = "duplicate_question"
    missing_options = "missing_options"
    numbering_gap = "numbering_gap"
    invalid_type = "invalid_type"
    missing_scale_labels = "missing_scale_labels"
    unclear_instructions = "unclear_instructions"
    unsupported_structure = "unsupported_structure"
    answer_key_mismatch = "answer_key_mismatch"
    low_confidence = "low_confidence"
    ambiguous_type = "ambiguous_type"


class ValidationWarning(Strict):
    code: WarningCode
    message: str
    severity: Literal["info", "warning", "error"] = "warning"


class SourceRef(Strict):
    page: int | None = None
    paragraph_index: int | None = None
    excerpt: str | None = Field(default=None, max_length=500)


class Option(Strict):
    label: str = Field(min_length=1, max_length=1000)
    value: str = Field(min_length=1, max_length=300)


class ScaleConfig(Strict):
    min: int = 1
    max: int = 5
    min_label: str | None = None
    max_label: str | None = None
    # Ordered labels for every point on a Likert scale (len == max - min + 1).
    labels: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check(self):
        if self.max <= self.min:
            raise ValueError("scale max must be greater than min")
        if self.max - self.min > 10:
            raise ValueError("scale range must not exceed 11 points")
        if self.labels and len(self.labels) != self.max - self.min + 1:
            raise ValueError("labels must contain one entry per scale point")
        return self


class AnswerKey(Strict):
    correct_values: list[str] = Field(default_factory=list)
    points: float | None = Field(default=None, ge=0)
    explanation: str | None = None


class Question(Strict):
    id: str = Field(pattern=r"^[A-Za-z0-9_\-]{1,80}$")
    number: str | None = Field(default=None, max_length=20)
    text: str = Field(max_length=5000)
    description: str | None = Field(default=None, max_length=5000)
    type: QuestionType
    required: bool = False
    options: list[Option] = Field(default_factory=list)
    allow_other: bool = False
    scale: ScaleConfig | None = None
    # For a Likert block: the statements that share the scale (grid rows).
    statements: list[str] = Field(default_factory=list)
    answer_key: AnswerKey | None = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    warnings: list[ValidationWarning] = Field(default_factory=list)
    source: SourceRef | None = None

    @field_validator("options")
    @classmethod
    def _unique_values(cls, v: list[Option]):
        seen = set()
        for o in v:
            if o.value in seen:
                raise ValueError(f"duplicate option value '{o.value}'")
            seen.add(o.value)
        return v


class Section(Strict):
    id: str = Field(pattern=r"^[A-Za-z0-9_\-]{1,80}$")
    title: str = Field(default="", max_length=500)
    description: str = Field(default="", max_length=5000)
    questions: list[Question] = Field(default_factory=list)
    sections: list["Section"] = Field(default_factory=list)  # nested sub-sections


class ScoringConfig(Strict):
    is_quiz: bool = False
    total_points: float | None = None
    pass_mark: float | None = None


class FormSchema(Strict):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    title: str = Field(min_length=1, max_length=300)
    description: str = Field(default="", max_length=10000)
    document_type: Literal[DOCUMENT_TYPES] = "questionnaire"  # type: ignore[valid-type]
    language: str = Field(default="en", max_length=10)
    instructions: str = Field(default="", max_length=10000)
    sections: list[Section] = Field(min_length=1)
    scoring: ScoringConfig = Field(default_factory=ScoringConfig)
    warnings: list[ValidationWarning] = Field(default_factory=list)
    unsupported: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_ids(self):
        ids: set[str] = set()
        for s in iter_sections(self.sections):
            if s.id in ids:
                raise ValueError(f"duplicate id '{s.id}'")
            ids.add(s.id)
            for q in s.questions:
                if q.id in ids:
                    raise ValueError(f"duplicate id '{q.id}'")
                ids.add(q.id)
        return self


Section.model_rebuild()


def iter_sections(sections: list[Section]):
    for s in sections:
        yield s
        yield from iter_sections(s.sections)


def iter_questions(form: FormSchema):
    for s in iter_sections(form.sections):
        for q in s.questions:
            yield s, q


def slugify_value(label: str, fallback: str) -> str:
    v = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:60]
    return v or fallback


def upgrade_schema(data: dict) -> dict:
    """Upgrade stored schemas to the current version (no-op for 1.0)."""
    version = data.get("schema_version", "1.0")
    if version == SCHEMA_VERSION:
        return data
    raise ValueError(f"Unsupported schema version {version}")


FormSchemaJSON = Annotated[dict, "Serialized FormSchema"]
