"""Everything the sources have to say, collected in one file for a session to read.

This replaced `prompts.py` on 2026-08-30, and the reason is the whole argument of the
change. That module turned each source's signals into prompts by rule: the source decided
the register, and an ask was assembled from a template. A cross-source pass was tried on top
of it — term overlap to find what recurred across the corpora — and it is what settled the
question. The rules were legible and the prompts were mediocre: bag-of-words cannot tell
your sense of a word from the field's, so the strongest theme it ever proposed was
`mathematics · hills · road` across a pantoum and a run recording, one of which is prosody
and one a hill on a five-mile run. No amount of stopword tuning fixes that. What it needed
was a reader.

So the split moved. **Gathering is a script; judging is a session.** This module does the
half a script is actually good at: reach into six corpora through the read-only gate,
pull out the whole of what is there, and write it down. What any of it *means* — what
recurs, what belongs beside what, which passages to show — is decided by the `elicit-writing` skill
in a Claude session that has read the material. Nothing here scores, ranks by theme, or
proposes an ask.

Term overlap did not disappear from the project; it moved back to the one job it was
always good at. `rank.py` still decides which of ~300 swept abstracts reach the reading
queue and which post is nearest to current reading, because those are shortlists over
material nobody has read yet, and a cheap explicit filter beats no filter. It just no
longer decides what you should write.

**Read-only, like everything else here.** Every read goes through `corpus`, `posts`, `misc`,
`tweets`, `audua` and `status`, which go through `readonly.py`. The only thing this writes is
`state/material.json`, which is eliciter's own scratch.

`state/material.json` is a **snapshot, not a record**: overwritten on every run, with the
run's timestamp inside it. The record of what was asked is `prompts/YYYY-MM-DD.md`, which
is a hundredth the size and the thing you would actually go back and read.

Nothing calls this on a schedule. Gathering and judging are one move, made when the user
asks for prompts — so a run of prompts stays put until it is deliberately replaced, and the
material behind it was read at the moment it was judged rather than at seven that morning.
"""
import json
import os
from datetime import datetime, timezone

from . import arxiv, audua, books, config, corpus, misc, posts, run, status, tweets, voice

NAME = "material.json"

# How many recent notes ride along beyond the ones a move flagged. The moves say what is
# structurally unfinished; these say what you have been thinking about lately, which is a
# different and equally useful question for a reader deciding what is live.
RECENT_NOTES = 25

# Posts are short — the whole of perceptua is around 25KB — so all of them go in, and the
# session sees the actual corpus rather than the two the profile picked. `flagged` marks
# which ones `posts.signals` thought were adjacent to current reading; that is a hint, not
# a shortlist, and the skill is free to ignore it.
#
# audua is the opposite: one session summary is 14KB, so only sessions still within the
# recency window go in full, and the rest appear as a line each.
MAX_SESSIONS_FULL = 4


def path():
    return os.path.join(config.out_dir("state"), NAME)


def _prompt_history(limit=3):
    """What the standing run presented, so a session does not present it again unchanged.

    Read from `state/prompts.json` plus the dated markdown filenames beside it. This is the
    one piece of context the old pipeline had no way to use: it built each run from the
    sources alone, so a note that stayed orphaned got the same prompt every week until you
    wrote something. A reader can simply not do that.

    Each one carries its `status`, which is the difference between the three things an
    unwritten prompt can mean. **open** is a standing offer nobody has decided about, and
    reissuing it when new material bears on it is exactly right. **written** is done — the
    response exists, and presenting the same passages again would be asking twice. **rejected** is a
    judgement you already made: not this, not from this material. Without the status all
    three look identical from here, which is how the same unwanted ask comes back run after
    run.
    """
    out = []
    state = os.path.join(config.out_dir("state"), "prompts.json")
    if os.path.isfile(state):
        try:
            with open(state, encoding="utf-8") as fh:
                data = json.load(fh)
            for p in data.get("prompts", []):
                row = {"generated_at": data.get("generated_at", ""),
                       "title": p.get("title", ""), "because": p.get("because", ""),
                       "status": run.status_of(p), "decided_at": p.get("decided_at", ""),
                       # The opening of each passage is enough to recognise it by; the
                       # whole of it is in the source, which is also in this snapshot.
                       "passages": [{"source": x.get("source"), "ref": x.get("ref"),
                                     "opening": (x.get("text") or "")[:160]}
                                    for x in p.get("passages") or p.get("sources") or []]}
                if p.get("ask"):          # a run from before prompts were presentations
                    row["ask"] = p["ask"]
                out.append(row)
        except (OSError, ValueError):
            pass
    return out[:limit * 8]


# Tweets are tiny, so every one goes in — until there are a lot of them. Past this many,
# the snapshot keeps the newest and the best-liked (what you sound like now, and what
# landed), and says it was capped. A rebuild of the voice profile wants range more than
# completeness; ten years of tweets in full would be most of the snapshot.
MAX_TWEETS_RECENT = 400
MAX_TWEETS_TOP = 100


def _tweet_history():
    """What earlier tweet sessions did — the `elicit-tweets` skill's memory of itself.

    `drafts` are tweets you finalized, with what became of them: `posted` (and the text
    that actually went out — the best voice evidence there is), `rejected`, or still
    `open`. `topics` is every topic a session pitched and its outcome; a `passed` topic is
    an answer, and is not pitched again unless something new has landed on it.
    """
    r = run.tweet_run()
    return {
        "drafts": [{"n": d.get("n"), "title": d.get("title", ""),
                    "text": d.get("text", ""),
                    "status": run.status_of(d, r.statuses),
                    "posted_text": d.get("posted_text", ""),
                    "created_at": d.get("created_at", ""),
                    "revisions": [v.get("text", "") for v in d.get("revisions") or []],
                    "sources": [{"source": s.get("source"), "ref": s.get("ref")}
                                for s in d.get("sources") or []]}
                   for d in r.prompts],
        "topics": r.meta.get("topics") or [],
    }


def _dormant_topics(data):
    """Topics you passed on, each with everything you have read or written since.

    A passed topic stays dormant until new material lands on it. *Whether* a newer note
    or paper bears on a topic is a judgement, so it is the session's to make; what a
    script can do is the date arithmetic, so the session never has to work out which of
    five corpora moved after the pass. `newer` is that list: candidates, not verdicts. An
    empty `newer` means nothing at all has happened since, and the topic stays down.

    Only the latest outcome per topic counts. A topic re-pitched and passed again is
    dormant from the later date; one that was drafted since is not dormant at all.
    `skipped` is not here: a topic the session ran out of time for was never turned down.
    """
    latest = {}
    for t in (data.get("previous_tweets") or {}).get("topics") or []:
        latest[t.get("title", "").strip().lower()] = t
    passed = [t for t in latest.values() if t.get("outcome") == "passed"]
    if not passed:
        return []

    notes = data.get("notes") or {}
    papers = data.get("papers") or {}
    since = []                                  # (date, entry) for everything dated
    for n in notes.get("recent") or []:
        since.append((n.get("created_at") or "",
                      {"source": "indexia", "ref": n.get("id"), "title": n.get("title"),
                       "kind": "note"}))
    for key, src in (("posts", "perceptua"), ("misc", "misc")):
        for m in data.get(key) or []:
            since.append((m.get("date") or "", {"source": src, "ref": m.get("ref"),
                                                "title": m.get("title"), "kind": "writing"}))
    for t in data.get("tweets") or []:
        since.append((t.get("date") or "", {"source": "tweets", "ref": t.get("ref"),
                                            "title": (t.get("text") or "")[:80],
                                            "kind": "tweet"}))
    for b in data.get("books") or []:
        if b.get("finished") or b.get("status") == "reading":
            since.append((b.get("finished") or b.get("started") or "",
                          {"source": "books", "ref": b.get("ref"), "title": b.get("title"),
                           "kind": "reading"}))
    for p in papers.get("read") or []:
        since.append((p.get("read_on") or "", {"source": "arxiv", "ref": p.get("ref"),
                                               "title": p.get("title"), "kind": "reading"}))

    def norm(d):          # "2026-10-22 21:32:21.188", "2026-10-22T…", "2026-10-22" → sortable
        return str(d).replace(" ", "T")[:19]

    out = []
    for t in passed:
        at = norm(t.get("at") or "")
        newer = [dict(e, date=norm(d)[:10]) for d, e in since if d and norm(d) > at]
        out.append({"title": t.get("title"), "passed_at": (t.get("at") or "")[:10],
                    "note": t.get("note", ""), "sources": t.get("sources") or [],
                    "newer": sorted(newer, key=lambda e: e["date"], reverse=True)})
    return out


LESSONS = "tweet-lessons.md"


def _tweet_lessons():
    """`state/tweet-lessons.md` — what earlier tweet sessions learned about running one,
    appended at each session's wrap-up. Plain text, read whole."""
    p = os.path.join(config.out_dir("state"), LESSONS)
    if not os.path.isfile(p):
        return ""
    with open(p, encoding="utf-8") as fh:
        return fh.read()


def _tweet_rows(every):
    rows = [{"ref": t["file"], "date": t["date"].isoformat(), "text": t["text"],
             "likes": t["likes"], "retweets": t["retweets"]} for t in every]
    if len(rows) <= MAX_TWEETS_RECENT + MAX_TWEETS_TOP:
        return rows, False
    keep = {r["ref"] for r in rows[:MAX_TWEETS_RECENT]}
    keep |= {r["ref"] for r in sorted(rows, key=lambda r: -(r["likes"] or 0))[:MAX_TWEETS_TOP]}
    return [r for r in rows if r["ref"] in keep], True


def _signal_dicts(signals):
    """Signals → plain dicts, keeping the full text each source handed over.

    `meta["notes"]` is the notes behind a move, and `meta["text"]` the whole of anything else
    (the full poem, the whole session summary); `detail` is the excerpt a prompt used to quote. Both go in — the
    excerpt is what the source thought was the salient part, which is worth knowing even
    when you have the whole thing.
    """
    out = []
    for s in signals:
        meta = s.meta or {}
        row = {"source": s.source, "kind": s.kind, "title": s.title,
               "ref": s.ref, "excerpt": s.detail,
               "score": round(float(s.score or 0.0), 3)}
        # A move is about several notes at once. They go in one by one, each with its id,
        # date and attribution, because a session quotes them back and has to say whose
        # words they are; one joined block of prose could not be cited.
        if meta.get("notes"):
            row["notes"] = meta["notes"]
        else:
            row["text"] = meta.get("text") or ""
        out.append(row)
    return out


def gather(log=print, want_papers=True, want_graph=True, want_posts=True, want_misc=True,
           want_audua=True, want_tweets=True, want_books=True):
    """Read every source and return the material, plus a note of what failed.

    A source that is unreachable is recorded in `unavailable` and skipped rather than
    aborting the run: the indexia container is often down, and three sources' worth of
    material plus an honest note about the fourth beats nothing at all. The session reading
    the snapshot is told to say so out loud rather than quietly writing a run with a corpus
    missing — a silent gap is the one failure mode that would look like a settled corpus.
    """
    log = log or (lambda *_: None)
    now = datetime.now(timezone.utc)
    out = {
        "generated_at": now.isoformat(),
        "date": now.strftime("%Y-%m-%d"),
        "unavailable": {},
        "interests": config.interests(),
        "exclude": config.exclude(),
        "previous_prompts": _prompt_history(),
    }

    def attempt(name, fn, default):
        try:
            out[name] = fn()
        except SystemExit as e:                      # sources raise SystemExit for "unreachable"
            out[name] = default
            out["unavailable"][name] = str(e)
            log(f"[gather] {name} unavailable — {e}")
        except Exception as e:                       # noqa: BLE001
            out[name] = default
            out["unavailable"][name] = f"{type(e).__name__}: {e}"
            log(f"[gather] {name} failed — {type(e).__name__}: {e}")

    db = None
    if want_graph:
        try:
            db = corpus.connect()
        except SystemExit as e:
            out["unavailable"]["indexia"] = str(e)
            log(f"[gather] indexia unavailable — {e}")

    out["notes"] = {"flagged": [], "recent": []}
    if db is not None:
        attempt("notes", lambda: {
            "flagged": _signal_dicts(corpus.signals(db, log=log)),
            "recent": [{"id": n.get("id"), "title": n.get("title") or "(untitled)",
                        "body": n.get("body") or "",
                        "created_at": n.get("created_at") or "",
                        "source_ref": n.get("source_ref") or ""}
                       for n in corpus.recent_notes(db, limit=RECENT_NOTES)],
        }, {"flagged": [], "recent": []})

    if want_posts:
        def _posts():
            every = posts.load()
            profile = arxiv.build_profile(db, log=lambda *_: None)
            flagged = {s.ref for s in posts.signals(profile=profile, log=lambda *_: None)}
            return [{"ref": p["file"], "title": p["title"],
                     "date": p["date"].isoformat(),
                     "categories": p["categories"], "keywords": p["keywords"],
                     "description": p["description"],
                     "text": posts.plain_text(p),
                     "adjacent_to_current_reading": p["file"] in flagged}
                    for p in sorted(every, key=lambda p: p["date"], reverse=True)]
        attempt("posts", _posts, [])

    if want_misc:
        def _misc():
            return [{"ref": m["file"], "title": m["title"],
                     "date": m["date"].isoformat() if m["date"] else "",
                     "text": m["text"]}
                    for m in misc.load()]
        attempt("misc", _misc, [])

    if want_tweets:
        def _tweets():
            every = tweets.load()
            rows, capped = _tweet_rows(every)
            # The voice profile's staleness is a count, so it is judged against every tweet,
            # not the capped list.
            v = voice.load(n_tweets=tweets.count())
            out["voice"] = {k: v[k] for k in
                            ("exists", "built_at", "built_from", "tweets_now",
                             "tweets_since", "stale", "text")}
            if capped:
                out["tweets_capped"] = (f"{len(rows)} of {len(every)} tweets: the newest "
                                        f"{MAX_TWEETS_RECENT} plus the {MAX_TWEETS_TOP} "
                                        "most-liked")
            return rows
        attempt("tweets", _tweets, [])
        out["previous_tweets"] = _tweet_history()
        out["tweet_lessons"] = _tweet_lessons()

    # Your reading outside arxiv. Every book goes in with its summary — the summary exists
    # for exactly this reader: a session that has not read the book and needs to know what
    # it is before connecting it to anything. Order is the books card's: newest read first.
    # Sample books (`scripts/books.sh demo`) are left out: they are for trying the tab, and
    # a session should never pitch a prompt from a play the user did not read.
    if want_books:
        attempt("books", lambda: [
            {"ref": b["ref"], "title": b["title"], "author": b["author"],
             "status": b["status"], "started": b["started"], "finished": b["finished"],
             "text": b["summary"]}
            for b in books.load() if not b["demo"]], [])

    if want_audua:
        def _audua():
            every = audua.sessions()
            rows = []
            recent_full = 0
            for s in every:
                is_recent = audua.is_recent(s["date"])
                row = {"ref": s["stem"], "date": s["date"].isoformat(),
                       "recent": is_recent,
                       "has_open_threads": bool(s["threads"])}
                # The whole summary only for sessions still within the recency window. A
                # session that has aged out is context, not material.
                if is_recent and recent_full < MAX_SESSIONS_FULL:
                    row["text"] = s["summary"]
                    recent_full += 1
                else:
                    row["intro"] = s["intro"]
                rows.append(row)
            return rows
        attempt("sessions", _audua, [])

    if want_papers:
        def _papers():
            q = status.Queue()
            return {
                "read": [{"ref": p.get("id"), "title": p.get("title", ""),
                          "authors": p.get("authors") or [],
                          "published": p.get("published", ""),
                          "read_on": (p.get("changed_at") or "")[:10],
                          "url": p.get("url", ""),
                          "matched": p.get("matched") or [],
                          "text": p.get("abstract", "")}
                         for p in sorted(q.by_status("read"),
                                         key=lambda p: p.get("changed_at") or "",
                                         reverse=True)],
                # Unread papers are not prompt material — a prompt shows you again what you
                # have read, and you have not read these. They
                # are here as context: what you are about to read says something about what
                # you are currently thinking about.
                "waiting": [{"ref": p.get("id"), "title": p.get("title", ""),
                             "matched": p.get("matched") or []}
                            for p in q.active()],
            }
        attempt("papers", _papers, {"read": [], "waiting": []})

    if want_tweets and isinstance(out.get("previous_tweets"), dict):
        out["previous_tweets"]["dormant"] = _dormant_topics(out)

    return out


def write(data, log=print):
    """Write the snapshot atomically, and return where it went."""
    dest = path()
    tmp = dest + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, dest)          # atomic: a session cannot read a half-written snapshot
    if log:
        log(f"[gather] {dest} ({os.path.getsize(dest) // 1024}KB)")
    return dest


def load():
    """The current snapshot, or a SystemExit telling you to run the gather."""
    p = path()
    if not os.path.isfile(p):
        raise SystemExit(f"no material yet — run `bash scripts/gather.sh` first ({p})")
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as e:
        raise SystemExit(f"{p} is unreadable ({e}) — re-run `bash scripts/gather.sh`")


def summarize(data):
    """One line per source: what a gather actually found. For the CLI and doctor."""
    notes = data.get("notes") or {}
    papers = data.get("papers") or {}
    return {
        "flagged notes": len(notes.get("flagged") or []),
        "recent notes": len(notes.get("recent") or []),
        "posts": len(data.get("posts") or []),
        "misc": len(data.get("misc") or []),
        "tweets": len(data.get("tweets") or []),
        "voice stale": bool((data.get("voice") or {}).get("stale")),
        "sessions": len(data.get("sessions") or []),
        "recent sessions": sum(1 for s in (data.get("sessions") or [])
                               if s.get("recent")),
        "books": len(data.get("books") or []),
        "papers read": len(papers.get("read") or []),
        "papers waiting": len(papers.get("waiting") or []),
    }
