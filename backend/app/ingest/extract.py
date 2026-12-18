"""Download a source and extract (heading, text) blocks from HTML pages and PDF files."""
import re

import httpx
from bs4 import BeautifulSoup

USER_AGENT = "UniAssist/1.0 (KNUST final year project knowledge-base indexer)"
_BOILERPLATE = ["script", "style", "noscript", "nav", "header", "footer", "aside", "form", "iframe", "svg"]
# Matched against each class name on its own, so wrappers such as "layout-no-sidebars" are kept
_BOILERPLATE_CLASSES = re.compile(
    r"^([\w-]*-)?(menu|navbar|nav|breadcrumbs?|sidebar|footer|header|social|share|cookies?|skip-link)$", re.I)
_WS = re.compile(r"\s+")


class ExtractionError(RuntimeError):
    pass


def download(url: str, timeout: float = 60.0) -> tuple[bytes, str]:
    try:
        r = httpx.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout, follow_redirects=True)
        r.raise_for_status()
    except httpx.HTTPError as e:
        raise ExtractionError(f"Could not download {url}: {e}") from e
    return r.content, r.headers.get("content-type", "")


def clean(text: str) -> str:
    return _WS.sub(" ", text).strip()


def html_blocks(raw: bytes) -> list[tuple[str | None, str]]:
    soup = BeautifulSoup(raw, "html.parser")
    for tag in soup(_BOILERPLATE):
        tag.decompose()
    for tag in soup.find_all(attrs={"class": _BOILERPLATE_CLASSES}):
        if tag.name not in ("body", "html", "main") and tag.attrs is not None:
            tag.decompose()
    root = soup.find("main") or soup.find(attrs={"role": "main"}) or soup.body or soup
    blocks, heading = [], None
    for el in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "td", "th", "dd", "dt", "pre"]):
        if el.find(["p", "li", "table"]):  # container; its children are visited separately
            continue
        text = clean(el.get_text(" "))
        if not text:
            continue
        if el.name in ("h1", "h2", "h3", "h4"):
            heading = text[:255]
        else:
            blocks.append((heading, text))
    if sum(len(t.split()) for _, t in blocks) < 50:
        # Fallback for pages that put text in <div>/<span> elements instead of paragraphs
        lines = [clean(x) for x in root.get_text("\n").split("\n")]
        blocks = [(None, x) for x in lines if len(x.split()) >= 4]
    return blocks


def pdf_blocks(raw: bytes) -> list[tuple[str | None, str]]:
    import pymupdf

    try:
        doc = pymupdf.open(stream=raw, filetype="pdf")
    except Exception as e:
        raise ExtractionError(f"Could not read PDF: {e}") from e
    blocks = []
    for n, page in enumerate(doc, start=1):
        for para in re.split(r"\n\s*\n", page.get_text("text")):
            text = clean(para)
            if len(text) > 2:
                blocks.append((f"Page {n}", text))
    return blocks


def extract(url: str, doc_type: str) -> list[tuple[str | None, str]]:
    raw, ctype = download(url)
    if doc_type == "pdf" or "pdf" in ctype or raw[:5] == b"%PDF-":
        blocks = pdf_blocks(raw)
    else:
        blocks = html_blocks(raw)
    if sum(len(t.split()) for _, t in blocks) < 20:
        raise ExtractionError("The page contains no usable text")
    return blocks
