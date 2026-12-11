import json
import re
from datetime import date
from pathlib import Path

import httpx
import pytest
import yaml

from pipeline import budget, extract as ex, publish as pub, runner
from pipeline.models import Exam
from pipeline.validate import date_in_text, host_allowed, number_in_text, validate_exam

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).parent / "fixtures"
SRC = {s["id"]: s for s in yaml.safe_load((ROOT / "data" / "sources.yaml").read_text(encoding="utf-8"))["sources"]}["upsc-active"]


def bundle(cid: str, title: str) -> ex.SourceBundle:
    text = (FIX / f"{cid}.txt").read_text(encoding="utf-8")
    parts = re.split(r"\[\[PDF PAGE \d+\]\]", text)
    return ex.SourceBundle("upsc-active", f"https://upsc.gov.in/active-examinations/{cid}/", title, parts[0],
                           pdf_url=f"https://www.upsc.gov.in/uploads/2026/09/{cid}.pdf", pdf_pages=[p.strip("\n") for p in parts[1:]],
                           pdf_sha256="0" * 64)


CASES = [
    ("upsc-nda-na-exam-i-2027", "National Defence Academy and Naval Academy Examination (I), 2027", 394, 100, "2026-12-22", "2027-04-11"),
    ("upsc-cds-exam-i-2027", "Combined Defence Services Examination (I), 2027", 451, 200, "2026-12-22", "2027-04-11"),
    ("upsc-cisf-ac-exe-ldce-2027", "CISF AC(EXE) LDCE-2027", 7, None, "2026-12-15", "2027-03-14"),
]


@pytest.mark.parametrize("cid,title,total,fee,end,exam", CASES)
def test_fallback_extract_and_validate_on_real_notices(cid, title, total, fee, end, exam):
    b = bundle(cid, title)
    rec = ex.build_record(ex.fallback_extract(b), b, SRC, "rules-fallback", today=date(2026, 12, 10))
    assert rec["id"] == cid
    assert rec["total_vacancies"] == total
    assert rec["dates"]["apply_end"] == end and rec["dates"]["exam"] == exam
    assert (rec["fee"][0]["amount_inr"] if rec["fee"] else None) == fee
    assert rec["status"] == "open"
    assert validate_exam(Exam.model_validate(rec), b.text) == []


def test_bad_quote_is_flagged_and_stripped():
    b = bundle(*CASES[0][:2])
    rec = ex.build_record(ex.fallback_extract(b), b, SRC, "rules-fallback", today=date(2026, 12, 10))
    rec["evidence"]["total_vacancies"]["quote"] = "Total 999 999 999"
    probs = validate_exam(Exam.model_validate(rec), b.text)
    assert any(p.startswith("total_vacancies") for p in probs)
    runner.strip_failed(rec, probs)
    assert rec["total_vacancies"] is None
    assert validate_exam(Exam.model_validate(rec), b.text) == []


def test_value_must_appear_in_its_quote():
    b = bundle(*CASES[0][:2])
    rec = ex.build_record(ex.fallback_extract(b), b, SRC, "rules-fallback", today=date(2026, 12, 10))
    rec["total_vacancies"] = 395
    probs = validate_exam(Exam.model_validate(rec), b.text)
    assert any("not present in its quote" in p for p in probs)


def test_date_and_number_matchers():
    assert date_in_text(date(2026, 12, 22), "of 22nd December, 2026 after")
    assert date_in_text(date(2026, 12, 2), "Notification 02.12.2026")
    assert not date_in_text(date(2026, 12, 2), "dated 22.12.2026")
    assert number_in_text(7, "will be 07 (General-06)")
    assert not number_in_text(7, "Total 370")
    assert number_in_text(394, "Total 370 24 394")


def test_allowlist():
    assert host_allowed("https://www.upsc.gov.in/x.pdf")
    assert host_allowed("https://upsconline.nic.in/")
    assert not host_allowed("https://example.com/notice.pdf")
    assert not host_allowed("https://evilgov.in/x")


def test_vacancy_sum_rule():
    b = bundle(*CASES[0][:2])
    rec = ex.build_record(ex.fallback_extract(b), b, SRC, "rules-fallback", today=date(2026, 12, 10))
    rec["posts"] = [{"name": "a", "vacancies": 1}, {"name": "b", "vacancies": 2}]
    with pytest.raises(ValueError):
        Exam.model_validate(rec)


def test_published_records_pass_offline_check():
    assert pub.check_all() == []


# ------------------------------------------------------------------ budget
@pytest.fixture
def usage(tmp_path, monkeypatch):
    monkeypatch.setattr(budget, "USAGE", tmp_path / "usage.json")
    return tmp_path / "usage.json"


CFG = {"safety_margin": 0.10, "models": {"m": {"requests_per_day": 10}}, "default_model": "m"}


def test_budget_stops_at_margin(usage):
    for _ in range(9):
        budget.reserve("m", CFG)
    with pytest.raises(budget.BudgetExhausted):
        budget.reserve("m", CFG)
    assert budget.used_today("m") == 9


def test_429_blocks_rest_of_day(usage, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    c = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(429)))
    b = bundle(*CASES[0][:2])
    with pytest.raises(budget.BudgetExhausted):
        ex.gemini_extract(b, CFG, client=c)
    assert budget.remaining("m", CFG) == 0


def test_auth_error_is_fatal(usage, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "bad")
    c = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(403)))
    with pytest.raises(ex.FatalAuth):
        ex.gemini_extract(bundle(*CASES[0][:2]), CFG, client=c)


def test_gemini_replay_returns_json(usage, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    payload = {"candidates": [{"content": {"parts": [{"text": json.dumps({"title_en": "T", "dates": {}, "evidence": {}})}]}}]}
    c = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=payload)))
    assert ex.gemini_extract(bundle(*CASES[0][:2]), CFG, client=c)["title_en"] == "T"


def test_bad_json_retries_once_then_errors(usage, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    calls = []

    def h(req):
        calls.append(1)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "not json"}]}}]})

    with pytest.raises(ex.ExtractError):
        ex.gemini_extract(bundle(*CASES[0][:2]), CFG, client=httpx.Client(transport=httpx.MockTransport(h)))
    assert len(calls) == 2


def test_no_key_raises_extract_error(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ex.ExtractError):
        ex.gemini_extract(bundle(*CASES[0][:2]), CFG)


# ------------------------------------------------------------------ manual entry (D11)
def _intake_file(tmp_path, **over):
    from pipeline import intake as _  # noqa: F401
    text = "Notice. Last date for filling up of Application 31.01.2026. More text."
    (tmp_path / "n.txt").write_text(text, encoding="utf-8")
    raw = {"official_url": "https://upsc.gov.in/active-examinations/x/", "last_verified": "2026-01-02", "source_text_file": "n.txt",
           "record": {"id": "upsc-x", "org": {"name": "UPSC", "short": "UPSC", "official_site": "https://upsc.gov.in"},
                      "title_en": "X", "level": "central", "status": "open", "dates": {"apply_end": "2026-01-31"},
                      "links": {"official_page": "https://upsc.gov.in/active-examinations/x/", "official_site": "https://upsc.gov.in"},
                      "evidence": {"dates.apply_end": {"quote": "Last date for filling up of Application 31.01.2026"}}}}
    raw.update(over)
    f = tmp_path / "i.json"
    f.write_text(json.dumps(raw), encoding="utf-8")
    return str(f)


@pytest.fixture
def queue(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "PENDING", tmp_path / "pending")
    monkeypatch.setattr(runner, "CACHE", tmp_path / "cache")
    return tmp_path


def test_manual_intake_queues_validated_record(queue):
    from pipeline.intake import intake
    probs, rid = intake(_intake_file(queue), "t")
    assert probs == [] and rid == "upsc-x"
    rec = json.loads((queue / "pending" / "upsc-x.json").read_text(encoding="utf-8"))["record"]
    assert rec["review"]["status"] == "pending" and rec["review"]["extractor"] == "manual-entry"
    assert rec["last_verified"].startswith("2026-01-02")


def test_manual_intake_rejects_missing_date_and_bad_quote(queue):
    from pipeline.intake import intake
    probs, rid = intake(_intake_file(queue, last_verified=""), "t")
    assert rid is None and "last_verified" in probs[0]
    f = _intake_file(queue)
    raw = json.loads(Path(f).read_text(encoding="utf-8"))
    raw["record"]["evidence"]["dates.apply_end"]["quote"] = "Last date 31.01.2026 invented"
    Path(f).write_text(json.dumps(raw), encoding="utf-8")
    probs, rid = intake(f, "t")
    assert rid is None and any("quote" in p for p in probs)
    assert not (queue / "pending").exists()


def test_manual_intake_requires_official_url(queue):
    from pipeline.intake import intake
    probs, rid = intake(_intake_file(queue, official_url="https://example.com/x"), "t")
    assert rid is None and "allow-list" in probs[0]


def test_manual_host_is_never_fetched():
    from pipeline import fetch as fx
    called = []
    c = httpx.Client(transport=httpx.MockTransport(lambda r: called.append(r) or httpx.Response(200)))
    with pytest.raises(fx.ManualOnly):
        fx.Fetcher(delay=0, client=c).get("https://upsc.gov.in/active-examinations/")
    assert called == []


def test_all_automated_requests_use_honest_ua():
    from pipeline import fetch as fx
    seen = []
    def h(r):
        seen.append(r.headers["user-agent"])
        return httpx.Response(200, text="User-agent: *\nAllow: /", headers={"content-type": "text/plain"}) if r.url.path == "/robots.txt" else httpx.Response(200, text="ok")
    c = httpx.Client(transport=httpx.MockTransport(h), headers={"User-Agent": fx.UA})
    fx.Fetcher(delay=0, client=c).get("https://www.ssc.gov.in/x")
    assert seen and all(u.startswith("SarkariDwarBot/") and "https://sudish007.github.io/sarkaridwar/how-we-verify/" in u for u in seen)
    assert not any(s.get("user_agent") for s in runner.load_sources())