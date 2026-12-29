"""PropDesk policy/SOP document readers and deterministic keyword search.

Path-safe: callers can only read `.md` files directly inside the docs directory
(no `..`, slashes or arbitrary paths allowed).
"""
from __future__ import annotations

import re
from pathlib import Path

from safedesk.config import ROOT, settings

STOPWORDS = {
    "what", "is", "the", "and", "or", "of", "for", "to", "in", "on", "a", "an",
    "me", "my", "i", "can", "do", "does", "with", "about", "please", "tell",
    "how", "much", "kya", "hai", "mein", "ka", "ki", "ke",
}


def docs_root(docs_dir: str | Path | None = None) -> Path:
    raw = Path(docs_dir) if docs_dir is not None else Path(settings.propdesk_docs_dir)
    return raw if raw.is_absolute() else ROOT / raw


def list_docs(docs_dir: str | Path | None = None) -> list[dict]:
    root = docs_root(docs_dir)
    out: list[dict] = []
    for path in sorted(root.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        first = next((ln.lstrip("# ").strip() for ln in text.splitlines() if ln.startswith("#")),
                     path.stem.replace("_", " ").title())
        out.append({"name": path.name, "title": first})
    return out


def safe_doc_path(doc_name: str, docs_dir: str | Path | None = None) -> Path:
    clean = (doc_name or "").strip()
    if not clean or Path(clean).name != clean or not clean.endswith(".md"):
        raise ValueError(f"Invalid policy document name: {doc_name!r}. Use a plain .md filename.")
    root = docs_root(docs_dir).resolve()
    path = (root / clean).resolve()
    if path.parent != root or not path.is_file():
        raise ValueError(f"Policy document not found: {clean}")
    return path


def read_doc(doc_name: str, docs_dir: str | Path | None = None) -> str:
    return safe_doc_path(doc_name, docs_dir).read_text(encoding="utf-8")


def _sections(text: str) -> list[str]:
    parts = re.split(r"\n(?=## )", text)
    return [p.strip() for p in parts if p.strip()]


def _stem(word: str) -> str:
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _tokens(text: str) -> set[str]:
    return {_stem(t) for t in re.findall(r"[a-z0-9]+", (text or "").lower())}


_STOP_STEMS = {_stem(s) for s in STOPWORDS} | {"policy", "policies", "tell", "kya"}


def search_docs(
    query: str,
    max_results: int = 4,
    docs_dir: str | Path | None = None,
) -> list[dict]:
    """Deterministic section search ranked by matched query terms (no network).

    Title/filename matches weigh more than body-only mentions, and weak incidental
    matches are dropped when strong title-matched sections exist.
    """
    qterms = {t for t in _tokens(query) if t not in _STOP_STEMS and len(t) > 1}
    if not qterms:
        return []
    scored: list[tuple[int, str, str]] = []
    for meta in list_docs(docs_dir):
        title_terms = _tokens(f"{meta['name']} {meta['title']}")
        text = read_doc(meta["name"], docs_dir)
        for section in _sections(text):
            words = _tokens(section)
            score = sum(
                (4 if t in title_terms else 1) for t in (qterms & words)
            )
            if score:
                scored.append((score, meta["name"], section))
    if not scored:
        return []
    top = max(s for s, _, _ in scored)
    min_score = max(2, top * 0.5) if top >= 3 else 1
    strong = [row for row in scored if row[0] >= min_score]
    strong.sort(key=lambda r: (-r[0], r[1], r[2]))
    return [
        {"doc_name": name, "score": score, "excerpt": section}
        for score, name, section in strong[:max(1, max_results)]
    ]
