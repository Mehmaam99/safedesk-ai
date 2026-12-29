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


def search_docs(
    query: str,
    max_results: int = 4,
    docs_dir: str | Path | None = None,
) -> list[dict]:
    """Deterministic section search ranked by matched query terms (no network)."""
    terms = {t for t in re.findall(r"[a-z0-9]+", (query or "").lower())
             if t not in STOPWORDS and len(t) > 1}
    if not terms:
        return []
    scored: list[tuple[int, str, str]] = []
    for meta in list_docs(docs_dir):
        text = read_doc(meta["name"], docs_dir)
        for section in _sections(text):
            words = set(re.findall(r"[a-z0-9]+", section.lower()))
            score = len(terms & words)
            if score:
                scored.append((-score, meta["name"], section))
    scored.sort()
    return [
        {"doc_name": name, "score": -neg_score, "excerpt": section}
        for neg_score, name, section in scored[:max(1, max_results)]
    ]
