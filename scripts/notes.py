#!/usr/bin/env python3
"""Search the whole of indexia, for passages older than the snapshot holds.

  scripts/notes.sh                        # every note, one line each, newest first
  scripts/notes.sh --like <id> [<id> …]   # nearest in meaning to these notes (~1s)
  scripts/notes.sh -q "rest and motion"   # nearest in meaning to a phrase (~30s: it embeds)
  scripts/notes.sh --text silence         # containing these words
  scripts/notes.sh --source Timaeus       # by attribution; combines with --text
  scripts/notes.sh --show <id> [<id> …]   # these notes

`state/material.json` carries the 25 most recent notes and the ones an indexia move flagged.
What belongs beside them is often older, and this is how a session reaches it. Results come
whole, with id, date and attribution, ready to quote.

Read-only, through the gate. It changes nothing, `state/material.json` included.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from eliciterlib import config                       # noqa: E402

config.bootstrap()

import notelib                                       # noqa: E402
from eliciterlib import corpus                       # noqa: E402


def head(n):
    score = f" · {n['score']:.2f}" if "score" in n else ""
    return (f"{n['id']} · {str(n.get('created_at') or '')[:10]} · "
            f"{n.get('source_ref') or '(no attribution)'}{score}\n  {n.get('title') or '(untitled)'}")


def main():
    p = argparse.ArgumentParser(prog="notes", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--like", nargs="+", metavar="ID", default=[])
    p.add_argument("-q", "--query", metavar="PHRASE")
    p.add_argument("--text", metavar="WORDS")
    p.add_argument("--source", metavar="WORDS")
    p.add_argument("--show", nargs="+", metavar="ID", default=[])
    p.add_argument("-k", "--limit", type=int, default=8, help="how many to return (default 8)")
    a = p.parse_args()

    meaning, words = bool(a.like or a.query), bool(a.text or a.source)
    if meaning + words + bool(a.show) > 1:
        raise SystemExit("one kind of search at a time: --like/-q, --text/--source, or --show")

    try:
        db = corpus.connect()
        if a.show:
            got = corpus.bodies(db, a.show)
            lost = [i for i in a.show if i not in got]
            if lost:
                raise SystemExit(f"no such note: {', '.join(lost)}")
            hits = [got[i] for i in a.show]
        elif meaning:
            vectors = [notelib.embed_query(a.query)] if a.query else []
            hits = corpus.nearest(db, vectors=vectors, like=a.like, limit=a.limit)
        elif words:
            hits = corpus.containing(db, text=a.text, source=a.source, limit=a.limit)
        else:
            for n in corpus.titles(db):
                print(head(n))
            return 0
    except KeyError as e:
        raise SystemExit(str(e.args[0]))
    except notelib.EmbedderError as e:
        raise SystemExit(f"cannot embed the phrase ({e}) — --like and --text need no embedder")
    except notelib.ArcadeError as e:
        raise SystemExit(f"indexia did not answer: {e}")

    print("\n\n".join(f"{head(n)}\n\n{(n.get('body') or '').strip()}" for n in hits)
          or "nothing found")
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
