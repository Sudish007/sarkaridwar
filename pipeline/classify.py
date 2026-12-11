"""Title keywords -> post kind and qualification tags. First matching rule wins, so the
more specific kinds (admit card, answer key, result, syllabus, admission) come before job."""
from __future__ import annotations

import re

KINDS = ("job", "result", "admit-card", "answer-key", "syllabus", "admission")

_RULES: list[tuple[str, re.Pattern]] = [(k, re.compile(p, re.I)) for k, p in [
    ("admit-card", r"admit\s*card|hall\s*ticket|call\s*letter|e-?admit|city\s*intimation|प्रवेश\s*पत्र"),
    ("answer-key", r"answer\s*key|answer\s*sheet|response\s*sheet|उत्तर\s*कुंजी"),
    ("result", r"\bresults?\b|merit\s*list|cut-?\s*off|score\s*card|scorecard|final\s*selection|selected\s*candidates"
               r"|waiting\s*list|marks\s+of\s+(?:the\s+)?candidates|shortlisted\s+candidates|list\s+of\s+eligible"
               r"|परिणाम|चयन\s*संस्तुति|प्रतीक्षा\s*सूची"),
    ("syllabus", r"syllabus|exam(?:ination)?\s*pattern|scheme\s*of\s*(?:the\s*)?examination|पाठ्यक्रम"),
    ("admission", r"\badmissions?\b|counsell?ing|\bentrance\b"),
    ("job", r"recruitment|vacanc|\bposts?\b|advertisement|\badvt\b|apply\s*online|online\s*application|walk-?in"
            r"|engagement|apprentice|\bexamination\b|\bnotification\b|\bjobs?\b|विज्ञापन|विज्ञप्ति|भर्ती|रिक्त"),
]]

_TAGS: list[tuple[str, re.Pattern]] = [(k, re.compile(p, re.I)) for k, p in [
    ("10th", r"\b10th\b|\bmatric(?:ulation)?\b|\bhigh\s*school\b"),
    ("12th", r"\b12th\b|\bintermediate\b|\bhigher\s*secondary\b|\b10\s*\+\s*2\b"),
    ("graduate", r"\bgraduate\b|\bgraduation\b|\bdegree\b"),
    ("iti", r"\biti\b"),
    ("diploma", r"\bdiploma\b"),
    ("btech", r"\bb\.?\s?tech\b|\bb\.?\s?e\.?\b(?=\s|/|,|$)|\bengineering\s+graduate"),
]]


def classify_kind(title: str) -> str | None:
    """Kind for a notice title, or None when no keyword matches."""
    for kind, pat in _RULES:
        if pat.search(title or ""):
            return kind
    return None


def qualification_tags(text: str) -> list[str]:
    return [tag for tag, pat in _TAGS if pat.search(text or "")]
