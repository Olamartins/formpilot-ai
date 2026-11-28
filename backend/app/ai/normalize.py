"""Raw extraction -> strict universal FormSchema."""
from __future__ import annotations

import re

from app.schemas.form_schema import (
    DOCUMENT_TYPES,
    AnswerKey,
    FormSchema,
    Option,
    Question,
    QuestionType,
    ScaleConfig,
    ScoringConfig,
    Section,
    SourceRef,
    ValidationWarning,
    WarningCode,
    slugify_value,
)

LETTER_RX = re.compile(r"^\(?([A-Ha-h])[.)]?$")


def _s(v, limit: int = 5000) -> str:
    return (str(v) if v is not None else "").strip()[:limit]


def _clean_option(label: str) -> str:
    return re.sub(r"^\s*(?:\(?[a-hA-H][.)]|[\-•●▪◦○☐□]|\d{1,2}[.)])\s+", "", label).strip()


def normalize(raw: dict, fallback_title: str = "Untitled form") -> FormSchema:
    sections: list[Section] = []
    unsupported = [_s(u, 500) for u in raw.get("unsupported", []) if _s(u)]
    qn = 0
    for si, rs in enumerate(raw.get("sections") or [], start=1):
        questions: list[Question] = []
        for rq in rs.get("questions") or []:
            text = _s(rq.get("text"))
            qn += 1
            qid = f"question_{qn:03d}"
            warnings: list[ValidationWarning] = []
            try:
                qtype = QuestionType(rq.get("type") or "short_text")
            except ValueError:
                warnings.append(ValidationWarning(code=WarningCode.invalid_type, message=f"Unknown question type '{rq.get('type')}' replaced with short_text."))
                qtype = QuestionType.short_text
            if qtype == QuestionType.section:
                qtype = QuestionType.short_text
            opts: list[Option] = []
            seen: set[str] = set()
            for i, label in enumerate(rq.get("options") or [], start=1):
                label = _clean_option(_s(label, 1000))
                if not label:
                    continue
                val = slugify_value(label, f"option_{i}")
                base, n = val, 2
                while val in seen:
                    val = f"{base}_{n}"
                    n += 1
                seen.add(val)
                opts.append(Option(label=label, value=val))
            if qtype == QuestionType.true_false and not opts:
                opts = [Option(label="True", value="true"), Option(label="False", value="false")]

            scale = None
            labels = [_s(x, 200) for x in (rq.get("scale_labels") or []) if _s(x)]
            if qtype == QuestionType.likert:
                if not labels and opts:
                    labels = [o.label for o in opts]
                    opts = []
                n = len(labels)
                if n >= 2 and n <= 11:
                    scale = ScaleConfig(min=1, max=n, labels=labels, min_label=labels[0], max_label=labels[-1])
                else:
                    smin, smax = int(rq.get("scale_min") or 1), int(rq.get("scale_max") or 5)
                    if smax <= smin or smax - smin > 10:
                        smin, smax = 1, 5
                    scale = ScaleConfig(min=smin, max=smax)
                    warnings.append(ValidationWarning(code=WarningCode.missing_scale_labels, message="Likert scale labels could not be identified."))
            elif qtype == QuestionType.rating:
                smin, smax = int(rq.get("scale_min") or 1), int(rq.get("scale_max") or 5)
                if smax <= smin or smax - smin > 10:
                    warnings.append(ValidationWarning(code=WarningCode.missing_scale_labels, message=f"Scale range {smin}-{smax} is not supported; defaulted to 1-5."))
                    smin, smax = 1, 5
                scale = ScaleConfig(
                    min=smin, max=smax,
                    min_label=labels[0] if labels else None,
                    max_label=labels[-1] if len(labels) > 1 else None,
                )
                opts = []

            answer = None
            correct = [_s(c, 500) for c in (rq.get("correct_answers") or []) if _s(c)]
            if correct:
                values: list[str] = []
                unmatched: list[str] = []
                for c in correct:
                    v = _match_answer(c, opts)
                    if v:
                        values.append(v)
                    elif opts:
                        unmatched.append(c)
                    else:
                        values.append(c)  # free-text expected answer
                if unmatched:
                    warnings.append(ValidationWarning(code=WarningCode.answer_key_mismatch,
                                                      message=f"Answer key value(s) {unmatched} do not match any option."))
                pts = rq.get("points") or 0
                answer = AnswerKey(correct_values=values, points=float(pts) if pts else None)

            for note in rq.get("notes") or []:
                if _s(note):
                    warnings.append(ValidationWarning(code=WarningCode.ambiguous_type, message=_s(note, 500), severity="info"))

            page = rq.get("page") or None
            excerpt = _s(rq.get("source_excerpt"), 500) or None
            questions.append(Question(
                id=qid,
                number=_s(rq.get("number"), 20) or None,
                text=text,
                description=_s(rq.get("description")) or None,
                type=qtype,
                required=bool(rq.get("required")),
                options=opts,
                allow_other=bool(rq.get("allow_other")) and qtype in (QuestionType.single_choice, QuestionType.multiple_choice),
                scale=scale,
                statements=[_s(x, 1000) for x in (rq.get("statements") or []) if _s(x)] if qtype == QuestionType.likert else [],
                answer_key=answer,
                confidence=max(0.0, min(1.0, float(rq.get("confidence") if rq.get("confidence") is not None else 0.8))),
                warnings=warnings,
                source=SourceRef(page=int(page) if page else None, excerpt=excerpt) if (page or excerpt) else None,
            ))
        sections.append(Section(
            id=f"section_{si:03d}", title=_s(rs.get("title"), 500), description=_s(rs.get("description")),
            questions=questions,
        ))
    if not sections:
        sections = [Section(id="section_001", title="", questions=[])]
    doc_type = raw.get("document_type") if raw.get("document_type") in DOCUMENT_TYPES else "questionnaire"
    total = sum((q.answer_key.points or 0) for s in sections for q in s.questions if q.answer_key) or None
    return FormSchema(
        title=_s(raw.get("title"), 300) or fallback_title,
        description=_s(raw.get("description"), 10000),
        document_type=doc_type,
        instructions=_s(raw.get("instructions"), 10000),
        sections=sections,
        scoring=ScoringConfig(is_quiz=bool(raw.get("is_quiz")), total_points=total),
        unsupported=unsupported,
    )


def _match_answer(ans: str, opts: list[Option]) -> str | None:
    a = ans.strip()
    m = LETTER_RX.match(a)
    if m and opts:
        idx = ord(m.group(1).lower()) - ord("a")
        if 0 <= idx < len(opts):
            return opts[idx].value
    al = re.sub(r"^\(?[a-hA-H][.)]\s*", "", a).lower().strip(" .")
    for o in opts:
        if o.label.lower().strip(" .") == al or o.value == al:
            return o.value
    return None
