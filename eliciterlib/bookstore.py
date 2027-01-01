"""The one module that writes into `books/`.

`books/` is your reading list: books, papers and essays. Like `tweets/`, it lives in this repo but
holds a record of *you* — what you read and when — so it is gitignored and has exactly one
writer, for acts you take in a session:

  * adding a work (`scripts/reading.sh add`, or `sweep.sh save`), and
  * updating one you already added — starting it, finishing it, abandoning it, fixing a date
    (`scripts/reading.sh update`, or the buttons on the Reading tab).

The write path is narrow. A book is one file, `<title>-<author>.md`, slugged; adding a book
that is already there is refused (update it instead); every path is checked to stay inside
the folder. The only thing that ever deletes is `clear_demo`, and it removes only files
whose front matter says `demo: true` — the sample entries `scripts/reading.sh demo` writes
so the Reading tab can be tried before there is a real list.

Every other module reads books through `books.py` and `readonly.books_dir()`.
`tests/test_readonly.py::test_only_bookstore_writes_into_books` fails if anything else
writes here.
"""
import os
import re
from datetime import date, datetime, timezone

from . import books, config

# A DOI resolves to the publisher's page, which is as often a paywall as not.
_NOT_A_COPY = re.compile(r"^https?://(dx\.)?doi\.org/", re.I)

_SAFE = re.compile(r"[^a-z0-9]+")


class BookStoreError(ValueError):
    """A book that cannot be saved as asked — a missing field, a bad date or status, a
    duplicate, or a name escaping the folder."""


def slug(title, author):
    def s(x):
        return _SAFE.sub("-", (x or "").lower()).strip("-")
    base = "-".join(p for p in (s(title)[:60].rstrip("-"), s(author)[:30].rstrip("-")) if p)
    return (base or "book") + books.EXTENSION


def validate(fields):
    """Check a whole book (after any update is applied) and return it normalised."""
    out = {k: (str(fields.get(k) or "")).strip() for k in books.FIELDS}
    out["summary"] = (fields.get("summary") or "").strip()
    out["demo"] = bool(fields.get("demo"))
    out["kind"] = out["kind"] or "book"
    out["holds"] = out["holds"] or "summary"
    for k in ("title", "author"):
        if not out[k]:
            raise BookStoreError(f"an entry needs a {k}")
    for k in books.FIELDS:
        if "\n" in out[k] or "\r" in out[k]:
            raise BookStoreError(f"{k} must be one line")
    if out["kind"] not in books.KINDS:
        raise BookStoreError(f"kind {out['kind']!r} is not one of {', '.join(books.KINDS)}")
    if out["holds"] not in books.HOLDS:
        raise BookStoreError(f"holds {out['holds']!r} is not one of {', '.join(books.HOLDS)}")
    _check_access(out["access"])
    if out["status"] not in books.STATUSES:
        raise BookStoreError(f"status {out['status']!r} is not one of "
                             f"{', '.join(books.STATUSES)}")
    try:
        out["started"] = books.parse_date(out["started"], "start date")
        out["finished"] = books.parse_date(out["finished"], "end date")
    except ValueError as e:
        raise BookStoreError(str(e))
    # Something saved to read later has no dates yet, and nobody logs the day they began a
    # twelve-page paper. A book under way or done does have one worth asking for.
    if not out["started"] and out["kind"] == "book" and out["status"] != "planned":
        raise BookStoreError("a book you have begun needs a start date")
    if out["finished"] and out["started"] and out["finished"] < out["started"]:
        raise BookStoreError(f"end date {out['finished']} is before the start date "
                             f"{out['started']}")
    if out["finished"] and out["status"] in books.OPEN:
        raise BookStoreError(f"a {out['status']} {out['kind']} has no end date yet — mark it "
                             "finished or abandoned, or leave the end date out")
    return out


def _check_access(access):
    """The rule of the list: everything on it can be read. This is its shape; whether an
    address really opens is for whoever adds it to have looked at."""
    if access == books.OWNED:
        return
    if not access:
        raise BookStoreError("an entry needs `access`: `owned`, or the address of a copy open "
                             "on the web. Something behind a paywall does not go on the list")
    if not re.match(r"https?://[^/\s]+\S*$", access):
        raise BookStoreError(f"access {access!r} is neither `owned` nor a web address")
    if _NOT_A_COPY.match(access):
        raise BookStoreError("a DOI leads to the publisher, not to an open copy — give the "
                             "address the text itself opens at")


def render(b):
    lines = ["---", f"title: {b['title']}", f"author: {b['author']}"]
    lines += [f"{k}: {b[k]}" for k in ("kind", "access", "status", "started", "finished",
                                       "added", "why") if b[k]]
    if b["holds"] != "summary":
        lines.append(f"holds: {b['holds']}")
    if b.get("demo"):
        lines.append("demo: true")
    lines += ["---", b["summary"], ""]
    return "\n".join(lines)


def _folder(root=None):
    return os.path.realpath(root or config.books_dir())


def _path(folder, name):
    path = os.path.realpath(os.path.join(folder, name))
    if not path.startswith(folder + os.sep):
        raise BookStoreError(f"refusing to write outside {folder}: {path}")
    return path


def _write(path, body):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(body)
    os.replace(tmp, path)


def add(title, author, status, started="", finished="", summary="", demo=False, root=None,
        kind="book", access="", why="", holds="summary"):
    """Save a new entry. Returns `(filename, entry)`. Refuses one already on the list."""
    aid = books.arxiv_id(access)
    if aid and any(books.arxiv_id(b["access"]) == aid for b in books.load(root)):
        raise BookStoreError(f"{title} is already on the list (arxiv {aid})")
    b = validate({"title": title, "author": author, "status": status, "started": started,
                  "finished": finished, "summary": summary, "demo": demo,
                  "kind": kind, "access": access, "why": why, "holds": holds,
                  "added": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    folder = _folder(root)
    name = slug(b["title"], b["author"])
    path = _path(folder, name)
    body = render(b)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(body)
    # O_EXCL: the same book added twice (or two adds racing) fails rather than clobbering.
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        os.remove(tmp)
        raise BookStoreError(f"{b['title']} by {b['author']} is already on the list "
                             f"({name}) — update it instead")
    os.close(fd)
    os.replace(tmp, path)
    return name, b


CAN_UPDATE = {"status", "started", "finished", "summary", "title", "author", "kind",
              "access", "why", "holds"}


def update(ref, root=None, **changes):
    """Change fields of an entry already on the list (see `CAN_UPDATE`). The file keeps its name, so a ref stays stable even if
    the title is corrected. `finished=""` clears the end date. Returns the book."""
    current = books.find(ref, root)
    unknown = set(changes) - CAN_UPDATE
    if unknown:
        raise BookStoreError(f"cannot update {', '.join(sorted(unknown))}")
    merged = {**current, **{k: v for k, v in changes.items() if v is not None}}
    b = validate(merged)
    folder = _folder(root)
    _write(_path(folder, current["ref"]), render(b))
    return b


def mark(ref, status, started=None, finished=None, today=None, root=None):
    """Move an entry along. What the Reading tab's buttons do. Dates given are used as they
    are, "" meaning none; a date left out (None) is the one that follows from saying so today."""
    b = books.find(ref, root)
    today = today or date.today().isoformat()
    changes = {"status": status}
    if status in books.OPEN:
        changes["finished"] = ""
    else:
        changes["finished"] = b["finished"] or today
    # A planned start that has not come round yet is not when you started.
    if status != "planned" and (b["started"] > today
                                or (not b["started"] and (b["kind"] == "book" or status == "reading"))):
        changes["started"] = today
    changes.update({k: v for k, v in (("started", started), ("finished", finished))
                    if v is not None})
    return update(b["ref"], root=root, **changes)


def clear_demo(root=None):
    """Remove the sample books (`demo: true`), and nothing else. Returns their filenames."""
    folder = _folder(root)
    gone = []
    for b in books.load(root):
        if b["demo"]:
            os.remove(_path(folder, b["ref"]))
            gone.append(b["ref"])
    return gone
