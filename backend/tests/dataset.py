"""Synthetic questionnaire test dataset with ground truth.

Each case builds a document (DOCX or PDF) and lists the expected questions as
(number_or_None, type, option_count). Used by regression/accuracy tests so that
changes to parsers, prompts or providers cannot silently degrade quality.

NOTE: this is a synthetic, conventionally formatted set. Accuracy measured on
it is not a claim about arbitrary real-world documents; add anonymised real
documents to tests/fixtures/real/ (with *.expected.json) to extend coverage.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field

import docx


@dataclass
class Case:
    name: str
    file_type: str
    data: bytes
    expected: list[tuple[str | None, str, int]]
    sections: int
    title: str
    answer_keys: dict[str, str] = field(default_factory=dict)  # number -> correct option label
    expect_failure: bool = False


def _docx(build) -> bytes:
    d = docx.Document()
    build(d)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def _pdf(lines: list[tuple[str, int, bool]]) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=A4)
    y = 800
    for text, size, bold in lines:
        if y < 60:
            c.showPage()
            y = 800
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(50, y, text)
        y -= size + 9
    c.save()
    return b.getvalue()


def _scanned_pdf() -> bytes:
    """Image-only PDF (no text layer) simulating a scan."""
    import pymupdf

    src = pymupdf.open(stream=_pdf([("1. What is your name?", 12, False)]), filetype="pdf")
    pix = src[0].get_pixmap(dpi=100)
    out = pymupdf.open()
    page = out.new_page(width=595, height=842)
    page.insert_image(page.rect, pixmap=pix)
    data = out.tobytes()
    src.close()
    out.close()
    return data


def build_cases() -> list[Case]:
    cases: list[Case] = []

    # 1. Simple numbered questionnaire
    def simple(d):
        d.add_heading("Student Feedback Questionnaire", 0)
        d.add_paragraph("Please complete all questions.")
        d.add_paragraph("1. What is your name?")
        d.add_paragraph("2. What is your matriculation number?")
        d.add_paragraph("3. Describe what you enjoyed most about the course.")
        d.add_paragraph("4. How many lectures did you attend?")
        d.add_paragraph("5. Date of completion: ________")
    cases.append(Case("simple_numbered", "docx", _docx(simple),
                      [("1", "short_text", 0), ("2", "short_text", 0), ("3", "long_text", 0), ("4", "number", 0), ("5", "date", 0)],
                      1, "Student Feedback Questionnaire"))

    # 2. Multiple-choice questionnaire
    def mcq(d):
        d.add_heading("Mobile Banking Usage Survey", 0)
        d.add_paragraph("1. Which bank do you use most?")
        for o in ["a) Access Bank", "b) GTBank", "c) Zenith Bank", "d) First Bank"]:
            d.add_paragraph(o)
        d.add_paragraph("2. Which services do you use? (Select all that apply)")
        for o in ["☐ Transfers", "☐ Bill payments", "☐ Airtime", "☐ Loans"]:
            d.add_paragraph(o)
        d.add_paragraph("3. Gender: ☐ Male ☐ Female ☐ Prefer not to say")
        d.add_paragraph("4. Do you use USSD banking? (Yes/No)")
    cases.append(Case("multiple_choice", "docx", _docx(mcq),
                      [("1", "single_choice", 4), ("2", "multiple_choice", 4), ("3", "single_choice", 3), ("4", "single_choice", 2)],
                      1, "Mobile Banking Usage Survey"))

    # 3. Likert-scale survey (table)
    def likert(d):
        d.add_heading("Employee Engagement Survey", 0)
        d.add_heading("Section A: Engagement", 1)
        t = d.add_table(rows=4, cols=6)
        for i, c in enumerate(["Statement", "Strongly Disagree", "Disagree", "Neutral", "Agree", "Strongly Agree"]):
            t.rows[0].cells[i].text = c
        for r, s in enumerate(["I feel valued at work", "I understand my goals", "I would recommend this employer"], start=1):
            t.rows[r].cells[0].text = s
        d.add_paragraph("1. How satisfied are you with your manager?")
        for o in ["Very satisfied", "Satisfied", "Neutral", "Dissatisfied", "Very dissatisfied"]:
            d.add_paragraph(f"☐ {o}")
    cases.append(Case("likert_table", "docx", _docx(likert), [(None, "likert", 0), ("1", "likert", 0)], 1, "Employee Engagement Survey"))

    # 4. Multi-section research questionnaire with mixed types
    def research(d):
        d.add_heading("Research Questionnaire on Remote Work", 0)
        d.add_paragraph("This questionnaire is part of an MSc research project. Kindly answer honestly.")
        d.add_heading("Section A: Demographics", 1)
        d.add_paragraph("1. Age (in years): ______")
        d.add_paragraph("2. Highest level of education")
        for o in ["a) Secondary", "b) Bachelor's degree", "c) Master's degree", "d) Doctorate", "e) Other (please specify)"]:
            d.add_paragraph(o)
        d.add_heading("Section B: Work Patterns", 1)
        d.add_paragraph("3. On a scale of 1 to 10, how productive are you working from home?")
        d.add_paragraph("4. Which tools do you use daily? (Tick all that apply)")
        for o in ["☐ Email", "☐ Slack", "☐ Microsoft Teams", "☐ Zoom"]:
            d.add_paragraph(o)
        d.add_heading("Section C: Opinions", 1)
        d.add_paragraph("5. Explain the main challenges you face when working remotely.")
        d.add_paragraph("6. Rate your work-life balance")
        for o in ["1", "2", "3", "4", "5"]:
            d.add_paragraph(f"☐ {o}")
    cases.append(Case("research_multisection", "docx", _docx(research),
                      [("1", "number", 0), ("2", "single_choice", 4), ("3", "rating", 0), ("4", "multiple_choice", 4),
                       ("5", "long_text", 0), ("6", "rating", 0)], 3, "Research Questionnaire on Remote Work"))

    # 5. Quiz with answer key section
    def quiz(d):
        d.add_heading("Biology Quiz", 0)
        d.add_paragraph("Answer all questions. Each question carries equal marks.")
        d.add_paragraph("1. What is the powerhouse of the cell? (2 marks)")
        for o in ["A. Nucleus", "B. Mitochondria", "C. Ribosome", "D. Golgi body"]:
            d.add_paragraph(o)
        d.add_paragraph("2. Plants make food through")
        for o in ["A. Respiration", "B. Digestion", "C. Photosynthesis", "D. Transpiration"]:
            d.add_paragraph(o)
        d.add_paragraph("3. DNA stands for deoxyribonucleic acid.")
        for o in ["a) True", "b) False"]:
            d.add_paragraph(o)
        d.add_paragraph("Answer Key")
        d.add_paragraph("1. B")
        d.add_paragraph("2. C")
        d.add_paragraph("3. A")
    cases.append(Case("quiz_answer_key", "docx", _docx(quiz),
                      [("1", "single_choice", 4), ("2", "single_choice", 4), ("3", "true_false", 2)], 1, "Biology Quiz",
                      answer_keys={"1": "Mitochondria", "2": "Photosynthesis", "3": "True"}))

    # 6. Poorly formatted (no numbering, inconsistent bullets)
    def poor(d):
        d.add_paragraph("customer feedback form")
        d.add_paragraph("Your email address: ______")
        d.add_paragraph("How did you hear about us?")
        for o in ["- Friend", "- Social media", "- Advert", "- Other"]:
            d.add_paragraph(o)
        d.add_paragraph("Any other comments or suggestions?")
    cases.append(Case("poorly_formatted", "docx", _docx(poor),
                      [(None, "short_text", 0), (None, "single_choice", 3), (None, "long_text", 0)], 1, "customer feedback form"))

    # 7. Form table (label / blank cells)
    def table_form(d):
        d.add_heading("Training Registration Form", 0)
        t = d.add_table(rows=3, cols=2)
        t.rows[0].cells[0].text = "Full name"
        t.rows[1].cells[0].text = "Department"
        t.rows[2].cells[0].text = "Phone number"
        d.add_paragraph("1. Which session will you attend?")
        for o in ["a) Morning", "b) Afternoon"]:
            d.add_paragraph(o)
    cases.append(Case("table_form", "docx", _docx(table_form),
                      [(None, "short_text", 0), (None, "short_text", 0), (None, "short_text", 0), ("1", "single_choice", 2)],
                      1, "Training Registration Form"))

    # 8. Long dropdown list
    def dropdown(d):
        d.add_heading("Delegate Registration", 0)
        d.add_paragraph("1. State of residence")
        for i, s in enumerate(["Abia", "Adamawa", "Akwa Ibom", "Anambra", "Bauchi", "Bayelsa", "Benue", "Borno",
                               "Cross River", "Delta", "Ebonyi", "Edo", "Ekiti", "Enugu", "Lagos"]):
            d.add_paragraph(f"☐ {s}")
        d.add_paragraph("2. When did you register?")
    cases.append(Case("dropdown_long", "docx", _docx(dropdown), [("1", "dropdown", 15), ("2", "date", 0)], 1, "Delegate Registration"))

    # 9. Text PDF, multi-section survey
    pdf_lines = [
        ("Customer Experience Survey", 20, True),
        ("Please answer the following questions.", 11, False),
        ("Section 1: About You", 15, True),
        ("1. What is your occupation?", 11, False),
        ("2. Which age group do you belong to?", 11, False),
        ("a) 18-24", 11, False), ("b) 25-34", 11, False), ("c) 35-44", 11, False), ("d) 45 and above", 11, False),
        ("Section 2: Your Experience", 15, True),
        ("3. How likely are you to recommend us? (0-10)", 11, False),
        ("4. Our staff were helpful.", 11, False),
        ("a) Strongly agree", 11, False), ("b) Agree", 11, False), ("c) Neutral", 11, False),
        ("d) Disagree", 11, False), ("e) Strongly disagree", 11, False),
        ("5. Please describe any problems you experienced.", 11, False),
    ]
    cases.append(Case("pdf_survey", "pdf", _pdf(pdf_lines),
                      [("1", "short_text", 0), ("2", "single_choice", 4), ("3", "rating", 0), ("4", "likert", 0), ("5", "long_text", 0)],
                      2, "Customer Experience Survey"))

    # 10. Mixed types exam PDF with inline answers
    exam = [
        ("End of Term Examination - Mathematics", 18, True),
        ("Instructions: answer all questions.", 11, False),
        ("1. What is 7 x 8?", 11, False),
        ("a) 54", 11, False), ("b) 56", 11, False), ("c) 64", 11, False),
        ("Answer: b", 11, False),
        ("2. A triangle has four sides.", 11, False),
        ("a) True", 11, False), ("b) False", 11, False),
        ("Answer: False", 11, False),
        ("3. Explain how you would find the area of a circle.", 11, False),
    ]
    cases.append(Case("pdf_exam", "pdf", _pdf(exam),
                      [("1", "single_choice", 3), ("2", "true_false", 2), ("3", "long_text", 0)], 1,
                      "End of Term Examination - Mathematics", answer_keys={"1": "56", "2": "False"}))

    # 11. Scanned PDF (image only, no OCR available) -> must fail clearly, not fabricate
    cases.append(Case("scanned_pdf", "pdf", _scanned_pdf(), [], 0, "", expect_failure=True))
    return cases
