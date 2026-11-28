"""Extraction accuracy regression tests over the synthetic dataset.

Run `python -m tests.accuracy_report` for a printable report."""
from app.ai.heuristic import HeuristicProvider
from app.ai.normalize import normalize
from app.ai.validator import validate_form
from app.document_processing.parser import parse_document
from app.schemas.form_schema import iter_questions
from tests.dataset import build_cases


def evaluate():
    totals = dict(expected=0, extracted=0, matched=0, type_ok=0, opt_ok=0, order_ok=0, sections_ok=0, sec_total=0,
                  keys_total=0, keys_ok=0)
    per_case = {}
    for c in build_cases():
        if c.expect_failure:
            continue
        form = normalize(HeuristicProvider().extract(parse_document(c.data, c.file_type)).raw)
        rep = validate_form(form)
        got = [(q.number, q.type.value, len(q.options), q) for _, q in iter_questions(form)]
        totals["expected"] += len(c.expected)
        totals["extracted"] += len(got)
        n = min(len(got), len(c.expected))
        matched = n if len(got) == len(c.expected) else 0
        totals["matched"] += n
        tok = sum(1 for i in range(n) if got[i][1] == c.expected[i][1])
        ook = sum(1 for i in range(n) if got[i][2] == c.expected[i][2])
        order = sum(1 for i in range(n) if got[i][0] == c.expected[i][0])
        totals["type_ok"] += tok
        totals["opt_ok"] += ook
        totals["order_ok"] += order
        totals["sec_total"] += 1
        totals["sections_ok"] += int(rep.section_count == c.sections)
        by_num = {g[0]: g[3] for g in got}
        for num, label in c.answer_keys.items():
            totals["keys_total"] += 1
            q = by_num.get(num)
            if q and q.answer_key:
                labels = {o.value: o.label for o in q.options}
                if any(labels.get(v, v).lower() == label.lower() for v in q.answer_key.correct_values):
                    totals["keys_ok"] += 1
        per_case[c.name] = dict(expected=len(c.expected), got=len(got), type_ok=tok, matched=matched)
    e = totals["expected"]
    metrics = {
        "question_extraction": totals["matched"] / e,
        "question_recall_vs_extracted": min(totals["extracted"], e) / max(totals["extracted"], e),
        "classification": totals["type_ok"] / e,
        "options": totals["opt_ok"] / e,
        "ordering": totals["order_ok"] / e,
        "sections": totals["sections_ok"] / totals["sec_total"],
        "answer_keys": totals["keys_ok"] / totals["keys_total"] if totals["keys_total"] else 1.0,
    }
    return metrics, per_case


def test_heuristic_accuracy_thresholds():
    metrics, per_case = evaluate()
    # Regression gates on the synthetic dataset (see tests/dataset.py docstring).
    assert metrics["classification"] >= 0.95, (metrics, per_case)
    assert metrics["question_extraction"] >= 0.95, (metrics, per_case)
    assert metrics["options"] >= 0.95, metrics
    assert metrics["ordering"] >= 0.95, metrics
    assert metrics["sections"] >= 0.9, metrics
    assert metrics["answer_keys"] == 1.0, metrics


def test_scanned_pdf_is_detected_not_fabricated():
    case = next(c for c in build_cases() if c.name == "scanned_pdf")
    parsed = parse_document(case.data, "pdf")
    assert parsed.ocr_pages == [1]
    assert not parsed.blocks
