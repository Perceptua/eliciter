#!/usr/bin/env python3
"""Sweep arxiv's recent papers, hold them for a session to read, and save what the user chooses.

  scripts/sweep.sh fetch              # network → state/candidates.json  (~90s)
  scripts/sweep.sh titles             # every candidate, one line each — the cheap pass
  scripts/sweep.sh titles --top 40    # cap each category; small venues stay complete
  scripts/sweep.sh show <id> [<id>…]  # full abstracts for the ones worth opening
  scripts/sweep.sh save <id> --why "…"  # one the user chose → the reading list
  scripts/sweep.sh pass <id> [<id>…]  # not for them — never offered again
  scripts/sweep.sh explain            # what the interest profile actually contains

Two passes, because a title costs fifteen tokens and an abstract costs three hundred.
`titles` covers **everything** the sweep found; `show` covers only what that pass flagged.
Nothing is dropped for scoring badly — the score orders the list, it does not gate it. See
`eliciterlib/candidates.py` for why the old single-pass ranking was replaced.

`fetch`, `titles` and `show` decide nothing. `save` and `pass` record what the user said, and
refuse any id that is not in the candidate set.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from eliciterlib import config                       # noqa: E402

config.bootstrap()

from eliciterlib import arxiv, bookstore, candidates, corpus, status   # noqa: E402


def _db_or_none(log):
    """The gated graph if it is up, None if it is not.

    A sweep must not require the database. The corpus only enriches the interest profile;
    the interest profile alone is enough to order a week of papers, so a stopped container
    should cost some ordering quality, not the whole sweep.
    """
    try:
        return corpus.connect()
    except SystemExit as e:
        log(f"[sweep] indexia unreachable, ordering on stated interests alone — {e}")
        return None


def cmd_fetch(a, log):
    cats = [c.strip() for c in a.categories.split(",")] if a.categories else None
    data = candidates.fetch(db=_db_or_none(log), categories=cats,
                            lookback_days=a.lookback, log=log)
    dest = candidates.write(data, log=log)
    print(f"[sweep] {len(data['candidates'])} candidate(s) from {data['swept']} swept\n"
          f"  {dest}\n"
          f"  now: scripts/sweep.sh titles")
    return 0


def cmd_titles(a, log):
    data = candidates.load()
    lines = candidates.title_lines(data, per_group=a.top)
    print(f"# {len(data['candidates'])} candidate(s) · swept {data['swept']} over "
          f"{data['lookback_days']}d")
    print("# Grouped by primary category, smallest group first — the small ones are the")
    print("# specialised venues and are worth reading in full; cs.AI and cs.LG are the")
    print("# firehose. Score is term overlap: it orders, it does not filter. Nothing here")
    print("# was cut for scoring badly.")
    print()
    print("\n".join(lines))
    return 0


def cmd_show(a, log):
    data = candidates.load()
    index = candidates.by_id(data)
    missing = [i for i in a.ids if i not in index]
    if missing:
        raise SystemExit(f"not in this sweep: {', '.join(missing)}")
    print("\n\n".join(candidates.detail(index[i]) for i in a.ids))
    return 0


def cmd_explain(a, log):
    prof = arxiv.build_profile(_db_or_none(log), log=log)
    print(f"\ninterest profile — {len(prof)} term(s), heaviest first:\n")
    for w, wt in sorted(prof.items(), key=lambda kv: -kv[1])[:60]:
        mark = "*" if w in prof.stated else " "
        print(f" {mark}{wt:5.2f}  {w}")
    if prof.banned:
        print(f"\nexcluded: {', '.join(sorted(prof.banned))}")
    print("\n* = stated in the interest profile (state/interests.json). These weight the ordering of the candidate")
    print("  list; since 2026-08-30 they no longer decide what reaches it.")
    return 0


def _chosen(ids):
    """Candidates by id. Copied from the sweep, never composed: an invented arxiv id would
    sit on the list looking exactly like a real paper."""
    index = candidates.by_id(candidates.load())
    missing = [i for i in ids if i not in index]
    if missing:
        raise SystemExit(f"not in this sweep: {', '.join(missing)}")
    return [index[i] for i in ids]


def cmd_save(a, log):
    [p] = _chosen([a.id])
    try:
        name, _ = bookstore.add(
            p["title"], ", ".join(p.get("authors") or []) or "unknown", "planned",
            kind="paper", access=f"https://arxiv.org/abs/{p['id']}", why=a.why,
            summary=p["abstract"], holds="abstract")
    except bookstore.BookStoreError as e:
        raise SystemExit(f"[sweep] {e}")
    print(f"[sweep] on the reading list: {p['title']} → books/{name}")
    return 0


def cmd_pass(a, log):
    q = status.Queue()
    for p in _chosen(a.ids):
        q.add(p)
        q.mark(p["id"], "rejected")
        print(f"[sweep] passed on, and not offered again: {p['title']}")
    q.save()
    return 0


def main():
    p = argparse.ArgumentParser(prog="sweep", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    # --quiet hangs off every subcommand rather than off the top level. argparse only
    # accepts a top-level optional *before* the subcommand, so a single `p.add_argument`
    # here makes `sweep.sh fetch --quiet` an error — which is the spelling anyone would
    # reach for, and the one an unattended caller would put in a crontab.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--quiet", action="store_true")
    sub = p.add_subparsers(dest="cmd")

    f = sub.add_parser("fetch", parents=[common],
                       help="sweep arxiv into state/candidates.json")
    f.add_argument("--lookback", type=int, help="days back (default from .env)")
    f.add_argument("--categories", help="comma-separated, overriding .env")

    t = sub.add_parser("titles", parents=[common], help="every candidate, one line each")
    t.add_argument("--top", type=int, help="cap each category at N (small venues stay whole)")

    s = sub.add_parser("show", parents=[common], help="full abstracts for these ids")
    s.add_argument("ids", nargs="+")

    sub.add_parser("explain", parents=[common], help="print the interest profile")

    sv = sub.add_parser("save", parents=[common], help="one the user chose → the reading list")
    sv.add_argument("id")
    sv.add_argument("--why", required=True, help="one line: why this one is worth their time")

    ps = sub.add_parser("pass", parents=[common], help="not for them — never offered again")
    ps.add_argument("ids", nargs="+")

    a = p.parse_args()
    log = (lambda *_: None) if getattr(a, "quiet", False) else (
        lambda m: print(m, file=sys.stderr))
    return {
        "fetch": cmd_fetch, "titles": cmd_titles, "show": cmd_show,
        "explain": cmd_explain, "save": cmd_save, "pass": cmd_pass,
    }.get(a.cmd or "titles", cmd_titles)(a, log)


if __name__ == "__main__":
    sys.exit(main() or 0)
