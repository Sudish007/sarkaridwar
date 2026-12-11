"""Title keywords -> post kind and qualification tags. First matching rule wins, so the
more specific kinds (admit card, answer key, result, syllabus, admission) come before job."""
from __future__ import annotations

import re

KINDS = ("job", "result", "admit-card", "answer-key", "syllabus", "admission", "scholarship", "yojana")

_RULES: list[tuple[str, re.Pattern]] = [(k, re.compile(p, re.I)) for k, p in [
    ("admit-card", r"admit\s*card|admission\s*certificate|hall\s*ticket|call\s*letter|e-?admit|city\s*intimation|प्रवेश\s*पत्र"),
    ("answer-key", r"answer\s*key|answer\s*sheet|response\s*sheet|उत्तर\s*कुंजी"),
    ("result", r"\bresults?\b|merit\s*list|cut-?\s*off|score\s*card|scorecard|final\s*selection|selected\s*candidates"
               r"|waiting\s*list|marks\s+of\s+(?:the\s+)?candidates|shortlisted\s+candidates|list\s+of\s+eligible"
               r"|परिणाम|चयन\s*संस्तुति|प्रतीक्षा\s*सूची"),
    ("syllabus", r"syllabus|exam(?:ination)?\s*pattern|scheme\s*of\s*(?:the\s*)?examination|पाठ्यक्रम"),
    ("scholarship", r"scholarships?|fellowships?|stipend|छात्रवृत्ति"),
    ("yojana", r"yojana|\bschemes?\b|\bmission\b|\bpension\b|subsidy|\bpm-[a-z]+|योजना"),
    ("admission", r"\badmissions?\b|counsell?ing|\bentrance\b"),
    ("job", r"recruitment|vacanc|\bposts?\b|advertisement|\badvt\b|apply\s*online|online\s*application|walk-?in"
            r"|engagement|apprentice|\bexamination\b|\bnotification\b|\bjobs?\b|विज्ञापन|विज्ञप्ति|भर्ती|रिक्त"),
]]

_TAGS: list[tuple[str, re.Pattern]] = [(k, re.compile(p, re.I)) for k, p in [
    ("8th", r"\b8th\b|\beighth\b|\bclass\s*(?:viii|8)\b"),
    ("10th", r"\b10th\b|\bmatric(?:ulation)?\b|\bhigh\s*school\b"),
    ("12th", r"\b12th\b|\bintermediate\b|\bhigher\s*secondary\b|\b10\s*\+\s*2\b"),
    ("graduate", r"\bgraduate\b|\bgraduation\b|\bdegree\b"),
    ("iti", r"\biti\b"),
    ("diploma", r"\bdiploma\b"),
    ("pg", r"post\s*-?\s*graduat|\bm\.?\s?(?:sc|a|com|tech)\b|\bpg\b"),
    ("medical", r"\bmbbs\b|\bnurs|pharma|\bgnm\b|\banm\b|paramedic|\bb\.?\s?sc\s*nursing"),
    ("btech", r"\bb\.?\s?tech\b|\bb\.\s?e\b\.?|\bengineering\s+graduate"),
    ("engineering", r"\bengineers?\b|\bengineering\b|\bje\b|\bae\b"),
]]


_RECRUIT = re.compile(r"recruitment|vacanc|\d\s*posts?\b|\bposts? of\b|engagement|apprentice|भर्ती", re.I)


def classify_kind(title: str) -> str | None:
    """Kind for a notice title, or None when no keyword matches. A recruitment title that mentions a
    scheme or mission (National Health Mission staff) stays a job, never a yojana."""
    for kind, pat in _RULES:
        if kind in ("scholarship", "yojana") and _RECRUIT.search(title or ""):
            continue
        if pat.search(title or ""):
            return kind
    return None


_CAND_LIST = re.compile(r"short-?listed|list[\s_-]+of[\s_-]+(?:candidates|successful|invalid|eligible)|candidates[\s_-]+list|invalid\s+applications|recommended\s+candidates|provisional\s+(?:merit|selection)\s+list", re.I)
def is_candidate_list(*texts: str) -> bool:
    """True when a title or file name says the document is a list of candidates, not a recruitment notice."""
    return any(_CAND_LIST.search(t or "") for t in texts)
def qual_tags_for(kind: str, title: str, body: str = "") -> list[str]:
    """Tags are assigned only when the text states the qualification. The notice body is read only for
    recruitment notices; schedules, extensions, admit cards and lists get tags from the title alone."""
    if kind == "job" and _RECRUIT.search(title or "") and body:
        return qualification_tags(f"{title}\n{body[:4000]}")
    return qualification_tags(title)
def qualification_tags(text: str) -> list[str]:
    return [tag for tag, pat in _TAGS if pat.search(text or "")]


DEPTS = ("railway", "bank", "ssc", "upsc", "police", "defence", "teaching", "psu", "state-psc", "health", "postal",
         "university", "board", "other")
_DEPTS: list[tuple[str, re.Pattern]] = [(k, re.compile(p, re.I)) for k, p in [
    ("railway", r"\brr[bc]\b|railway|\brrc\b"),
    ("bank", r"\bibps\b|\bsbi\b|\bbank\b|\bnabard\b|\brbi\b"),
    ("ssc", r"\bssc\b|staff selection commission"),
    ("police", r"police|constable|\bsub[- ]?inspector\b|\bsi\b|home guard|fireman"),
    ("defence", r"\barmy\b|\bnavy\b|air\s*force|\bcrpf\b|\bbsf\b|\bcisf\b|\bitbp\b|\bagniveer\b|\bnda\b|\bcds\b"),
    ("teaching", r"teacher|\btet\b|\bkvs\b|\bnvs\b|\bschool\b|lecturer|professor|\bb\.?ed\b"),
    ("upsc", r"\bupsc\b|union public service commission"),
    ("state-psc", r"\bpsc\b|public service commission|\bpcs\b"),
    ("health", r"\bhealth\b|medical|hospital|\baiims\b|nurs|\bicmr\b"),
    ("postal", r"india post|postal|\bgds\b|post office"),
    ("university", r"universit|college|\biit\b|\bnit\b|\bnta\b|\bugc\b"),
    ("board", r"\bboard\b|\bcbse\b|\bbseb\b"),
]]


def dept_from_text(title: str, org_short: str = "") -> str | None:
    """Department group from the title, then the organisation short name; None when nothing matches."""
    for text in (title or "", org_short or ""):
        for dept, pat in _DEPTS:
            if pat.search(text):
                return dept
    return None


STATES = ("Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
          "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
          "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
          "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Delhi", "Jammu and Kashmir", "Ladakh",
          "Chandigarh", "Puducherry")


def state_from_text(title: str) -> str | None:
    """The one state or UT named in the title, or None when there is none or more than one."""
    hits = {s for s in STATES if re.search(rf"\b{re.escape(s)}\b", title or "", re.I)}
    return next(iter(hits)) if len(hits) == 1 else None
