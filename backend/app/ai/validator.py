"""Post-extraction validation and confidence scoring.

Confidence is an estimate to help users focus review effort. It is never a
guarantee of correctness."""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.schemas.form_schema import (
    CHOICE_TYPES,
    FormSchema,
    QuestionType,
    ValidationWarning,
    WarningCode,
    iter_questions,
)


@dataclass
class ValidationReport:
    passed: bool
    errors: list[str]
    warning_count: int
    overall_confidence: float
    type_breakdown: dict[str, int]
    question_count: int
    section_count: int


def _w(code: WarningCode, msg: str, severity: str = "warning") -> ValidationWarning:
    return ValidationWarning(code=code, message=msg, severity=severity)  # type: ignore[arg-type]


def validate_form(form: FormSchema, low_confidence: float = 0.7) -> ValidationReport:
    errors: list[str] = []
    seen_text: dict[str, str] = {}
    numbers: list[int] = []
    breakdown: dict[str, int] = {}
    confidences: list[float] = []
    count = 0

    for _, q in iter_questions(form):
        count += 1
        breakdown[q.type.value] = breakdown.get(q.type.value, 0) + 1
        penalty = 0.0
        if not q.text.strip():
            q.warnings.append(_w(WarningCode.missing_text, "Question text is missing.", "error"))
            penalty += 0.5
        key = re.sub(r"\W+", " ", q.text.lower()).strip()
        if key and key in seen_text:
            q.warnings.append(_w(WarningCode.duplicate_question, f"Duplicates question {seen_text[key]}."))
            penalty += 0.1
        elif key:
            seen_text[key] = q.number or q.id
        if q.type in CHOICE_TYPES and len(q.options) < 2:
            q.warnings.append(_w(WarningCode.missing_options,
                                 "Choice question has fewer than two response options.", "error"))
            penalty += 0.3
        if q.type == QuestionType.likert and (not q.scale or not q.scale.labels):
            if not any(w.code == WarningCode.missing_scale_labels for w in q.warnings):
                q.warnings.append(_w(WarningCode.missing_scale_labels, "Likert scale labels are missing."))
            penalty += 0.15
        if q.answer_key and q.options:
            valid = {o.value for o in q.options}
            if any(v not in valid for v in q.answer_key.correct_values):
                if not any(w.code == WarningCode.answer_key_mismatch for w in q.warnings):
                    q.warnings.append(_w(WarningCode.answer_key_mismatch, "Answer key does not match the listed options."))
                penalty += 0.2
            if q.type == QuestionType.single_choice and len(q.answer_key.correct_values) > 1:
                q.warnings.append(_w(WarningCode.answer_key_mismatch, "Single-choice question has more than one correct answer."))
                penalty += 0.1
        if q.description and re.search(r"\b(tick|select|circle)\b.*\b(all|any)\b", q.description, re.I) and q.type == QuestionType.single_choice:
            q.warnings.append(_w(WarningCode.unclear_instructions,
                                 "Instructions suggest multiple answers but the question is single choice."))
            penalty += 0.15
        if q.number and q.number.isdigit():
            numbers.append(int(q.number))
        q.confidence = round(max(0.0, min(1.0, q.confidence - penalty)), 3)
        if q.confidence < low_confidence:
            q.warnings.append(_w(WarningCode.low_confidence,
                                 f"Low extraction confidence ({q.confidence:.0%}). Please review.", "info"))
        confidences.append(q.confidence)

    # numbering consistency
    if numbers:
        gaps = [f"{a}→{b}" for a, b in zip(numbers, numbers[1:]) if b not in (a + 1, 1)]
        if gaps:
            form.warnings.append(_w(WarningCode.numbering_gap, f"Question numbering is inconsistent at {', '.join(gaps[:8])}."))
    for u in form.unsupported:
        form.warnings.append(_w(WarningCode.unsupported_structure, u, "info"))

    section_count = sum(1 for s in form.sections if s.questions)
    if count == 0:
        errors.append("No questions could be identified in this document.")
    for _, q in iter_questions(form):
        for w in q.warnings:
            if w.severity == "error" and w.code == WarningCode.missing_text:
                errors.append(f"Question {q.number or q.id} has no text.")
    warning_count = len(form.warnings) + sum(
        1 for _, q in iter_questions(form) for w in q.warnings if w.severity != "info"
    )
    overall = round(sum(confidences) / len(confidences), 3) if confidences else 0.0
    return ValidationReport(
        passed=not errors, errors=errors, warning_count=warning_count, overall_confidence=overall,
        type_breakdown=breakdown, question_count=count, section_count=section_count,
    )
