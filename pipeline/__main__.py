"""CLI: python -m pipeline <run|gate-check|report|probe|intake|amend|publish|check|status|verify>"""
from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import sys

from . import budget, publish as pub, runner
from .extract import FatalAuth


LAST_RUN = runner.ROOT / ".cache" / "last-run.json"


def gate_check() -> int:
    """Run before committing data. Fails on any invalid record, an empty exams folder, or a record
    that exists on origin/main but is gone now."""
    from . import guides
    errs = pub.check_all() + guides.check_all()
    have = {p.name for p in runner.EXAMS.glob("*.json")}
    if not have:
        errs.append("data/exams has no records")
    r = subprocess.run(["git", "-C", str(runner.ROOT), "ls-tree", "-r", "--name-only", "origin/main", "data/exams"],
                       capture_output=True, text=True)
    if r.returncode == 0:
        errs += [f"{n}: exists on origin/main but was removed" for n in sorted(
            {x.rsplit("/", 1)[-1] for x in r.stdout.split() if x.endswith(".json")} - have)]
    else:
        print("gate-check: origin/main not available, removal check skipped")
    for e in errs:
        print("ERROR", e)
    print(f"gate-check: {len(have)} record(s),", "FAILED" if errs else "ok")
    return 1 if errs else 0


def report_md() -> str:
    L = ["## Auto-publish run", ""]
    if LAST_RUN.exists():
        s = json.loads(LAST_RUN.read_text(encoding="utf-8"))
        L += [f"- {k}: {v}" for k, v in s.items() if k != "failed"]
        L += [f"- failed: {x}" for x in s.get("failed", [])]
    else:
        L.append("No run summary found (the run did not execute in this checkout).")
    q = runner.ROOT / "data" / "quarantine" / "report.md"
    L += ["", q.read_text(encoding="utf-8") if q.exists() else "## Quarantine\n\nEmpty."]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="discover, extract, gate and auto-publish new notices (AUTO_PUBLISH=false skips everything)")
    r.add_argument("--only")
    r.add_argument("--match", help="regex on candidate URL")
    r.add_argument("--max", type=int)
    r.add_argument("--no-llm", action="store_true")
    r.add_argument("--delay", type=float, default=3.0)
    i = sub.add_parser("intake", help="queue a hand-entered exam (e.g. UPSC) from an intake file; validated like any candidate")
    i.add_argument("file")
    i.add_argument("--who", required=True)
    a = sub.add_parser("amend")
    a.add_argument("id")
    a.add_argument("patch")
    a.add_argument("--who", required=True)
    p = sub.add_parser("publish")
    p.add_argument("id")
    p.add_argument("--reviewer", required=True)
    p.add_argument("--status", default="approved", choices=["approved", "seed-checked-against-source"])
    sub.add_parser("check")
    sub.add_parser("gate-check", help="safety check before committing data: schema, non-empty, nothing removed vs origin/main")
    sub.add_parser("report", help="markdown summary of the last run and the quarantine, for $GITHUB_STEP_SUMMARY")
    pr = sub.add_parser("probe", help="try every source in data/sources.yaml, write data/state/probe-report.json and docs/sources.md")
    pr.add_argument("--source")
    pr.add_argument("--delay", type=float, default=3.0)
    sub.add_parser("stats", help="counts of published records by kind, dept, state and source; writes docs/counts.md")
    sub.add_parser("status")
    v = sub.add_parser("verify", help="re-fetch sources of published exams and report changed hashes")
    v.add_argument("--delay", type=float, default=3.0)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    if args.cmd == "run":
        if os.environ.get("AUTO_PUBLISH", "").strip().lower() == "false":
            print("AUTO_PUBLISH=false: kill switch on, nothing fetched and nothing written")
            return 0
        try:
            summary = runner.run(args.only, args.match, args.max, args.no_llm, args.delay)
        except FatalAuth as e:
            logging.error("fatal auth error: %s", e)
            return 2  # job fails so GitHub emails the owner
        print(json.dumps(summary, indent=2))
        LAST_RUN.parent.mkdir(parents=True, exist_ok=True)
        LAST_RUN.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        if summary["budget_exhausted"]:
            logging.warning("budget exhausted; fallback extractor used for the rest of the run")
        return 0  # a transient failure or exhausted budget is never a red build
    if args.cmd == "intake":
        from .intake import intake
        probs, rid = intake(args.file, args.who)
        if probs:
            print("rejected, nothing queued:")
            for x in probs:
                print(" -", x)
            return 1
        print("queued", rid, "in data/pending; review it, then publish")
        return 0
    if args.cmd == "amend":
        probs = pub.amend(args.id, args.patch, args.who)
        print("problems:" if probs else "ok, no problems")
        for x in probs:
            print(" -", x)
        return 1 if probs else 0
    if args.cmd == "publish":
        pub.publish(args.id, args.reviewer, args.status)
        print("published", args.id)
        return 0
    if args.cmd == "check":
        errs = pub.check_all()
        for e in errs:
            print("ERROR", e)
        print("check:", "FAILED" if errs else "ok")
        return 1 if errs else 0
    if args.cmd == "gate-check":
        return gate_check()
    if args.cmd == "report":
        print(report_md())
        return 0
    if args.cmd == "probe":
        from . import probe
        res = probe.run_probe(args.source, args.delay)
        if not args.source:
            probe.write_report(res)
        return 0
    if args.cmd == "stats":
        from . import stats
        data = stats.collect()
        print(json.dumps(data, indent=2, ensure_ascii=False))
        stats.DOC.write_text(stats.markdown(data), encoding="utf-8", newline="\n")
        return 0
    if args.cmd == "status":
        cfg = budget.load_config()
        for m in cfg["models"]:
            print(f"{m}: used {budget.used_today(m)} of {budget.allowed_calls(m, cfg)} allowed today")
        return 0
    if args.cmd == "verify":
        from .verify import verify_all
        return verify_all(args.delay)
    return 0


if __name__ == "__main__":
    sys.exit(main())
