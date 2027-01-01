"""The papers you have decided about: read before the reading list, or turned down.

Until 2027-01-01 this was the arxiv reading queue, capped and topped up by a weekly sweep.
What you keep now lives on the one reading list (`books.py`), and nothing waits here. What
remains in `state/papers.json` does two jobs: a paper you **rejected** is never offered
again, and both decisions are evidence when the interest profile is tuned.

`scripts/sweep.sh pass` adds to it. Nothing here writes to indexia or perceptua.
"""
import json
import os
from datetime import datetime, timezone

from . import config

STATUSES = ("unread", "read", "rejected")


def _now():
    return datetime.now(timezone.utc).isoformat()


class Queue:
    """The record, loaded from and saved to `state/papers.json`."""

    def __init__(self, path=None):
        self.path = path or os.path.join(config.out_dir("state"), "papers.json")
        self.papers = {}
        self._load()

    def _load(self):
        if not os.path.isfile(self.path):
            return
        try:
            with open(self.path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as e:
            raise SystemExit(f"{self.path} is unreadable ({e}) — move it aside to start over")
        self.papers = data.get("papers", {})

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"updated_at": _now(), "papers": self.papers}, fh, indent=2)
        os.replace(tmp, self.path)      # atomic: a crash mid-write cannot truncate the queue
        return self.path

    def by_status(self, status):
        return [p for p in self.papers.values() if p.get("status") == status]

    def seen(self, arxiv_id):
        """True if this paper has been decided about.

        Matched on the version-stripped id, so `2608.24545v2` next week is the same paper
        as `2608.24545v1` this week and a rejected paper does not return as a new revision.
        """
        return _base_id(arxiv_id) in {_base_id(k) for k in self.papers}

    def find(self, needle):
        """Resolve a user-typed id to a paper. Accepts the full id, the version-stripped
        id, or a unique prefix — nobody should have to type `2608.24545v1` exactly."""
        needle = needle.strip()
        if needle in self.papers:
            return self.papers[needle]
        base = _base_id(needle)
        hits = [p for k, p in self.papers.items()
                if _base_id(k) == base or k.startswith(needle)]
        if len(hits) == 1:
            return hits[0]
        if not hits:
            return None
        raise SystemExit(f"{needle!r} matches {len(hits)} papers — be more specific")

    # -- changing it ---------------------------------------------------------
    def add(self, paper):
        """Record one paper, to be marked. Returns (entry, was_already_there)."""
        existing = self.find(paper["id"])
        if existing is not None:
            return existing, True
        self.papers[paper["id"]] = {
            "id": paper["id"],
            "title": paper.get("title", ""),
            "abstract": paper.get("abstract", ""),
            "authors": paper.get("authors", []),
            "url": paper.get("url", ""),
            "primary_category": paper.get("primary_category", ""),
            "published": paper.get("published", ""),
            "score": paper.get("score", 0.0),
            "matched": paper.get("matched", []),
            "status": "unread",
            "added_by": "search",
            "first_seen": _now(),
            "changed_at": _now(),
        }
        return self.papers[paper["id"]], False

    def mark(self, needle, status):
        if status not in STATUSES:
            raise SystemExit(f"unknown status {status!r} — one of {', '.join(STATUSES)}")
        p = self.find(needle)
        if p is None:
            raise SystemExit(f"no paper matching {needle!r} on record")
        p["status"] = status
        p["changed_at"] = _now()
        return p


def _base_id(arxiv_id):
    """`2608.24545v2` → `2608.24545`. Version is presentation, not identity."""
    return str(arxiv_id).rsplit("v", 1)[0] if "v" in str(arxiv_id) else str(arxiv_id)
