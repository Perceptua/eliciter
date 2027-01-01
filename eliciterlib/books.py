"""Source — your reading list: books, papers and essays in one place, read through the gate.

One `.md` per work in `ELICITER_BOOKS_DIR` (default `books/` at the repo root,
gitignored; the folder kept its name when papers joined the books on 2027-01-01). A work
gets there when you choose it: nothing is queued for you. `bookstore.py` is the one module
allowed to write here. This module only reads.

A file is a short front matter block and then a summary of the work:

    ---
    title: The Tempest
    author: William Shakespeare
    kind: book
    access: owned
    status: finished
    started: 2026-10-02
    finished: 2026-10-09
    added: 2026-11-21T15:04:05Z
    ---
    A short account of what the book is and what it is about.

`started` may be in the future (a planned read); `finished` is optional until you know it.
**The summary is for sessions, not for you** — it is what lets a session writing prompts or
pitching tweets connect a book to the rest of your material without having read it. So the
Reading tab lists every field except it, and `state/material.json` carries it in full.

**Everything on the list can be read.** `access` is `owned`, or the address of a copy open on
the web. A work behind a paywall can be mentioned in a session; it cannot be an entry.

For a paper the text may instead be its abstract, word for word; `holds: abstract` says so.
That matters to `render.verify`: an abstract is the authors' own words and may be quoted,
a summary is a session's and may not.

The front matter is `key: value` lines and nothing more, the same as tweets — no YAML
dependency for six scalars.
"""
import re
from datetime import date

from . import config, readonly

EXTENSION = ".md"

# What can be true of a book on your list. `planned` has a start date (possibly in the
# future) and no finish; `reading` is under way; `finished` and `abandoned` are the two ways
# a read ends, and either may carry an end date.
STATUSES = ("planned", "reading", "finished", "abandoned")
OPEN = ("planned", "reading")

KINDS = ("book", "paper", "essay")
OWNED = "owned"
HOLDS = ("summary", "abstract")

FIELDS = ("title", "author", "kind", "access", "status", "started", "finished", "added",
          "why", "holds")
_ARXIV = re.compile(r"arxiv\.org/(?:abs|pdf|html)/([^\s?#]+?)(?:\.pdf)?/?$", re.I)
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_date(value, field="date"):
    """`YYYY-MM-DD` → the same string, validated; empty → "". Raises ValueError otherwise."""
    v = str(value or "").strip()
    if not v:
        return ""
    if not _DATE.match(v):
        raise ValueError(f"{field} {value!r} is not a date — use YYYY-MM-DD")
    try:
        date.fromisoformat(v)
    except ValueError:
        raise ValueError(f"{field} {value!r} is not a real date")
    return v


def parse(raw):
    """File text → (front matter dict, summary). A file with no block is all summary."""
    meta, body = {}, raw
    if raw.startswith("---\n"):
        end = raw.find("\n---", 4)
        if end != -1:
            for line in raw[4:end].splitlines():
                k, sep, v = line.partition(":")
                if sep and k.strip():
                    meta[k.strip().lower()] = v.strip()
            body = raw[end + 4:].lstrip("\n")
    return meta, body.strip()


def arxiv_id(text):
    """An arxiv address or bare id → the id without its version, which is presentation and
    not identity; "" for anything else."""
    text = str(text or "").strip()
    m = _ARXIV.search(text)
    got = re.sub(r"v\d+$", "", m.group(1) if m else text)
    return got if re.fullmatch(r"\d{4}\.\d{4,5}|[a-z\-]+(\.[A-Z]{2})?/\d{7}", got) else ""


def _row(name, meta, summary):
    kind = meta.get("kind") if meta.get("kind") in KINDS else "book"
    return {
        "ref": name,
        "title": meta.get("title") or name[:-len(EXTENSION)].replace("-", " "),
        "author": meta.get("author", ""),
        "kind": kind,
        # Entries from before this field were all books on your shelf.
        "access": meta.get("access") or (OWNED if kind == "book" else ""),
        "why": meta.get("why", ""),
        "holds": meta.get("holds") if meta.get("holds") in HOLDS else "summary",
        "status": meta.get("status", "") if meta.get("status") in STATUSES else "",
        "started": meta.get("started", ""),
        "finished": meta.get("finished", ""),
        "added": meta.get("added", ""),
        "demo": meta.get("demo", "").lower() == "true",
        "summary": summary,
    }


def sort_key(b):
    """Newest read first, by end date.

    A book with no end date that is still open — being read, or planned — leads the list,
    since it is the most current thing you are reading; `reading` before `planned`, then by
    start date. Everything else orders by its end date, or its start date when the end date
    was never recorded. Used with `reverse=True`.
    """
    if not b["finished"] and b["status"] in OPEN:
        return (2 if b["status"] == "reading" else 1, b["started"])
    return (0, b["finished"] or b["started"])


def load(root=None):
    """Every book, in display order (see `sort_key`), each with its summary."""
    gate = readonly.books_dir(root or config.books_dir())
    out = []
    for name in gate.names():
        if not name.endswith(EXTENSION):
            continue
        meta, summary = parse(gate.read(name))
        out.append(_row(name, meta, summary))
    out.sort(key=sort_key, reverse=True)
    return out


def find(ref, root=None):
    """One entry by its filename, with or without `.md`, or by arxiv id, which is how prompts
    and drafts from before the lists were merged name a paper. KeyError if there is none."""
    ref = (ref or "").strip()
    aid = arxiv_id(ref)
    want = ref if ref.endswith(EXTENSION) else ref + EXTENSION
    for b in load(root):
        if b["ref"] == want or (aid and arxiv_id(b["access"]) == aid):
            return b
    raise KeyError(f"{ref!r} is not on the reading list")
