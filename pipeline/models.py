"""Pydantic models for exam records (see docs/design.md section 4)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Org(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    short: str
    official_site: str


class Post(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    vacancies: Optional[int] = None
    eligibility: Optional[str] = None
    pay_level: Optional[str] = None
    age_note: Optional[str] = None


class Dates(BaseModel):
    model_config = ConfigDict(extra="forbid")
    notification: Optional[date] = None
    apply_start: Optional[date] = None
    apply_end: Optional[date] = None
    fee_last: Optional[date] = None
    exam: Optional[date] = None
    admit_card: Optional[date] = None
    result: Optional[date] = None
    receipt_last: Optional[date] = None  # last date for hard-copy receipt, when the notice has one


class Fee(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: str
    amount_inr: int = Field(ge=0)


class Age(BaseModel):
    model_config = ConfigDict(extra="forbid")
    min: Optional[int] = None
    max: Optional[int] = None
    as_on: Optional[date] = None
    dob_from: Optional[date] = None  # born not earlier than
    dob_to: Optional[date] = None  # born not later than
    relaxation_note: Optional[str] = None


class Links(BaseModel):
    model_config = ConfigDict(extra="forbid")
    notification_pdf: Optional[str] = None
    notification_pdf_hi: Optional[str] = None
    apply: Optional[str] = None
    official_page: Optional[str] = None
    official_site: str


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quote: str
    page: Optional[int] = None
    source_url: str


class Correction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    date: date
    note: str


class Update(BaseModel):
    model_config = ConfigDict(extra="forbid")
    at: datetime
    fields: list[str]


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reviewer: str
    status: Literal["pending", "seed-checked-against-source", "approved", "auto-published"]
    reviewed_at: Optional[datetime] = None
    extractor: str
    source_sha256: str


class Exam(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    org: Org
    title_en: str
    title_hi: Optional[str] = None
    notice_no: Optional[str] = None
    kind: Literal["job", "result", "admit-card", "answer-key", "syllabus", "admission", "scholarship", "yojana"] = "job"
    level: Literal["central", "psu", "bank", "defence", "railway", "university", "state", "autonomous"]
    state: Optional[str] = None  # full state or UT name when the notice is state-specific
    dept: Optional[str] = None  # department group, see classify.DEPTS
    summary_en: Optional[str] = None
    qualification_tags: list[str] = []
    total_vacancies: Optional[int] = None
    posts: list[Post] = []
    dates: Dates = Dates()
    fee: list[Fee] = []
    fee_note: Optional[str] = None
    caveats: list[str] = []  # conditions quoted from the notice (dates may change, vacancies tentative, ...)
    age: Age = Age()
    selection_stages: list[str] = []
    links: Links
    evidence: dict[str, Evidence] = {}
    status: Literal["open", "closed", "upcoming"]
    first_published: datetime
    last_verified: datetime
    last_updated: Optional[datetime] = None
    confidence: Optional[float] = Field(default=None, ge=0, le=1)
    updates: list[Update] = []
    corrections: list[Correction] = []
    partial: bool = False
    editorial_notes: list[str] = []
    review: Review

    @model_validator(mode="after")
    def _rules(self) -> "Exam":
        d = self.dates
        if d.apply_start and d.apply_end and d.apply_start > d.apply_end:
            raise ValueError("apply_start is after apply_end")
        if self.total_vacancies is not None and self.posts:
            parts = [p.vacancies for p in self.posts]
            if all(v is not None for v in parts) and sum(parts) != self.total_vacancies:
                raise ValueError("post vacancies do not sum to total_vacancies")
        return self
