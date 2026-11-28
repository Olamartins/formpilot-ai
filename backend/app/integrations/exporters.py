"""Export providers driven purely by the universal FormSchema."""
from __future__ import annotations

import csv
import io
import json

from app.schemas.form_schema import FormSchema, Question, QuestionType, iter_questions, iter_sections

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

TYPE_LABEL = {
    "short_text": "Short answer", "long_text": "Paragraph", "single_choice": "Single choice",
    "multiple_choice": "Multiple choice", "dropdown": "Dropdown", "rating": "Rating", "likert": "Likert scale",
    "date": "Date", "number": "Number", "true_false": "True / False", "section": "Section",
}


def export_json(form: FormSchema) -> bytes:
    return json.dumps(form.model_dump(mode="json"), indent=2, ensure_ascii=False).encode("utf-8")


def export_csv(form: FormSchema) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["section", "question_id", "number", "question", "type", "required", "options", "scale",
                "statements", "correct_answers", "points", "confidence", "warnings"])
    for s, q in iter_questions(form):
        scale = f"{q.scale.min}-{q.scale.max}" + (f" ({' | '.join(q.scale.labels)})" if q.scale and q.scale.labels else "") if q.scale else ""
        w.writerow([s.title, q.id, q.number or "", q.text, q.type.value, "yes" if q.required else "no",
                    " | ".join(o.label for o in q.options), scale, " | ".join(q.statements),
                    " | ".join(_correct_labels(q)), q.answer_key.points if q.answer_key and q.answer_key.points else "",
                    q.confidence, " | ".join(x.message for x in q.warnings)])
    return ("﻿" + buf.getvalue()).encode("utf-8")  # BOM for Excel


def _correct_labels(q: Question) -> list[str]:
    if not q.answer_key:
        return []
    by_val = {o.value: o.label for o in q.options}
    return [by_val.get(v, v) for v in q.answer_key.correct_values]


def _answer_choices(q: Question) -> list[str]:
    if q.type in (QuestionType.single_choice, QuestionType.multiple_choice, QuestionType.dropdown, QuestionType.true_false):
        return [o.label for o in q.options] + (["Other"] if q.allow_other else [])
    if q.type == QuestionType.rating and q.scale:
        return [str(i) for i in range(q.scale.min, q.scale.max + 1)]
    if q.type == QuestionType.likert and q.scale:
        return q.scale.labels or [str(i) for i in range(q.scale.min, q.scale.max + 1)]
    return []


def _flatten_for_numbering(form: FormSchema):
    """Yield (section_title, section_description, [(number, text, choices, hint, correct)])."""
    n = 0
    for s in iter_sections(form.sections):
        items = []
        for q in s.questions:
            choices = _answer_choices(q)
            hint = ""
            if q.type == QuestionType.multiple_choice:
                hint = "(Select all that apply)"
            elif q.type == QuestionType.rating and q.scale:
                ends = " – ".join(x for x in (q.scale.min_label, q.scale.max_label) if x)
                hint = f"(Rate from {q.scale.min} to {q.scale.max}{': ' + ends if ends else ''})"
            elif q.type == QuestionType.date:
                hint = "(Date)"
            elif q.type == QuestionType.number:
                hint = "(Number)"
            if q.type == QuestionType.likert and q.statements:
                for st in q.statements:
                    n += 1
                    items.append((n, f"{q.text} — {st}" if q.text else st, choices, "", [], q.required, q.description))
            else:
                n += 1
                items.append((n, q.text, choices, hint, _correct_labels(q), q.required, q.description))
        yield s.title, s.description, items


def export_microsoft_docx(form: FormSchema) -> bytes:
    """Word document laid out for Microsoft Forms Quick Import.

    Layout follows Microsoft's Quick Import guidance: one numbered question per
    paragraph, each option on its own line directly beneath it, section
    headings as Word headings, and nothing between a question and its options.
    """
    import docx
    from docx.shared import Pt

    d = docx.Document()
    st = d.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)
    d.add_heading(form.title, level=0)
    if form.description:
        d.add_paragraph(form.description)
    if form.instructions:
        d.add_paragraph(form.instructions)
    for title, desc, items in _flatten_for_numbering(form):
        if title:
            d.add_heading(title, level=1)
        if desc:
            d.add_paragraph(desc)
        for n, text, choices, hint, correct, required, qdesc in items:
            label = f"{n}. {text}"
            if hint:
                label += f" {hint}"
            d.add_paragraph(label)
            for i, c in enumerate(choices):
                d.add_paragraph(f"{LETTERS[i] if i < 26 else i + 1}. {c}")
            if correct:
                idx = [choices.index(c) for c in correct if c in choices]
                ans = ", ".join(LETTERS[i] for i in idx) if idx else ", ".join(correct)
                d.add_paragraph(f"Answer: {ans}")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def export_docx(form: FormSchema) -> bytes:
    """Human-readable printable Word version (same layout as Quick Import)."""
    return export_microsoft_docx(form)


def export_pdf(form: FormSchema) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    from xml.sax.saxutils import escape

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm,
                            bottomMargin=18 * mm, title=form.title, author="FormPilot AI")
    ss = getSampleStyleSheet()
    opt = ParagraphStyle("opt", parent=ss["BodyText"], leftIndent=14, spaceAfter=1)
    story = [Paragraph(escape(form.title), ss["Title"])]
    for txt in (form.description, form.instructions):
        if txt:
            story += [Paragraph(escape(txt), ss["BodyText"]), Spacer(1, 6)]
    for title, desc, items in _flatten_for_numbering(form):
        if title:
            story.append(Paragraph(escape(title), ss["Heading2"]))
        if desc:
            story.append(Paragraph(escape(desc), ss["BodyText"]))
        for n, text, choices, hint, correct, required, qdesc in items:
            q = f"<b>{n}. {escape(text)}</b>" + (" <font color='#c0392b'>*</font>" if required else "")
            if hint:
                q += f" <i>{escape(hint)}</i>"
            story.append(Spacer(1, 4))
            story.append(Paragraph(q, ss["BodyText"]))
            if qdesc:
                story.append(Paragraph(f"<i>{escape(qdesc)}</i>", opt))
            for c in choices:
                story.append(Paragraph(f"&#9744; {escape(c)}", opt))
            if not choices:
                story.append(Paragraph("_" * 70, opt))
    doc.build(story)
    return buf.getvalue()


EXPORTERS = {
    "json": (export_json, "application/json", "json"),
    "csv": (export_csv, "text/csv; charset=utf-8", "csv"),
    "docx": (export_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"),
    "pdf": (export_pdf, "application/pdf", "pdf"),
    "microsoft": (export_microsoft_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"),
}
