import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest

from pipeline import __main__ as cli, autopublish as ap, budget, classify, extract as ex, fetch as fx, gates, runner
from pipeline.models import Exam

FIX = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
TODAY = NOW.date()
SRC = {"id": "fake", "enabled": True, "adapter": "listing", "list_url": "https://rec.example.gov.in/notices/",
       "link_pattern": r"^https://rec\.example\.gov\.in/notice/\d+$",
       "org": {"name": "Example Recruitment Board", "short": "ERB", "official_site": "https://rec.example.gov.in"}}
PCFG = ap.load_config()


def gbundle(name: str, title: str = "Some Notice Title") -> ex.SourceBundle:
    return ex.SourceBundle("fake", "https://rec.example.gov.in/notice/1", title, (FIX / name).read_text(encoding="utf-8"))


# ------------------------------------------------------------ classify and model
@pytest.mark.parametrize("title,kind", [
    ("Admit Card for Constable Examination 2026", "admit-card"),
    ("Hall Ticket released for Group D", "admit-card"),
    ("Final Answer Key of Staff Nurse Exam", "answer-key"),
    ("Result of Junior Assistant Recruitment 2026", "result"),
    ("Merit List for Teacher Posts", "result"),
    ("Syllabus and Exam Pattern for Clerk", "syllabus"),
    ("B.Ed Counselling and Admission 2026", "admission"),
    ("Recruitment of Junior Assistant 2026", "job"),
    ("Advertisement No. 4/2026 Assistant Professor", "job"),
    ("Notice regarding office timings", None),
])
def test_classify_kind(title, kind):
    assert classify.classify_kind(title) == kind


def test_qualification_tags():
    assert classify.qualification_tags("Constable (10th pass) and ITI Apprentice") == ["10th", "iti"]
    assert classify.qualification_tags("Graduate Engineer B.Tech posts") == ["graduate", "btech", "engineering"]


def test_model_accepts_new_fields():
    b = gbundle("generic-job.txt", "Recruitment of Junior Assistant 2026")
    rec = ex.build_record(ex.rules_extract(b), b, SRC, "rules-fallback", today=TODAY, kind="job")
    rec["level"] = "state"
    rec["review"].update({"reviewer": "auto", "status": "auto-published"})
    rec["updates"] = [{"at": "2026-12-10T10:00:00Z", "fields": ["status"]}]
    rec["confidence"] = 0.9
    e = Exam.model_validate(rec)
    assert e.kind == "job" and e.summary_en and e.confidence == 0.9


# ------------------------------------------------------------------- extractor
def test_generic_extract_finds_labelled_values_with_quotes():
    out = ex.generic_extract(gbundle("generic-job.txt"))
    assert out["dates"] == {"notification": "2026-12-01", "apply_end": "2026-12-20"}
    assert out["total_vacancies"] == 120
    assert out["fee"][0]["amount_inr"] == 100
    assert out["age"]["max"] == 27
    assert out["evidence"]["dates.apply_end"]["quote"].endswith("20 December 2026")


def test_generic_extract_admit_card_dates():
    out = ex.generic_extract(gbundle("generic-admit.txt"))
    assert out["dates"] == {"admit_card": "2026-12-05", "exam": "2026-12-15"}


def test_unmatched_text_yields_title_only():
    out = ex.generic_extract(gbundle("generic-none.txt", "Notice regarding office timings"))
    assert out["dates"] == {} and out["evidence"] == {} and out["fee"] == [] and "total_vacancies" not in out
    assert out["title_en"] == "Notice regarding office timings"


def test_ids_are_stable_and_kind_prefixed():
    assert ex.make_id("ERB", "Result of Clerk 2026", None, "job") == "erb-result-of-clerk-2026"
    assert ex.make_id("ERB", "Result of Clerk 2026", None, "result") == "erb-result-result-of-clerk-2026"
    long = "x" * 120
    a, b = ex.make_id("ERB", long + "a"), ex.make_id("ERB", long + "b")
    assert len(a) <= 70 and a != b


def test_summary_rejects_copied_prose_and_falls_back_to_template():
    b = gbundle("generic-job.txt", "Recruitment of Junior Assistant 2026")
    rec = ex.build_record(ex.rules_extract(b), b, SRC, "rules-fallback", today=TODAY, kind="job")
    copied = "Application fee Rs. 100/- for General category. Last date to apply online: 20 December 2026."
    assert not gates.originality_ok(copied, b.text)
    assert ex.choose_summary(copied, b.text, rec) == rec["summary_en"]
    assert "20 December 2026" in rec["summary_en"] and len(rec["summary_en"].split()) <= 60


# ------------------------------------------------------------------------ gates
def test_past_dated_open_application_is_a_problem():
    rec = {"status": "open", "dates": {"apply_end": "2026-11-01"}}
    assert any("past" in p for p in gates.check_dates(rec, TODAY))


def test_closing_before_opening_is_a_problem():
    rec = {"status": "open", "dates": {"apply_start": "2026-12-20", "apply_end": "2026-12-15"}}
    assert any("before apply_start" in p for p in gates.check_dates(rec, TODAY))


def test_year_outside_window_and_exam_before_notification():
    assert gates.check_dates({"status": "upcoming", "dates": {"exam": "2031-01-01"}}, TODAY)
    assert gates.check_dates({"status": "upcoming", "dates": {"notification": "2026-12-05", "exam": "2026-12-01"}}, TODAY)
    assert gates.check_dates({"status": "open", "dates": {"apply_end": "2026-12-20", "exam": "2027-02-01"}}, TODAY) == []


def test_unresolved_url_does_not_pass_and_pdf_must_be_pdf():
    def h(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.path == "/ok.pdf":
            return httpx.Response(200, content=b"<html>not a pdf</html>", headers={"content-type": "text/html"})
        if req.url.path == "/good.pdf":
            return httpx.Response(200, content=b"%PDF-1.4 x", headers={"content-type": "application/pdf"})
        return httpx.Response(404 if req.url.path == "/gone" else 200, text="hi")

    f = fx.Fetcher(delay=0, client=httpx.Client(transport=httpx.MockTransport(h), headers={"User-Agent": fx.UA}))
    base = "https://rec.example.gov.in"
    assert gates.check_url_resolves(f"{base}/gone", f)[0] is False
    assert gates.check_url_resolves(f"{base}/ok.pdf", f)[0] is False
    assert gates.check_url_resolves(f"{base}/good.pdf", f)[0] is True
    assert gates.check_url_resolves(f"{base}/page", f)[0] is True


def test_low_score_is_quarantined_and_score_formula():
    rec = {"title_en": "Notice regarding office timings", "dates": {}, "evidence": {}, "links": {}, "status": "upcoming"}
    kw = dict(today=TODAY, classified=True, kind_known=True, urls_ok=True, url_reasons=[], has_pdf_text=False,
              summary_ok=False, cfg=PCFG)
    v, reasons, sc = gates.decide(rec, [], [], **kw)
    assert (v, sc) == ("quarantine", 0.5) and reasons[0].startswith("score:")
    rec = {**rec, "dates": {"apply_end": "2026-12-20"}, "evidence": {"dates.apply_end": {"quote": "x"}}}
    assert gates.decide(rec, [], [], **kw)[0:3:2] == ("publish", 0.65)
    assert gates.decide(rec, [], ["dates.exam removed"], **kw)[2] == 0.55


# ------------------------------------------------------- end to end with a fake site
class FakeFetcher:
    def __init__(self, pages: dict[str, str]):
        self.pages = pages
        self.calls: list[str] = []

    def get(self, url, etag=None):
        self.calls.append(url)
        if url not in self.pages:
            raise RuntimeError(f"404 {url}")
        body = self.pages[url].encode()
        return fx.Fetched(url, 200, body, "text/html", None, hashlib.sha256(body).hexdigest())


def notice(n: int, title: str, body: str) -> tuple[str, str]:
    return f"https://rec.example.gov.in/notice/{n}", f"<html><body><h1>{title}</h1><p>{body}</p></body></html>"


GOOD = "Notification date: 01.12.2026. Last date to apply online: 20 December 2026. Total 120 posts."


def site(*items: tuple[str, str]) -> FakeFetcher:
    pages = dict(items)
    links = "".join(f'<a href="{u}">notice</a>' for u in pages)
    pages[SRC["list_url"]] = f"<html><body>{links}</body></html>"
    return FakeFetcher(pages)


def tree_hash(root: Path) -> str:
    h = hashlib.sha256()
    d = root / "data"
    for p in sorted(d.rglob("*")) if d.exists() else []:
        if p.is_file():
            h.update(p.relative_to(root).as_posix().encode() + p.read_bytes())
    return h.hexdigest()


def go(root, fetcher, **kw):
    return runner.run(root=root, fetcher=fetcher, sources_list=[SRC], now=kw.pop("now", NOW), no_llm=True, **kw)


def test_run_publishes_good_and_quarantines_failing(tmp_path):
    f = site(notice(1, "Recruitment of Junior Assistant 2026", GOOD),
             notice(2, "Recruitment of Staff Nurse 2026", "Last date to apply online: 20 December 2031."),
             notice(3, "Recruitment of Clerk Grade Two", "No dates are written here."))
    s = go(tmp_path, f)
    assert (s["published"], s["quarantined"]) == (1, 2)
    exams = sorted(p.name for p in (tmp_path / "data" / "exams").glob("*.json"))
    assert exams == ["erb-recruitment-of-junior-assistant-2026.json"]
    rec = json.loads((tmp_path / "data" / "exams" / exams[0]).read_text(encoding="utf-8"))
    assert rec["review"]["status"] == "auto-published" and rec["review"]["reviewer"] == "auto"
    assert rec["kind"] == "job" and rec["status"] == "open" and rec["confidence"] >= 0.6
    q = tmp_path / "data" / "quarantine"
    report = json.loads((q / "report.json").read_text(encoding="utf-8"))
    assert report["count"] == 2 and {i["id"] for i in report["items"]}.isdisjoint(e[:-5] for e in exams)
    md = (q / "report.md").read_text(encoding="utf-8")
    assert "erb-recruitment-of-staff-nurse-2026" in md and "erb-recruitment-of-clerk-grade-two" in md
    assert "date:" in md and "score:" in md
    idx = json.loads((tmp_path / "data" / "state" / "index.json").read_text(encoding="utf-8"))["pages"]
    assert idx == {"https://rec.example.gov.in/notice/1": "erb-recruitment-of-junior-assistant-2026"}


def test_second_run_is_identical(tmp_path):
    f = site(notice(1, "Recruitment of Junior Assistant 2026", GOOD),
             notice(3, "Recruitment of Clerk Grade Two", "No dates are written here."))
    go(tmp_path, f)
    h1 = tree_hash(tmp_path)
    s2 = go(tmp_path, f, now=NOW.replace(minute=30))
    assert tree_hash(tmp_path) == h1
    assert s2["published"] == 0 and s2["quarantine_unchanged"] == 1 and s2["skipped_known"] == 1


def test_caps_defer_ninth_new_page_and_next_run_takes_it(tmp_path):
    f = site(*[notice(n, f"Recruitment of Assistant Number {n}", GOOD) for n in range(1, 10)])
    small = {**PCFG, "caps": {**PCFG["caps"], "per_run": 8}}
    s = go(tmp_path, f, pcfg=small)
    assert s["published"] == 8 and s["deferred"] == 1
    idx = json.loads((tmp_path / "data" / "state" / "index.json").read_text(encoding="utf-8"))["pages"]
    assert "https://rec.example.gov.in/notice/9" not in idx
    s2 = go(tmp_path, f, now=NOW.replace(minute=30), pcfg=small)
    assert s2["published"] == 1 and s2["deferred"] == 0
    assert len(list((tmp_path / "data" / "exams").glob("*.json"))) == 9


def test_crash_mid_run_leaves_data_unchanged(tmp_path, monkeypatch):
    f = site(notice(1, "Recruitment of Junior Assistant 2026", GOOD), notice(2, "Recruitment of Senior Assistant 2026", GOOD))
    before = tree_hash(tmp_path)
    real, calls = ap.publish_auto, []

    def boom(*a, **k):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("disk on fire")
        return real(*a, **k)

    monkeypatch.setattr(ap, "publish_auto", boom)
    with pytest.raises(RuntimeError):
        go(tmp_path, f)
    assert tree_hash(tmp_path) == before and not (tmp_path / "data").exists()


def test_unresolved_official_link_quarantines_and_retries_three_times(tmp_path):
    f = site(notice(1, "Recruitment of Junior Assistant 2026", GOOD))
    orig = gates.check_url_resolves
    gates.check_url_resolves = lambda u, fetcher, ok=None: (False, f"url: {u} does not resolve")
    try:
        for i in range(4):
            go(tmp_path, f, now=NOW.replace(minute=i))
    finally:
        gates.check_url_resolves = orig
    q = json.loads((tmp_path / "data" / "quarantine" / "erb-recruitment-of-junior-assistant-2026.json").read_text(encoding="utf-8"))
    assert q["attempts"] == 3 and q["abandoned"] is True and q["transient"] is True
    assert not list((tmp_path / "data").glob("exams/*.json"))


def test_update_in_place_keeps_first_published(tmp_path):
    b = gbundle("generic-job.txt", "Recruitment of Junior Assistant 2026")
    rec = ex.build_record(ex.rules_extract(b), b, SRC, "rules-fallback", today=TODAY, kind="job")
    rec["review"]["source_sha256"] = "a" * 64
    store = ap.Store(tmp_path)
    assert ap.publish_auto(store, rec, 0.9, NOW) == "new"
    store.flush()
    path = tmp_path / "data" / "exams" / f"{rec['id']}.json"
    first = path.read_text(encoding="utf-8")
    later = NOW.replace(day=12)
    assert ap.publish_auto(ap.Store(tmp_path), rec, 0.9, later) == "unchanged"
    changed = json.loads(json.dumps(rec))
    changed["review"]["source_sha256"] = "b" * 64
    changed["total_vacancies"] = 150
    store = ap.Store(tmp_path)
    assert ap.publish_auto(store, changed, 0.9, later) == "updated"
    store.flush()
    new = json.loads(path.read_text(encoding="utf-8"))
    old = json.loads(first)
    assert new["first_published"] == old["first_published"] and new["last_updated"] == "2026-12-12T10:00:00Z"
    assert new["updates"][-1]["fields"] == ["total_vacancies"] and new["total_vacancies"] == 150


def test_human_reviewed_record_is_never_overwritten(tmp_path):
    b = gbundle("generic-job.txt", "Recruitment of Junior Assistant 2026")
    rec = ex.build_record(ex.rules_extract(b), b, SRC, "rules-fallback", today=TODAY, kind="job")
    d = tmp_path / "data" / "exams"
    d.mkdir(parents=True)
    manual = {**rec, "review": {**rec["review"], "reviewer": "me", "status": "approved", "source_sha256": "c" * 64}}
    (d / f"{rec['id']}.json").write_text(json.dumps(manual), encoding="utf-8")
    assert ap.publish_auto(ap.Store(tmp_path), rec, 0.9, NOW) == "skipped-manual"


def test_per_run_llm_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(budget, "USAGE", tmp_path / "usage.json")
    cfg = {"safety_margin": 0.0, "models": {"m": {"requests_per_day": 100}}}
    budget.set_run_limits({"m": 2})
    try:
        budget.reserve("m", cfg)
        budget.reserve("m", cfg)
        with pytest.raises(budget.BudgetExhausted):
            budget.reserve("m", cfg)
    finally:
        budget.set_run_limits({})
    assert budget.used_today("m") == 2


def test_kill_switch_exits_zero_and_runs_nothing(monkeypatch, capsys):
    monkeypatch.setenv("AUTO_PUBLISH", "false")
    monkeypatch.setattr(runner, "run", lambda *a, **k: pytest.fail("run must not be called"))
    assert cli.main(["run"]) == 0
    assert "AUTO_PUBLISH=false" in capsys.readouterr().out


def test_gate_check_passes_on_repo_data(capsys):
    assert cli.gate_check() == 0


# ------------------------------------------------- candidates that are PDFs (live fix)
PDF_SRC = {"id": "pdfsrc", "enabled": True, "adapter": "notice-table", "list_url": "https://rec.example.gov.in/",
           "link_pattern": r"\.pdf$",
           "org": {"name": "Example Recruitment Board", "short": "ERB", "official_site": "https://rec.example.gov.in"}}
PDF_TEXT = ("EXAMPLE RECRUITMENT BOARD\nPUBLIC NOTICE\nThis is for the information of the candidates that the "
            "written examination for the posts of Clerk will be held as per the schedule given below. "
            "All candidates are advised to download the admit card from the website of the Board and to "
            "reach the centre on time. The list of shortlisted candidates is attached with this notice and "
            "it is available on the website.\nDated: 01.12.2026 Place\n")


class PdfFetcher(FakeFetcher):
    def get(self, url, etag=None):
        self.calls.append(url)
        if url.endswith(".pdf"):
            body = self.pages[url].encode()
            return fx.Fetched(url, 200, body, "application/pdf", None, hashlib.sha256(body).hexdigest())
        return super().get(url, etag)


def pdf_site(rows: dict[str, str], text: str = PDF_TEXT) -> PdfFetcher:
    links = "".join(f'<li><a href="{u}">{t}</a></li>' for u, t in rows.items())
    pages = {u: text for u in rows}
    pages[PDF_SRC["list_url"]] = f"<html><body><ul>{links}</ul></body></html>"
    return PdfFetcher(pages)


@pytest.fixture
def pdf_text(monkeypatch):
    from pipeline import parse
    monkeypatch.setattr(parse, "pdf_to_pages", lambda data: [data.decode()])


def test_pdf_candidate_uses_link_text_as_title_and_publishes(tmp_path, pdf_text, monkeypatch):
    from pipeline import validate
    monkeypatch.setattr(validate, "host_allowed", lambda u, allow=None: True)
    monkeypatch.setattr(gates, "host_allowed", lambda u, allow=None: True)
    u = "https://rec.example.gov.in/data/Notice.pdf"
    f = pdf_site({u: "Notice regarding written examination for the posts of Clerk Uploaded date:-01-12-2026 New"})
    s = runner.run(root=tmp_path, fetcher=f, sources_list=[PDF_SRC], now=NOW, no_llm=True)
    assert s["published"] == 1, s
    rec = json.loads(next((tmp_path / "data" / "exams").glob("*.json")).read_text(encoding="utf-8"))
    assert rec["title_en"] == "Notice regarding written examination for the posts of Clerk"
    assert rec["links"]["notification_pdf"] == u and rec["dates"]["notification"] == "2026-12-01"
    assert rec["confidence"] >= 0.6


def test_pdf_without_link_text_or_readable_text_is_quarantined(tmp_path, monkeypatch):
    from pipeline import parse, validate
    monkeypatch.setattr(validate, "host_allowed", lambda u, allow=None: True)
    monkeypatch.setattr(gates, "host_allowed", lambda u, allow=None: True)
    monkeypatch.setattr(parse, "pdf_to_pages", lambda data: [data.decode()])
    kruti = ">kj[k.M yksd lsok vk;ksx ldqZyj jksM] jk¡ph&834001 izsl foKfIr " * 10
    f = pdf_site({"https://rec.example.gov.in/data/a.pdf": "Press Release regarding Forest Range Officer Advt.No.04/2024"},
                 text=kruti)
    s = runner.run(root=tmp_path, fetcher=f, sources_list=[PDF_SRC], now=NOW, no_llm=True)
    assert (s["published"], s["quarantined"]) == (0, 1)
    assert not parse.readable(kruti) and parse.readable(PDF_TEXT)
    rec = {"title_en": "https://rec.example.gov.in/data/Notice.pdf", "dates": {}, "evidence": {}, "links": {}}
    kw = dict(today=TODAY, classified=True, kind_known=True, urls_ok=True, url_reasons=[], has_pdf_text=True,
              summary_ok=True, cfg=PCFG)
    v, reasons, _ = gates.decide(rec, [], [], **kw)
    assert v == "quarantine" and any("URL or file name" in r for r in reasons)
    assert gates.title_is_link("Notice.pdf") and not gates.title_is_link("Notice regarding Clerk exam")


def test_item_quarantined_by_older_extractor_is_retried(tmp_path, pdf_text, monkeypatch):
    from pipeline import validate
    monkeypatch.setattr(validate, "host_allowed", lambda u, allow=None: True)
    monkeypatch.setattr(gates, "host_allowed", lambda u, allow=None: True)
    u = "https://rec.example.gov.in/data/Notice.pdf"
    f = pdf_site({u: "Notice regarding written examination for the posts of Clerk"})
    body = PDF_TEXT.encode()
    q = tmp_path / "data" / "quarantine"
    q.mkdir(parents=True)
    old = {"id": "erb-https-old", "source": "pdfsrc", "url": u, "title": u, "kind": "job", "score": 0.5,
           "reasons": ["score: 0.50 is below the threshold 0.60"], "attempts": 1, "first_seen": "2026-12-09T00:00:00Z",
           "last_attempt": "2026-12-09T00:00:00Z", "page_sha256": hashlib.sha256(body).hexdigest(),
           "transient": False, "abandoned": False}
    (q / "erb-https-old.json").write_text(json.dumps(old), encoding="utf-8")
    s = runner.run(root=tmp_path, fetcher=f, sources_list=[PDF_SRC], now=NOW, no_llm=True)
    assert s["published"] == 1 and s["quarantine_unchanged"] == 0
    assert not (q / "erb-https-old.json").exists()


@pytest.mark.parametrize("raw,clean", [
    ("Press Release regarding X Advt.No.01/2026 Uploaded date:-09-07-2026", "Press Release regarding X Advt.No.01/2026"),
    ("Press releaseregarding Y uploaded date :14-07-2026", "Press release regarding Y"),
    ("Regarding exemption in PST on medical ground | 2026-11-20", "Regarding exemption in PST on medical ground"),
    ("Notice regarding Z Advt.No.-01/2026 (29-07-2026)", "Notice regarding Z Advt.No.-01/2026"),
    ("पदनाम-स्केलर के विज्ञापन हेतु क्लिक करें New", "पदनाम-स्केलर के विज्ञापन"),
])
def test_clean_item_title(raw, clean):
    assert runner.clean_item_title(raw) == clean


@pytest.mark.parametrize("title,kind", [
    ("पदनाम-स्केलर के पदों की सीधी भर्ती के विज्ञापन", "job"),
    ("सहायक कृषि अधिकारी की उत्तरकुंजी(Answer Keys)", "answer-key"),
    ("पदनाम-कंप्यूटर प्रोग्रामर(Advt-74)की चयन संस्तुति", "result"),
    ("Declaration of waiting list for the post of Primary Teacher", "result"),
])
def test_classify_hindi_and_lists(title, kind):
    assert classify.classify_kind(title) == kind


def test_label_does_not_jump_a_table_line_break():
    b = ex.SourceBundle("fake", "https://rec.example.gov.in/notice/1", "T", "Venue As per\nAdmit Card\n30.11.2026 Forest Guard")
    assert "admit_card" not in ex.generic_extract(b)["dates"]


def test_old_list_date_is_quarantined(tmp_path, pdf_text, monkeypatch):
    from pipeline import validate
    monkeypatch.setattr(validate, "host_allowed", lambda u, allow=None: True)
    monkeypatch.setattr(gates, "host_allowed", lambda u, allow=None: True)
    u = "https://rec.example.gov.in/data/old.pdf"
    f = pdf_site({u: "Notification regarding the Cancellation of the Advertisement for Recruitment of Clerk 17.11.2011"})
    s = runner.run(root=tmp_path, fetcher=f, sources_list=[PDF_SRC], now=NOW, no_llm=True)
    assert (s["published"], s["quarantined"]) == (0, 1)
    md = (tmp_path / "data" / "quarantine" / "report.md").read_text(encoding="utf-8")
    assert "list date 2011-11-17" in md


def test_content_pdf_ignores_sidebar_pdfs():
    from pipeline import parse
    html = ("<html><body><aside><a href='/up/WhatsNew/public-notice.pdf'>Public notice</a></aside>"
            "<main><div class='post'><h1>Advertisement No. 02/2026 Scientist-D</h1>"
            "<p><a href='/up/Recruitment/advertisement-sci-d.pdf'>English</a></p></div></main></body></html>")
    assert parse.content_pdf_links(html, "https://rec.example.gov.in/post/x") == [
        "https://rec.example.gov.in/up/Recruitment/advertisement-sci-d.pdf"]
    no_h1 = "<html><body><a href='/a.pdf'>a</a></body></html>"
    assert parse.content_pdf_links(no_h1, "https://rec.example.gov.in/") == ["https://rec.example.gov.in/a.pdf"]


def test_html_title_entities_are_unescaped(tmp_path):
    f = site(notice(1, "Recruitment of Junior &amp; Senior Assistant 2026", GOOD))
    go(tmp_path, f)
    rec = json.loads(next((tmp_path / "data" / "exams").glob("*.json")).read_text(encoding="utf-8"))
    assert rec["title_en"] == "Recruitment of Junior & Senior Assistant 2026"

def test_hindi_only_titles_get_distinct_ids():
    a = ex.make_id("UKSSSC", "संवाद(लिखित परीक्षा)", url="https://x.gov.in/a.pdf")
    b = ex.make_id("UKSSSC", "संवाद(लिखित परीक्षा)", url="https://x.gov.in/b.pdf")
    assert a != b and a.startswith("uksssc-") and a == ex.make_id("UKSSSC", "संवाद(लिखित परीक्षा)", url="https://x.gov.in/a.pdf")


def test_html_nonce_change_is_not_a_content_change():
    def page(nonce):
        body = f'<html><head><script nonce="{nonce}">x</script></head><body><h1>Notice</h1><p>Same text</p></body></html>'.encode()
        return fx.Fetched("u", 200, body, "text/html", None, hashlib.sha256(body).hexdigest())
    p1, p2 = page("aaa"), page("bbb")
    assert p1.sha256 != p2.sha256 and runner.content_sha(p1) == runner.content_sha(p2)


def test_second_run_with_nonce_pages_writes_nothing(tmp_path):
    class NonceFetcher(FakeFetcher):
        n = 0
        def get(self, url, etag=None):
            NonceFetcher.n += 1
            self.calls.append(url)
            body = self.pages[url].replace("</body>", f"<script nonce='{NonceFetcher.n}'></script></body>").encode()
            return fx.Fetched(url, 200, body, "text/html", None, hashlib.sha256(body).hexdigest())
    pages = dict([notice(3, "Recruitment of Clerk Grade Two", "No dates are written here.")])
    pages[SRC["list_url"]] = "<html><body>" + "".join(f'<a href="{u}">n</a>' for u in pages) + "</body></html>"
    f = NonceFetcher(pages)
    go(tmp_path, f)
    h1 = tree_hash(tmp_path)
    s2 = go(tmp_path, f, now=NOW.replace(minute=30))
    assert tree_hash(tmp_path) == h1 and s2["quarantine_unchanged"] == 1

def test_same_title_different_urls_keep_separate_ids_and_rerun_is_identical(tmp_path):
    f = site(notice(1, "Recruitment of Clerk Grade Two", "No dates are written here."),
             notice(2, "Recruitment of Clerk Grade Two", "Other notice, still no dates."))
    go(tmp_path, f)
    q = sorted(p.name for p in (tmp_path / "data" / "quarantine").glob("erb-*.json"))
    assert len(q) == 2
    h1 = tree_hash(tmp_path)
    s2 = go(tmp_path, f, now=NOW.replace(minute=30))
    assert tree_hash(tmp_path) == h1 and s2["quarantine_unchanged"] == 2