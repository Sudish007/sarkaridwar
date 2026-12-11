"""HTML and PDF parsing plus keyword section slicing."""
from __future__ import annotations

import io
import re
from urllib.parse import urljoin

from selectolax.lexbor import LexborHTMLParser as HTMLParser

KEYWORDS = ["last date", "date of", "fee", "age", "vacanc", "eligib", "qualification", "post",
            "apply", "advt", "notice no", "commencement", "selection", "pay level",
            "\u0930\u093f\u0915\u094d\u0924\u093f", "\u0905\u0902\u0924\u093f\u092e \u0924\u093f\u0925\u093f"]


def html_to_text(html: str) -> str:
    tree = HTMLParser(html)
    for n in tree.css("script,style,noscript,nav,header,footer"):
        n.decompose()
    text = tree.text(separator=" ")
    return re.sub(r"\s+", " ", text).strip()


def html_links(html: str, base: str) -> list[tuple[str, str]]:
    out = []
    for a in HTMLParser(html).css("a[href]"):
        href = a.attributes.get("href") or ""
        if href.startswith(("#", "javascript:", "mailto:")):
            continue
        out.append((urljoin(base, href), re.sub(r"\s+", " ", a.text()).strip()))
    return out


def find_pdf_links(html: str, base: str) -> list[str]:
    """PDF URLs from anchors and from inline JSON (some sites render links with JS)."""
    found = [u for u, _ in html_links(html, base) if u.lower().split("?")[0].endswith(".pdf")]
    for m in re.finditer(r'https?://[^"\\\s<>]+\.pdf', html):
        found.append(m.group(0))
    seen, out = set(), []
    for u in found:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def content_pdf_links(html: str, base: str) -> list[str]:
    """PDF links of the notice itself: those in the smallest block around the page's <h1> that holds any PDF link.
    Sidebars ("What's new") link other notices' PDFs; taking those would attach the wrong document.
    Falls back to every PDF on the page when there is no <h1> or no PDF near it."""
    tree = HTMLParser(html)
    h1 = tree.css_first("h1")
    node = h1.parent if h1 is not None else None
    while node is not None and node.tag not in ("body", "html"):
        found = [urljoin(base, a.attributes.get("href") or "") for a in node.css("a[href]")
                 if (a.attributes.get("href") or "").lower().split("?")[0].endswith(".pdf")]
        if found:
            return list(dict.fromkeys(found))
        node = node.parent
    return find_pdf_links(html, base)


class NeedsOCR(Exception):
    """PDF has no text layer. v1 does not OCR (design.md D6)."""


_STOP = re.compile(r"\b(?:the|of|and|to|for|in|is|be|will|are|with|by|on|has|have|that|this|from|as|at)\b", re.I)


def readable(text: str, min_words: int = 15, min_devanagari: int = 100) -> bool:
    """True when extracted PDF text is real English or Unicode Hindi. Legacy-font PDFs (Kruti Dev and the like)
    have a text layer that is ASCII gibberish; it holds no facts a reader or a quote check can use."""
    return (len(_STOP.findall(text)) >= min_words
            or len(re.findall(r"[\u0900-\u097F]", text)) >= min_devanagari)


def pdf_to_pages(data: bytes) -> list[str]:
    import pdfplumber
    pages = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for p in pdf.pages:
            pages.append(p.extract_text() or "")
    if sum(len(p.strip()) for p in pages) < 200:
        raise NeedsOCR("no text layer")
    return pages


def slice_sections(text: str, window: int = 600, max_chars: int = 24000) -> str:
    """Keep chunks around keywords so one notification fits one request."""
    low = text.lower()
    spans: list[tuple[int, int]] = []
    for kw in KEYWORDS:
        for m in re.finditer(re.escape(kw), low):
            spans.append((max(m.start() - window // 3, 0), min(m.end() + window, len(text))))
    if not spans:
        return text[:max_chars]
    spans.sort()
    merged = [list(spans[0])]
    for s, e in spans[1:]:
        if s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    out = " ... ".join(text[s:e] for s, e in merged)
    return out[:max_chars]
