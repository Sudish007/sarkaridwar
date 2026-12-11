"""Enable the candidates that passed the Actions-runner probe (run 48776218046) and whose terms were read (rework v2, A4)."""
import re
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "data" / "sources.yaml"
t = p.read_text(encoding="utf-8")

NEW = {
    "csbc-bihar": dict(
        tos='{verdict: allowed, note: "No terms or disclaimer page is linked from csbc.bihar.gov.in and robots.txt is absent (404). Nothing forbids automated reading. Runner probe 48776218046: 40 notice rows, all on the CSBC host."}',
        link=r"'(?i)/Advt/.*\.pdf(\?|$)'", exclude=r"'(?i)tender|annual|rti|calendar|syllabus|fake'"),
    "nta-ugcnet": dict(
        tos='{verdict: allowed, note: "No terms or disclaimer page is linked from ugcnet.nta.ac.in and robots.txt is absent (404). Nothing forbids automated reading. Runner probe 48776218046: 14 public-notice PDFs on the same host."}',
        link=r"'(?i)/images/.*\.pdf(\?|$)'", exclude=r"'(?i)tender|bulletin|brochure'"),
    "ssc-er": dict(
        tos='{verdict: allowed, note: "No terms page is linked from sscer.org and robots.txt is absent (404). The rows link to the Commission notice board PDFs on ssc.gov.in, whose robots.txt allows the bot. Nothing forbids automated reading. Runner probe 48776218046: 40 notice PDFs."}',
        link=r"'(?i)ssc\.gov\.in/api/attachment/.*NoticeBoards/.*\.pdf(\?|$)'", exclude=r"'(?i)tender|sample|proforma|advisory'"),
}
for sid, v in NEW.items():
    m = re.search(rf"  - id: {sid}\n(?:    .*\n)+", t)
    blk = m.group(0)
    b = re.sub(r"    enabled: false\n    reason: .*\n", "    enabled: true\n", blk)
    b = re.sub(r"    tos: .*\n", f"    tos: {v['tos']}\n", b)
    b = re.sub(r"    link_pattern: .*\n", f"    link_pattern: {v['link']}\n", b)
    b = re.sub(r"    exclude_pattern: .*\n", f"    exclude_pattern: {v['exclude']}\n", b)
    if sid == "ssc-er":
        b = b.replace('org: {name: "Staff Selection Commission Eastern Region", short: "SSC ER", official_site: "https://sscer.org"}',
                      'org: {name: "Staff Selection Commission", short: "SSC", official_site: "https://ssc.gov.in"}')
    t = t.replace(blk, b)
p.write_text(t, encoding="utf-8", newline="\n")
print("enabled", list(NEW))
