"""Document conversion pipeline.

ingest -> parse -> OCR (only if needed) -> AI interpretation -> normalise to the
universal schema -> validate + confidence scoring -> persist.

Runs as a background task; status/stage/progress are persisted so the UI can
poll. A conversion is only marked completed after validation passes.
"""
from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timezone

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.base import AIProviderError, ExtractionProvider
from app.ai.heuristic import HeuristicProvider
from app.ai.normalize import normalize
from app.ai.validator import validate_form
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.document_processing.parser import parse_document
from app.models import Conversion, Document, Form, FormQuestion, FormSection, Profile, QuestionOption
from app.schemas.form_schema import FormSchema, Section
from app.services.storage import get_storage

log = logging.getLogger(__name__)


def choose_provider(db: Session, user_id: uuid.UUID) -> tuple[ExtractionProvider, str | None]:
    """Returns (provider, note). Third-party AI is used only with explicit consent."""
    s = get_settings()
    if s.ai_provider == "anthropic" and s.anthropic_api_key:
        profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
        if profile and profile.ai_processing_consent:
            from app.ai.anthropic_provider import AnthropicProvider

            return AnthropicProvider(), None
        return HeuristicProvider(), ("AI-assisted extraction was not used because you have not consented to "
                                     "third-party AI processing. Enable it in Settings → Privacy for better accuracy.")
    return HeuristicProvider(), None


def _set(db: Session, conv: Conversion, **kw) -> None:
    for k, v in kw.items():
        setattr(conv, k, v)
    db.commit()


def run_conversion(conversion_id: uuid.UUID, provider: ExtractionProvider | None = None) -> None:
    db = SessionLocal()
    try:
        _run(db, conversion_id, provider)
    finally:
        db.close()


def _run(db: Session, conversion_id: uuid.UUID, provider: ExtractionProvider | None) -> None:
    s = get_settings()
    conv = db.get(Conversion, conversion_id)
    if conv is None:
        return
    doc = db.get(Document, conv.document_id)
    started = time.monotonic()
    _set(db, conv, status="processing", stage="parsing", progress=10, started_at=datetime.now(timezone.utc), error_message=None)
    try:
        if doc is None or not doc.storage_key:
            raise _Fail("The source document is no longer available.")
        data = get_storage().get(doc.storage_key)
        parsed = parse_document(data, doc.file_type, s.ocr_min_chars_per_page)
        _set(db, conv, stage="ocr" if parsed.ocr_pages else "interpreting", progress=30, used_ocr=parsed.used_ocr)

        notes: list[str] = list(parsed.warnings)
        if provider is None:
            provider, note = choose_provider(db, conv.user_id)
            if note:
                notes.append(note)
        if parsed.ocr_pages and not parsed.used_ocr and not provider.sends_data_to_third_party:
            if len(parsed.ocr_pages) == (parsed.page_count or 0):
                raise _Fail("This PDF appears to be a scanned image and no OCR engine is available. "
                            "Install PaddleOCR on the server or enable AI-assisted processing.")
        if not parsed.blocks and not parsed.ocr_pages:
            raise _Fail("No readable text was found in this document.")

        _set(db, conv, stage="interpreting", progress=45, engine=provider.name)
        result = _extract_with_retry(provider, parsed, data)
        _set(db, conv, stage="validating", progress=75, model=result.model,
             input_tokens=result.input_tokens, output_tokens=result.output_tokens,
             cost_usd=round(result.input_tokens / 1e6 * s.ai_input_cost_per_mtok
                            + result.output_tokens / 1e6 * s.ai_output_cost_per_mtok, 5))

        try:
            form = normalize(result.raw, fallback_title=doc.original_filename.rsplit(".", 1)[0])
        except ValidationError as e:
            log.warning("schema validation failed: %s", e)
            raise _Fail("The extracted structure did not pass schema validation.") from e
        for n in notes:
            if "OCR" in n or "scanned" in n:
                form.unsupported.append(n)
        report = validate_form(form, s.low_confidence_threshold)
        if not report.passed:
            raise _Fail(" ".join(report.errors))

        _set(db, conv, stage="saving", progress=90)
        save_form_version(db, conv, form)
        warnings = [w.model_dump(mode="json") for w in form.warnings] + [
            {"code": "notice", "message": n, "severity": "info"} for n in notes if "OCR" not in n and "scanned" not in n
        ]
        status = "completed_with_warnings" if report.warning_count else "completed"
        _set(db, conv, status=status, stage="done", progress=100, title=form.title, document_type=form.document_type,
             section_count=report.section_count, question_count=report.question_count,
             type_breakdown=report.type_breakdown, overall_confidence=report.overall_confidence,
             warnings=warnings, unsupported=form.unsupported,
             processing_ms=int((time.monotonic() - started) * 1000), finished_at=datetime.now(timezone.utc))
        doc.status = "processed"
        db.commit()
    except _Fail as e:
        _fail(db, conv, doc, e.message, started)
    except AIProviderError as e:
        _fail(db, conv, doc, e.message, started)
    except Exception:  # noqa: BLE001
        log.exception("conversion %s crashed", conversion_id)
        _fail(db, conv, doc, "An unexpected error occurred while processing the document.", started)


def _extract_with_retry(provider, parsed, data, attempts: int = 2):
    last: AIProviderError | None = None
    for i in range(attempts):
        try:
            return provider.extract(parsed, data)
        except AIProviderError as e:
            last = e
            if not e.retryable:
                raise
            time.sleep(2 * (i + 1))
    raise last  # type: ignore[misc]


class _Fail(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def _fail(db: Session, conv: Conversion, doc: Document | None, message: str, started: float) -> None:
    db.rollback()
    conv.status = "failed"
    conv.stage = "failed"
    conv.error_message = message
    conv.processing_ms = int((time.monotonic() - started) * 1000)
    conv.finished_at = datetime.now(timezone.utc)
    if doc is not None:
        doc.status = "failed"
    # Failed conversions do not count towards the monthly allowance.
    from app.models import UsageRecord

    for u in db.scalars(select(UsageRecord).where(UsageRecord.conversion_id == conv.id)):
        db.delete(u)
    db.commit()


def save_form_version(db: Session, conv: Conversion, form: FormSchema) -> Form:
    """Persist a new form version (schema JSON = source of truth) + projection."""
    prev = db.scalars(select(Form).where(Form.conversion_id == conv.id).order_by(Form.version.desc())).first()
    for f in db.scalars(select(Form).where(Form.conversion_id == conv.id, Form.is_current.is_(True))):
        f.is_current = False
    row = Form(user_id=conv.user_id, conversion_id=conv.id, version=(prev.version + 1) if prev else 1,
               schema_version=form.schema_version, title=form.title,
               schema_json=form.model_dump(mode="json"), is_current=True)
    db.add(row)
    db.flush()
    _project(db, row, form.sections, None, [0])
    return row


def _project(db: Session, form_row: Form, sections: list[Section], parent_id, counter: list[int]) -> None:
    for s in sections:
        counter[0] += 1
        srow = FormSection(form_id=form_row.id, parent_id=parent_id, schema_ref=s.id, position=counter[0],
                           title=s.title, description=s.description)
        db.add(srow)
        db.flush()
        for qi, q in enumerate(s.questions):
            qrow = FormQuestion(section_id=srow.id, schema_ref=q.id, position=qi, number=q.number, text=q.text,
                                type=q.type.value, required=q.required, confidence=q.confidence,
                                warning_count=len(q.warnings))
            db.add(qrow)
            db.flush()
            correct = set(q.answer_key.correct_values) if q.answer_key else set()
            for oi, o in enumerate(q.options):
                db.add(QuestionOption(question_id=qrow.id, position=oi, label=o.label, value=o.value,
                                      is_correct=(o.value in correct) if q.answer_key else None))
        _project(db, form_row, s.sections, srow.id, counter)
