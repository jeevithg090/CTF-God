"""Content extraction helpers: HTML -> Markdown, notebooks -> Markdown, hashing."""
from __future__ import annotations

import hashlib
import json
import re

from markdownify import markdownify as _md


def html_fragment_to_md(html: str) -> str:
    """For clean, already-scoped HTML (e.g. CTFtime's rendered writeup body)."""
    md = _md(html or "", heading_style="ATX", code_language_callback=_code_lang, strip=["script", "style"])
    return tidy_md(md)


def _code_lang(el) -> str | None:
    cls = " ".join(el.get("class", []) or [])
    m = re.search(r"(?:language|lang)-([\w+#-]+)", cls)
    return m.group(1) if m else None


def page_to_md(html: str, url: str | None = None) -> tuple[str, dict]:
    """Main-content extraction for arbitrary blog / writeup pages.

    Returns (markdown, metadata). Uses trafilatura (boilerplate removal) and falls back
    to converting <article>/<main>/<body> with markdownify.
    """
    meta: dict = {}
    md = ""
    try:
        import trafilatura
        md = trafilatura.extract(html, url=url, output_format="markdown", include_comments=False,
                                 include_tables=True, include_images=False, include_links=True,
                                 include_formatting=True, favor_recall=True) or ""
        m = trafilatura.extract_metadata(html, default_url=url)
        if m is not None:
            meta = {k: v for k, v in {"title": m.title, "author": m.author, "date": m.date,
                                       "sitename": m.sitename, "lang": getattr(m, "language", None),
                                       "tags": m.tags or None}.items() if v}
    except Exception as e:  # noqa: BLE001 - extraction must never crash a worker
        meta["extract_error"] = repr(e)[:200]
    if len(md) < 400:
        try:
            from lxml import html as lh
            doc = lh.fromstring(html)
            for bad in doc.xpath("//script|//style|//nav|//footer|//header|//aside|//form"):
                bad.drop_tree()
            node = (doc.xpath("//article") or doc.xpath("//main") or doc.xpath("//body") or [doc])[0]
            alt = html_fragment_to_md(lh.tostring(node, encoding="unicode"))
            if len(alt) > len(md):
                md = alt
            if "title" not in meta:
                t = doc.xpath("//title/text()")
                if t:
                    meta["title"] = t[0].strip()
        except Exception:  # noqa: BLE001
            pass
    return tidy_md(md), meta


def ipynb_to_md(raw: str) -> str:
    try:
        nb = json.loads(raw)
    except json.JSONDecodeError:
        return ""
    lang = (nb.get("metadata", {}).get("kernelspec", {}) or {}).get("language", "python")
    out = []
    for cell in nb.get("cells", []):
        src = cell.get("source", "")
        src = "".join(src) if isinstance(src, list) else src
        if cell.get("cell_type") == "markdown":
            out.append(src)
        elif cell.get("cell_type") == "code" and src.strip():
            out.append(f"```{lang}\n{src}\n```")
            for o in cell.get("outputs", [])[:3]:
                txt = o.get("text") or (o.get("data", {}) or {}).get("text/plain")
                if txt:
                    txt = "".join(txt) if isinstance(txt, list) else txt
                    out.append("```\n" + txt[:4000] + "\n```")
    return tidy_md("\n\n".join(out))


def tidy_md(md: str) -> str:
    md = md.replace("\r\n", "\n").replace(" ", " ")
    md = re.sub(r"[ \t]+\n", "\n", md)
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip() + "\n" if md.strip() else ""


def content_hash(text: str) -> str:
    norm = re.sub(r"\s+", " ", (text or "").lower()).strip()
    return hashlib.sha1(norm.encode("utf-8", "ignore")).hexdigest()


def short_id(*parts: str) -> str:
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


_CJK = re.compile(r"[一-鿿]")
_HANGUL = re.compile(r"[가-힯]")
_KANA = re.compile(r"[぀-ヿ]")
_CYR = re.compile(r"[Ѐ-ӿ]")


def guess_lang(text: str) -> str:
    """Very small script-based heuristic (good enough to split en / zh / ja / ko / ru)."""
    sample = (text or "")[:6000]
    n = max(len(sample), 1)
    if len(_KANA.findall(sample)) / n > 0.02:
        return "ja"
    if len(_HANGUL.findall(sample)) / n > 0.02:
        return "ko"
    if len(_CJK.findall(sample)) / n > 0.03:
        return "zh"
    if len(_CYR.findall(sample)) / n > 0.05:
        return "ru"
    return "en"
