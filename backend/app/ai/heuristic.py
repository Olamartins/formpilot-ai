"""Rule-based extraction engine ("heuristic").

Runs fully offline with no third-party data transfer. It is used:
  * when no LLM provider is configured,
  * when the user has not consented to third-party AI processing,
  * as a deterministic baseline for regression tests.

It handles conventionally formatted questionnaires well (numbered questions,
lettered/bulleted/checkbox options, Likert tables, answer keys). Anything it
cannot interpret confidently is flagged rather than guessed.
"""
from __future__ import annotations

import re

from app.ai.base import ExtractionProvider, ExtractionResult, empty_question
from app.document_processing.parser import Block, ParsedDocument

QNUM = re.compile(r"^\s*(?:Q(?:uestion)?\s*)?(\d{1,3})\s*[.):]\s*(.+)$", re.I)
QNUM_DASH = re.compile(r"^\s*(?:Q(?:uestion)?\s*)(\d{1,3})\s*[-–]?\s*(.+)$", re.I)
OPT_LETTER = re.compile(r"^\s*\(?([a-hA-H])[.)]\s+(.+)$")
OPT_ROMAN = re.compile(r"^\s*\(?((?:i{1,3}|iv|v|vi{0,3}|ix|x))[.)]\s+(.+)$")
OPT_BULLET = re.compile(r"^\s*(?:[\-•●▪◦○☐□❏◻■☑☒]|\[\s?\]|\(\s?\))\s*(.+)$")
CHECKBOX_SPLIT = re.compile(r"\s*(?:☐|□|❏|◻|○|\[\s?\]|\(\s?\))\s*")
SECTION_RX = re.compile(r"^\s*(section|part)\s+([A-Z0-9IVX]{1,4})\b\s*[:.\-–]?\s*(.*)$", re.I)
ANSWER_RX = re.compile(r"^\s*(?:correct\s+)?answer\s*[:\-]\s*(.+)$", re.I)
ANSWER_KEY_HEAD = re.compile(r"^\s*(answer\s*key|answers|marking\s*scheme|solutions?)\s*:?\s*$", re.I)
KEY_LINE = re.compile(r"^\s*(\d{1,3})\s*[.):\-]\s*([A-Ha-h]|true|false|.{1,80})\s*$", re.I)
POINTS_RX = re.compile(r"\(\s*(\d+(?:\.\d+)?)\s*(?:marks?|points?|pts?)\s*\)", re.I)
BLANK_RX = re.compile(r"_{3,}|\.{5,}")
CORRECT_MARK = re.compile(r"\s*(\(correct\)|\*|✓|✔)\s*$", re.I)
REQUIRED_MARK = re.compile(r"\s*(\(required\)|\*)\s*$", re.I)
RANGE_RX = re.compile(r"(?:scale\s+(?:of|from)\s+)?\(?\b(0|1)\s*(?:-|–|to)\s*(5|7|10)\b\)?", re.I)

LIKERT_WORDS = (
    "strongly agree", "agree", "neutral", "disagree", "strongly disagree", "neither agree",
    "very satisfied", "satisfied", "dissatisfied", "very dissatisfied", "neither satisfied",
    "always", "often", "sometimes", "rarely", "never", "very likely", "likely", "unlikely",
    "very unlikely", "excellent", "very good", "good", "fair", "poor", "very poor",
    "very important", "important", "not important", "somewhat",
)
MULTI_CUES = ("select all", "tick all", "check all", "all that apply", "choose all", "more than one", "multiple answers")
LONG_CUES = ("explain", "describe", "discuss", "comment", "suggest", "why", "elaborate", "in your own words", "justify", "recommendation")
DATE_CUES = ("date", "dob", "date of birth", "when did", "dd/mm", "mm/dd")
NUMBER_CUES = ("how many", "how much", "number of", "age", "years of experience", "quantity", "how old", "amount")


def _is_likert_label(s: str) -> bool:
    s = s.lower().strip()
    return any(s == w or s.startswith(w) for w in LIKERT_WORDS)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


class HeuristicProvider(ExtractionProvider):
    name = "heuristic"
    sends_data_to_third_party = False

    def extract(self, parsed: ParsedDocument, original: bytes | None = None) -> ExtractionResult:
        return ExtractionResult(raw=_Extractor(parsed).run(), engine=self.name, model="rules-v1")


class _Extractor:
    def __init__(self, parsed: ParsedDocument):
        self.p = parsed
        self.sections: list[dict] = []
        self.cur_section: dict | None = None
        self.q: dict | None = None
        self.last_qnum = 0
        self.preamble: list[str] = []
        self.unsupported: list[str] = []
        self.answer_mode = False
        self.key: dict[str, str] = {}
        self.title = parsed.title or ""
        self.all_q: list[dict] = []

    # ------------------------------------------------------------- helpers
    def _section(self) -> dict:
        if self.cur_section is None:
            self.cur_section = {"title": "", "description": "", "questions": []}
            self.sections.append(self.cur_section)
        return self.cur_section

    def _new_section(self, title: str):
        self._close_q()
        self.cur_section = {"title": title, "description": "", "questions": []}
        self.sections.append(self.cur_section)

    def _close_q(self):
        self.q = None

    def _add_q(self, text: str, number: str = "", page: int | None = None, confidence: float = 0.9, src: str = "") -> dict:
        required = bool(REQUIRED_MARK.search(text))
        if required:
            text = REQUIRED_MARK.sub("", text)
        points = 0.0
        m = POINTS_RX.search(text)
        if m:
            points = float(m.group(1))
            text = POINTS_RX.sub("", text).strip()
        q = empty_question(
            number=number, text=_norm(BLANK_RX.sub("", text)).rstrip(" :") if BLANK_RX.search(text) else _norm(text),
            required=required, points=points, confidence=confidence, page=page or 0,
            source_excerpt=(src or text)[:300],
        )
        q["_has_blank"] = bool(BLANK_RX.search(text))
        self._section()["questions"].append(q)
        self.all_q.append(q)
        self.q = q
        return q

    def _add_option(self, label: str) -> None:
        assert self.q is not None
        label = _norm(label)
        if not label:
            return
        if CORRECT_MARK.search(label) and len(label) > 2:
            label = CORRECT_MARK.sub("", label)
            self.q["correct_answers"].append(label)
        if label.lower() in ("other", "others") or label.lower().startswith(("other (", "other:", "others (", "other, please")):
            self.q["allow_other"] = True
            return
        self.q["options"].append(label)

    # ---------------------------------------------------------------- main
    def run(self) -> dict:
        for b in self.p.blocks:
            if b.kind == "table":
                self._table(b)
                continue
            self._line(b)
        for q in self.all_q:
            self._classify(q)
        self._apply_answer_key()
        sections = [s for s in self.sections if s["questions"] or s["title"]]
        # drop empty untitled sections, keep titled ones only if they hold questions
        sections = [s for s in sections if s["questions"]]
        for s in sections:
            for q in s["questions"]:
                q.pop("_has_blank", None)
                q.pop("_cue", None)
        text_blob = " ".join([self.title] + self.preamble).lower()
        is_quiz = any(q["correct_answers"] for s in sections for q in s["questions"])
        doc_type = "questionnaire"
        for word, dt in (("exam", "exam"), ("quiz", "quiz"), ("test", "quiz"), ("assessment", "assessment"),
                         ("evaluation", "evaluation"), ("feedback", "feedback"), ("survey", "survey"),
                         ("questionnaire", "questionnaire")):
            if re.search(rf"\b{word}", text_blob):
                doc_type = dt
                break
        if is_quiz and doc_type in ("questionnaire", "survey"):
            doc_type = "quiz"
        instructions = [p for p in self.preamble if re.search(r"\b(please|instruction|tick|circle|answer|kindly|complete)\b", p, re.I)]
        description = [p for p in self.preamble if p not in instructions]
        return {
            "title": self.title or "Untitled form",
            "description": " ".join(description)[:2000],
            "document_type": doc_type,
            "instructions": " ".join(instructions)[:2000],
            "is_quiz": is_quiz,
            "sections": sections,
            "unsupported": self.unsupported,
        }

    def _line(self, b: Block):
        text = b.text.strip()
        if not text:
            return
        if self.title and text == self.title and not self.all_q and b.kind in ("title", "heading", "paragraph"):
            return
        if ANSWER_KEY_HEAD.match(text):
            self.answer_mode = True
            self._close_q()
            return
        if self.answer_mode:
            for part in re.split(r"[,;]\s*|\s{2,}", text):
                m = KEY_LINE.match(part)
                if m:
                    self.key[m.group(1)] = m.group(2).strip()
            return

        # --- sections
        m = SECTION_RX.match(text)
        if (b.kind in ("heading",) and not text.endswith("?") and not QNUM.match(text)) or (m and len(text) < 160):
            title = text
            if not self.all_q and not self.title and b.kind in ("heading", "title"):
                self.title = text
                return
            self._new_section(title)
            return
        if b.kind == "title":
            if not self.title:
                self.title = text
            return

        # --- answer for the current question
        m = ANSWER_RX.match(text)
        if m and self.q is not None:
            self.q["correct_answers"].append(m.group(1).strip())
            return

        # --- numbered question?
        mq = QNUM.match(text) or QNUM_DASH.match(text)
        if mq:
            num = int(mq.group(1))
            body = mq.group(2).strip()
            is_question = (
                self.q is None
                or num == self.last_qnum + 1
                or body.endswith(("?", ":"))
                or BLANK_RX.search(body)
                or (len(body) > 60)
            )
            looks_option = (
                self.q is not None
                and not body.endswith("?")
                and len(body) <= 60
                and (num == len(self.q["options"]) + 1)
                and num != self.last_qnum + 1
            )
            if is_question and not looks_option:
                self.last_qnum = num
                self._split_inline(self._add_q(body, number=str(num), page=b.page, confidence=0.92, src=text))
                return
            if self.q is not None:
                self._add_option(body)
                return

        # --- options
        if self.q is not None:
            mo = OPT_LETTER.match(text) or OPT_ROMAN.match(text)
            if mo and not text.endswith("?"):
                self._add_option(mo.group(2))
                return
            mo = OPT_BULLET.match(text)
            if mo:
                if len(CHECKBOX_SPLIT.split(text)) > 2:
                    for part in CHECKBOX_SPLIT.split(text):
                        if part.strip():
                            self._add_option(part)
                else:
                    self._add_option(mo.group(1))
                return
            if b.kind == "list_item" and b.level >= 1 and not text.endswith("?"):
                self._add_option(text)
                return

        # --- docx numbered list item at top level acting as a question
        if b.kind == "list_item" and b.level == 0 and (text.endswith(("?", ":")) or BLANK_RX.search(text) or len(text) > 25):
            self.last_qnum += 1
            self._split_inline(self._add_q(text, number=str(self.last_qnum), page=b.page, confidence=0.85))
            return

        # --- unnumbered question signals
        if text.endswith("?") or (BLANK_RX.search(text) and len(BLANK_RX.sub("", text).strip()) > 1):
            self._split_inline(self._add_q(text, page=b.page, confidence=0.75))
            return

        # --- short hints after a question (e.g. "(Tick one)")
        if self.q is not None and not self.q["options"] and len(text) < 120 and re.match(r"^\(?\s*(please\s+)?(tick|select|choose|circle|check|mark)", text, re.I):
            self.q["description"] = text.strip("() ")
            return

        # --- bold short line → section heading
        if b.bold and len(text) < 90 and not text.endswith((".", "?")):
            if not self.all_q and not self.title:
                self.title = text
                return
            self._new_section(text)
            return

        # --- first short line of an untitled document acts as its title
        if not self.title and not self.all_q and not self.preamble and len(text) < 90 and not text.endswith((".", "?", ":")):
            self.title = text
            return

        # --- descriptive text
        if not self.all_q and (self.cur_section is None or not self.cur_section["title"]):
            self.preamble.append(text)
        elif self.cur_section is not None and not self.cur_section["questions"]:
            self.cur_section["description"] = _norm(f"{self.cur_section['description']} {text}")
        elif self.q is not None and not self.q["options"] and len(text) < 300:
            self.q["description"] = _norm(f"{self.q['description']} {text}")
        else:
            self.unsupported.append(f"Unclassified text: \"{text[:120]}\"")

    def _split_inline(self, q: dict):
        """'Gender: ☐ Male ☐ Female' or 'Do you smoke? (Yes/No)'."""
        text = q["text"]
        parts = CHECKBOX_SPLIT.split(text)
        if len(parts) > 2:
            q["text"] = parts[0].strip(" :")
            for p in parts[1:]:
                if p.strip():
                    self._add_option(p)
            return
        m = re.search(r"\(\s*(yes\s*/\s*no|true\s*/\s*false|y\s*/\s*n)\s*\)\s*$", text, re.I)
        if m:
            q["text"] = text[: m.start()].strip()
            for o in re.split(r"\s*/\s*", m.group(1)):
                self._add_option({"y": "Yes", "n": "No"}.get(o.lower(), o.strip().capitalize()))

    def _table(self, b: Block):
        rows = [[c.strip() for c in r] for r in b.rows]
        if not rows:
            return
        header = rows[0]
        scale_idx = [i for i, c in enumerate(header) if c and (_is_likert_label(c) or re.fullmatch(r"\d{1,2}", c))]
        if len(scale_idx) >= 3 and len(rows) >= 2:
            k = scale_idx[0]
            labels = [header[i] for i in scale_idx]
            statements = []
            for r in rows[1:]:
                cand = [c for c in r[:k] if c and not re.fullmatch(r"\d{1,3}[.)]?", c)]
                if cand:
                    statements.append(re.sub(r"^\d{1,3}[.)]\s*", "", cand[-1]))
            stem = header[k - 1] if k >= 1 and header[k - 1] and not re.fullmatch(r"(s/?n|no\.?|#|item|statements?)", header[k - 1], re.I) else ""
            q = self._add_q(stem or "Please rate the following statements", page=b.page, confidence=0.88 if stem else 0.8)
            q["type"] = "likert"
            q["statements"] = statements
            q["scale_labels"] = labels
            q["options"] = []
            q["_cue"] = "table"
            if not stem:
                q["notes"].append("Likert table had no explicit question stem; a generic stem was used.")
            self._close_q()
            return
        # label/blank form tables: "Name | ______"
        handled = 0
        for r in rows:
            cells = [c for c in r if c]
            if not cells:
                continue
            first = cells[0]
            rest = cells[1:]
            if first.endswith("?") or (len(r) >= 2 and (not r[1] or BLANK_RX.fullmatch(r[1] or "")) and len(first) < 120):
                q = self._add_q(first.rstrip(":"), page=b.page, confidence=0.7)
                q["notes"].append("Extracted from a table row.")
                for o in rest:
                    if not BLANK_RX.fullmatch(o):
                        self._add_option(o)
                handled += 1
        self._close_q()
        if not handled:
            self.unsupported.append(f"Table with {len(rows)} row(s) could not be interpreted as questions (first row: {' | '.join(header)[:120]}).")

    def _classify(self, q: dict):
        if q.get("type") == "likert" and q["statements"]:
            n = len(q["scale_labels"])
            q["scale_min"], q["scale_max"] = 1, max(2, n)
            return
        t = q["text"].lower() + " " + q["description"].lower()
        opts = q["options"]
        lo = [o.lower().strip(" .") for o in opts]
        if opts:
            if set(lo) <= {"true", "false", "t", "f"} and len(lo) == 2:
                q["type"] = "true_false"
                q["options"] = ["True", "False"]
            elif len(opts) >= 3 and sum(_is_likert_label(o) for o in opts) >= len(opts) - 1 and len(opts) <= 7:
                q["type"] = "likert"
                q["scale_labels"] = opts[:]
                q["scale_min"], q["scale_max"] = 1, len(opts)
                q["options"] = []
            elif all(re.fullmatch(r"\d{1,2}", o) for o in lo) and len(lo) >= 3:
                nums = sorted(int(o) for o in lo)
                if nums == list(range(nums[0], nums[-1] + 1)) and nums[-1] - nums[0] <= 10:
                    q["type"] = "rating"
                    q["scale_min"], q["scale_max"] = nums[0], nums[-1]
                    q["options"] = []
                else:
                    q["type"] = "single_choice"
            elif any(c in t for c in MULTI_CUES):
                q["type"] = "multiple_choice"
            elif len(opts) > 12:
                q["type"] = "dropdown"
                q["notes"].append("Long option list converted to a dropdown.")
            else:
                q["type"] = "single_choice"
            return
        m = RANGE_RX.search(t)
        if m and (re.search(r"\b(rate|rating|scale|score|likely|recommend|satisf\w*)\b", t) or m.group(0).startswith("(")):
            q["type"] = "rating"
            q["scale_min"], q["scale_max"] = int(m.group(1)), int(m.group(2))
            q["confidence"] = min(q["confidence"], 0.85)
            return
        if any(re.search(rf"\b{re.escape(c)}\b", t) for c in DATE_CUES):
            q["type"] = "date"
            q["confidence"] = min(q["confidence"], 0.85)
            return
        if any(re.search(rf"\b{re.escape(c)}\b", t) for c in NUMBER_CUES):
            q["type"] = "number"
            q["confidence"] = min(q["confidence"], 0.8)
            return
        if any(re.search(rf"\b{re.escape(c)}", t) for c in LONG_CUES):
            q["type"] = "long_text"
            return
        q["type"] = "short_text"
        if re.match(r"^(which|select|choose|tick|circle)\b", q["text"].lower()):
            q["confidence"] = min(q["confidence"], 0.55)
            q["notes"].append("Question suggests a choice but no response options were found in the document.")

    def _apply_answer_key(self):
        if not self.key:
            return
        by_num = {q["number"]: q for q in self.all_q if q["number"]}
        for num, ans in self.key.items():
            q = by_num.get(num)
            if q is None:
                self.unsupported.append(f"Answer key entry for question {num} has no matching question.")
                continue
            if not q["correct_answers"]:
                q["correct_answers"].append(ans)
