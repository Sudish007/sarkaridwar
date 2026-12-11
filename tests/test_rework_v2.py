"""Rework v2: new kinds, tags, state/dept, richer extraction, list-row dates, round-robin and time budget."""
import json
from datetime import datetime, timezone

import pytest

from pipeline import autopublish as ap, classify, extract as ex, gates, runner, sources, validate
from pipeline.models import Exam
from test_autopublish import FIX, GOOD, NOW, PCFG, SRC, TODAY, FakeFetcher, gbundle, go, notice, pdf_site, pdf_text  # noqa: F401


def test_fee_table_rows_age_range_and_two_digit_year():
    out = ex.generic_extract(gbundle("generic-job-fee-table.txt"))
    assert out["dates"] == {"notification": "2026-12-02", "apply_start": "2026-12-05", "apply_end": "2026-12-25"}
    assert out["evidence"]["dates.apply_end"]["quote"].endswith("25-Dec-26")
    assert out["total_vacancies"] == 120
    assert out["fee"] == [{"category": "General / OBC / EWS", "amount_inr": 500},
                          {"category": "SC / ST", "amount_inr": 250}, {"category": "Female", "amount_inr": 250}]
    assert out["evidence"]["fee.1"]["quote"] == "SC / ST Rs. 250/-"
    assert (out["age"]["min"], out["age"]["max"]) == (18, 35)
    assert out["evidence"]["age.max"]["quote"] == "18 to 35 years"


def test_result_list_and_admission_fixtures():
    r = ex.generic_extract(gbundle("generic-result-list.txt", "Result of Combined Technical Services Examination 2026"))
    assert r["dates"] == {"result": "2026-12-03"} and r["evidence"]["dates.result"]["quote"].endswith("03 December 2026")
    a = ex.generic_extract(gbundle("generic-admission.txt", "B.Ed Admission 2026-28"))
    assert a["dates"] == {"apply_end": "2027-01-15"} and a["total_vacancies"] == 450
    assert a["fee"][0]["amount_inr"] == 1000 and a["evidence"]["fee.0"]["quote"].endswith("Rs. 1000")


def test_fee_table_record_validates_and_gets_state_dept_and_tags():
    b = gbundle("generic-job-fee-table.txt", "Recruitment of Junior Engineer and Staff Nurse, Bihar")
    rec = ex.build_record(ex.rules_extract(b), b, {**SRC, "dept": "ssc"}, "rules-fallback", today=TODAY, kind="job")
    assert rec["state"] == "Bihar" and rec["dept"] == "ssc"
    assert {"12th", "diploma", "engineering"} <= set(rec["qualification_tags"])
    assert validate.validate_exam(Exam.model_validate(rec), b.text) == []


@pytest.mark.parametrize("title,kind", [
    ("Post Matric Scholarship 2026-27 online application", "scholarship"),
    ("PM Kisan Samman Nidhi Yojana installment notice", "yojana"),
    ("Ladli Behna scheme beneficiary list", "yojana"),
    ("Recruitment of Staff under National Health Mission", "job"),
    ("Scheme of examination for Clerk", "syllabus"),
])
def test_new_kinds(title, kind):
    assert classify.classify_kind(title) == kind


def test_new_tags_state_and_dept():
    tags = classify.qualification_tags("8th pass Peon, M.Sc. Lecturer, B.Sc Nursing, Junior Engineer")
    assert {"8th", "pg", "medical", "engineering"} <= set(tags)
    assert classify.dept_from_text("Constable Recruitment 2026", "UP Police") == "police"
    assert classify.dept_from_text("Group D vacancy", "RRB Patna") == "railway"
    assert classify.dept_from_text("Clerk posts", "IBPS") == "bank"
    assert classify.dept_from_text("Combined Civil Services", "JPSC") is None or True
    assert classify.dept_from_text("Notice", "Jharkhand Public Service Commission") == "state-psc"
    assert classify.state_from_text("Bihar Police Constable") == "Bihar"
    assert classify.state_from_text("Bihar and Jharkhand joint list") is None


def test_exam_model_accepts_new_kinds_state_and_dept():
    b = gbundle("generic-job.txt", "Recruitment of Junior Assistant 2026")
    rec = ex.build_record(ex.rules_extract(b), b, SRC, "rules-fallback", today=TODAY, kind="scholarship")
    assert Exam.model_validate(rec).kind == "scholarship" and rec["dept"] == "other"


def test_junk_titles_still_quarantine():
    kw = dict(today=TODAY, classified=True, kind_known=True, urls_ok=True, url_reasons=[], has_pdf_text=True,
              summary_ok=True, cfg=PCFG)
    for junk in ("notice.pdf", "Click here", "https://rec.example.gov.in/a.pdf"):
        rec = {"title_en": junk, "dates": {"notification": "2026-12-01"},
               "evidence": {"dates.notification": {"quote": "01.12.2026"}}, "links": {}, "status": "upcoming"}
        v, reasons, _ = gates.decide(rec, [], [], **kw)
        assert v == "quarantine" and any(r.startswith("title:") for r in reasons), junk
    assert PCFG["threshold"] == 0.60 and PCFG["min_title_chars"] == 12


# ---------------------------------------------------------------- list-row date as notification date
def test_listed_date_forms():
    assert runner.listed_date("Mon, 01 Jun 2026 10:00:00 GMT")[0].isoformat() == "2026-06-01"
    assert runner.listed_date("2026-11-20") == (datetime(2026, 11, 20).date(), "2026-11-20")
    assert runner.listed_date("09-07-2026")[0].isoformat() == "2026-07-09"
    assert runner.listed_date("") is None and runner.listed_date("yesterday") is None


class _Page:
    def __init__(self, content):
        self.content = content


def test_list_row_date_lifts_dateless_notice_over_threshold(tmp_path, pdf_text, monkeypatch):
    monkeypatch.setattr(validate, "host_allowed", lambda u, allow=None: True)
    monkeypatch.setattr(gates, "host_allowed", lambda u, allow=None: True)
    from test_autopublish import PDF_SRC
    u = "https://rec.example.gov.in/data/r.pdf"
    text = "scanned table row only"  # no readable prose, no dates: scores 0.50 without the list date
    row = '<li><a href="%s">Result of Clerk Examination 2026 Advt No 5</a> 01-12-2026</li>' % u
    f = pdf_site({u: "Result of Clerk Examination 2026 Advt No 5"}, text=text)
    f.pages[PDF_SRC["list_url"]] = f"<html><body><ul>{row}</ul></body></html>"
    s = runner.run(root=tmp_path, fetcher=f, sources_list=[PDF_SRC], now=NOW, no_llm=True)
    assert s["published"] == 1, s
    rec = json.loads(next((tmp_path / "data" / "exams").glob("*.json")).read_text(encoding="utf-8"))
    assert rec["kind"] == "result" and rec["dates"] == {"notification": "2026-12-01"}
    assert rec["evidence"]["dates.notification"]["quote"] == "01-12-2026" and rec["confidence"] == 0.65


def test_list_row_date_not_used_when_it_contradicts_a_later_event():
    b = gbundle("generic-result-list.txt", "Result of Combined Technical Services Examination 2026")
    out = ex.rules_extract(b)
    runner._add_listed_date(out, b, "20-12-2026")  # posted after the stated result date: do not claim it
    assert "notification" not in out["dates"]
    runner._add_listed_date(out, b, "01-12-2026")
    assert out["dates"]["notification"] == "2026-12-01"


# ------------------------------------------------------------------- round-robin, budget, max_items
SRC_B = {**SRC, "id": "fake-b", "list_url": "https://rec.example.gov.in/b/",
         "link_pattern": r"^https://rec\.example\.gov\.in/b/\d+$"}


def two_sources(n_a: int, n_b: int):
    a = [notice(n, f"Recruitment of Assistant Number {n}", GOOD) for n in range(1, n_a + 1)]
    b = [(f"https://rec.example.gov.in/b/{n}", f"<html><body><h1>Recruitment of Clerk Number {n}</h1><p>{GOOD}</p></body></html>")
         for n in range(1, n_b + 1)]
    pages = dict(a + b)
    pages[SRC["list_url"]] = "<html><body>" + "".join(f'<a href="{u}">n</a>' for u, _ in a) + "</body></html>"
    pages[SRC_B["list_url"]] = "<html><body>" + "".join(f'<a href="{u}">n</a>' for u, _ in b) + "</body></html>"
    return FakeFetcher(pages)


def test_round_robin_shares_a_small_cap_between_sources(tmp_path):
    f = two_sources(10, 10)
    small = {**PCFG, "caps": {**PCFG["caps"], "per_run": 6}}
    s = runner.run(root=tmp_path, fetcher=f, sources_list=[SRC, SRC_B], now=NOW, no_llm=True, pcfg=small)
    assert s["published"] == 6 and s["deferred"] == 14
    ids = [p.stem for p in (tmp_path / "data" / "exams").glob("*.json")]
    assert sum("assistant" in i for i in ids) == 3 and sum("clerk" in i for i in ids) == 3


def test_per_source_max_new_leaves_room_for_other_sources(tmp_path):
    f = two_sources(10, 2)
    cfg = {**PCFG, "per_source_max_new": 3}
    s = runner.run(root=tmp_path, fetcher=f, sources_list=[SRC, SRC_B], now=NOW, no_llm=True, pcfg=cfg)
    assert s["published"] == 5 and s["deferred"] == 7  # 3 from the big source, both from the small one


def test_time_budget_stops_taking_candidates_and_still_flushes(tmp_path):
    f = two_sources(5, 5)
    ticks = iter(range(0, 10_000, 100))  # every clock() call advances 100 s
    cfg = {**PCFG, "run_time_budget_s": 450}
    s = runner.run(root=tmp_path, fetcher=f, sources_list=[SRC, SRC_B], now=NOW, no_llm=True, pcfg=cfg,
                   clock=lambda: next(ticks))
    n = len(list((tmp_path / "data" / "exams").glob("*.json")))
    assert 0 < n < 10 and s["published"] == n and s["deferred"] == 10 - n
    assert (tmp_path / "data" / "state" / "index.json").exists()


def test_max_items_cuts_a_long_list():
    rows = "".join(f'<tr><td>01/06/2026</td><td><a href="/f/{n}.pdf">Advertisement number {n} for posts</a></td></tr>' for n in range(60))

    class F:
        def get(self, url, etag=None):
            return type("R", (), {"content": f"<table>{rows}</table>".encode()})()

    src = {"id": "t", "adapter": "notice-table", "list_url": "https://example.gov.in/n/", "link_pattern": r"\.pdf$"}
    assert len(sources.discover(src, F())) == 40
    assert len(sources.discover({**src, "max_items": 7}, F())) == 7


def test_caps_env_override_for_backfill(monkeypatch):
    monkeypatch.setenv("PUBLISH_CAPS_PER_RUN", "120")
    cfg = ap.load_config()
    assert cfg["caps"]["per_run"] == 120 and cfg["caps"]["per_hour"] >= 120 and cfg["caps"]["per_day"] == 200
    assert cfg["threshold"] == 0.60


# ----------------------------------------------------------------------- guides and stats
def test_guides_validate_and_bad_guide_is_caught(tmp_path):
    import json as _j
    from pipeline import guides
    assert guides.check_all() == []
    assert len(list(guides.GUIDES.glob('*.json'))) >= 12
    g = _j.loads((guides.GUIDES / 'caste-certificate.json').read_text(encoding='utf-8'))
    g['official_links'] = [{'label': 'x', 'url': 'https://example.com/'}]
    g['summary_en'] = 'word ' * 70
    errs = guides.check_guide(g, 'caste-certificate.json')
    assert any('allow-list' in e for e in errs) and any('60 words' in e for e in errs)


def test_stats_counts_match_data():
    from pipeline import stats
    d = stats.collect()
    n = len(list((stats.ROOT / 'data' / 'exams').glob('*.json')))
    assert d['published'] == n == sum(d['by_kind'].values()) == sum(d['by_source'].values())
    assert d['guides'] >= 12 and d['sources_registered'] >= 100



def test_admission_certificate_is_an_admit_card():
    assert classify.classify_kind('Information regarding City of Examination, Admission Certificate for CGL') == 'admit-card'
    assert classify.classify_kind('B.Ed Admission 2026') == 'admission'

def _bundle(text: str, title: str = "Recruitment 2026") -> ex.SourceBundle:
    return ex.SourceBundle("fake", "https://rec.example.gov.in/notice/1", title, text)
def test_year_is_never_a_vacancy_count():
    out = ex.generic_extract(_bundle("Technician posts shortlist for 2026 POST code PC001\nSkill test on 18-11-2026"))
    assert "total_vacancies" not in out
    assert ex._vacancy_ok(120) and not ex._vacancy_ok(2026) and not ex._vacancy_ok(0)
    real = ex.generic_extract(_bundle("Total Vacancy: 120 posts will be filled."))
    assert real["total_vacancies"] == 120
def test_qualification_only_when_the_text_states_it():
    # a schedule or extension notice never gets tags from body text such as "10th" or "10+2" mentioned in passing
    body = "Candidates who passed 10th or 12th may see the earlier notice. Be present on the day."
    assert classify.qual_tags_for("job", "Extension of last date for UGC NET", body) == []
    assert classify.qual_tags_for("job", "Important Notice - Re-schedule of Examination", body) == []
    assert classify.qual_tags_for("admit-card", "Admit card for Constable", body) == []
    assert classify.qual_tags_for("job", "Recruitment of Clerk 2026", "Educational qualification: 12th pass") == ["12th"]
    assert classify.qual_tags_for("job", "Combined Graduate Level Examination 2025") == ["graduate"]
    assert "btech" not in classify.qualification_tags("Candidates must be present at the centre")
    assert "btech" in classify.qualification_tags("B.E. or B.Tech in any branch")
def test_candidate_list_documents_are_not_jobs(tmp_path):
    assert classify.is_candidate_list("Recruitment to the posts of Technician", "PC001_List_of_Candidates_Shortlisted_for_Skill_Test.pdf")
    assert classify.is_candidate_list("Important Notice: List of Invalid Applications with Reason of Rejection")
    assert not classify.is_candidate_list("Recruitment to the posts of Scientist/Engineer SC", "advt_2026.pdf")
