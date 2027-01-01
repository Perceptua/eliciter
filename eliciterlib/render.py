"""The prompt file: validate what a session wrote, then render it to markdown.

A prompt is a **presentation**: passages from your reading and writing, quoted and set side
by side, and then one fixed question. It does not tell you what to write, or in what form.
So the session's output is almost entirely quotation, and that decides what is checked here.

A session writes `state/prompts.json`, having read `state/material.json`, and the markdown
is derived from it. The numbers are the interface (`scripts/write.sh 3`), and two artifacts
written independently drift, so there is one artifact and a rendering of it.

`validate()` checks shape, and derives whatever is derivable: `n` from position, `sources`
from the passages, the question from nothing at all (see `question`). It refuses the fields
that used to assign writing (`ask`, `register`, `form`, …) rather than ignoring them, so a
session working from an old habit is told, not quietly obeyed.

`verify()` checks the quotations against the material. A presentation that misquotes you to
yourself is worse than none, and a session is a good reader and an unreliable typist.

House style is indexia's `recent/*.md`: a title, an italic provenance line saying what
generated the file and when it is overwritten, then sections. A run that finds nothing says
*why* — "quiet" and "broken" look identical in an empty file, and only one is your problem.
"""
import re
from datetime import datetime, timezone

from . import books
from .run import status_of
from .signals import PROMPT_STATUSES, SOURCES, canonical

# What a prompt used to carry when it assigned writing. Refused on sight: each one is a way
# of telling you what to write, or in what shape, before you have said anything.
RETIRED = ("ask", "register", "form", "length", "project", "commit", "material", "question")

SOURCE_HEADINGS = {
    "across": "Across your sources — what keeps recurring",
    "indexia": "From your notes — indexia",
    "perceptua": "From your writing — perceptua",
    "misc": "From your other writing — misc",
    "tweets": "From your tweets",
    "audua": "From your recordings — audua",
    "reading": "From your reading",
}


class InvalidPrompts(ValueError):
    """What a session wrote is not a prompt file. The message names the prompt and field."""


def _clean_sources(raw):
    """A `sources` list: [{source, ref, title, why}], deduped, provenance only."""
    out, seen = [], set()
    for item in raw or []:
        if not isinstance(item, dict):
            continue
        src = canonical(str(item.get("source") or "").strip())
        ref = str(item.get("ref") or "").strip()
        if not src or (src, ref) in seen:
            continue
        seen.add((src, ref))
        out.append({"source": src, "ref": ref,
                    "title": str(item.get("title") or "").strip(),
                    "why": str(item.get("why") or "").strip()})
    return out


def sources_for(item, where):
    """A tweet draft's or topic's `sources`, cleaned and checked. (A prompt's are derived
    from its passages instead.)"""
    sources = _clean_sources(item.get("sources"))
    if not sources:
        raise InvalidPrompts(
            f"{where}: at least one entry in `sources` — an item with no provenance "
            "is the machine making something up")
    unknown = [s["source"] for s in sources if s["source"] not in SOURCES]
    if unknown:
        raise InvalidPrompts(
            f"{where}: unknown source(s) {', '.join(sorted(set(unknown)))}; "
            f"expected one of {', '.join(SOURCES)}")
    return sources


def question(prompt):
    """What a presentation ends on. Fixed here rather than written by the session: a
    question composed for the passages is where a thesis, or an assignment, gets back in."""
    return "What do you say to this?" if len(prompt["passages"]) == 1 \
        else "What do you say to these?"


def _passages(raw, where):
    if not isinstance(raw, list) or not raw:
        raise InvalidPrompts(f"{where}: at least one entry in `passages` — a prompt is the "
                             "material shown again, so with no passage there is no prompt")
    out = []
    for j, x in enumerate(raw, 1):
        at = f"{where}, passage {j}"
        if not isinstance(x, dict):
            raise InvalidPrompts(f"{at}: expected an object, got {type(x).__name__}")
        row = {k: str(x.get(k) or "").strip() for k in ("source", "ref", "from", "date", "text")}
        row["source"] = canonical(row["source"])
        for k in ("source", "ref", "from", "text"):
            if not row[k]:
                raise InvalidPrompts(f"{at}: `{k}` is required")
        if row["source"] not in SOURCES:
            raise InvalidPrompts(f"{at}: unknown source {row['source']!r}; "
                                 f"expected one of {', '.join(SOURCES)}")
        out.append(row)
    return out


def validate(raw):
    """Session output → the canonical prompt list. Raises `InvalidPrompts` on anything
    it cannot fix by derivation.

    Order is preserved exactly as written, of prompts and of passages within one: both are
    the session's judgement, made having read everything.
    """
    if not isinstance(raw, list):
        raise InvalidPrompts(f"expected a list of prompts, got {type(raw).__name__}")

    out = []
    for i, p in enumerate(raw, 1):
        where = f"prompt {i}"
        if not isinstance(p, dict):
            raise InvalidPrompts(f"{where}: expected an object, got {type(p).__name__}")
        stray = [k for k in RETIRED if p.get(k)]
        if stray:
            raise InvalidPrompts(
                f"{where}: {', '.join(f'`{k}`' for k in stray)} — a prompt presents passages "
                "and assigns nothing; drop it (see the elicit-writing skill)")
        if not str(p.get("title") or "").strip():
            raise InvalidPrompts(f"{where}: title is required")
        passages = _passages(p.get("passages"), where)

        # A decision you already made about this prompt survives a re-render: `render` on
        # the standing run is an ordinary thing to do, and dropping the field would quietly
        # un-reject a prompt every time. Written only when set (see `run.status_of`).
        status = str(p.get("status") or "").strip().lower()
        decided = {} if status not in PROMPT_STATUSES or status == "open" else {
            "status": status, "decided_at": str(p.get("decided_at") or "").strip()}

        out.append({
            "n": i,                                  # assigned here, never trusted
            "title": str(p["title"]).strip(),
            "because": str(p.get("because") or "").strip(),
            "passages": passages,
            "sources": _clean_sources([{**x, "title": x["from"]} for x in passages]),
            **decided,
        })
    return out


# --- are the quotations quotations? --------------------------------------------

def _squash(text):
    return re.sub(r"\s+", " ", text or "").strip()


def _quotable(material):
    """{(source, ref): text} — everything in the snapshot a passage may be quoted from.

    The reading list is not here: `verify` handles it, since what an entry holds may be an
    abstract, which can be quoted, or a session's summary, which is nobody's passage.
    """
    out = {}
    notes = material.get("notes") or {}
    every = list(notes.get("recent") or [])
    for f in notes.get("flagged") or []:
        every += f.get("notes") or []
    for n in every:
        out["indexia", n.get("id")] = f"{n.get('title') or ''} {n.get('body') or ''}"
    for key, src in (("posts", "perceptua"), ("misc", "misc"), ("tweets", "tweets")):
        for m in material.get(key) or []:
            out[src, m.get("ref")] = m.get("text")
    for s in material.get("sessions") or []:
        out["audua", s.get("ref")] = s.get("text") or s.get("intro")
    return {k: _squash(v) for k, v in out.items()}


def _quotes(passage, full):
    """Is `passage` in `full`, word for word? Line breaks may differ, and an omission may be
    marked with `…` or `[…]`; the pieces around it must then appear in order."""
    passage = _squash(passage)
    if passage in full:
        return True
    at = 0
    pieces = [x.strip() for x in re.split(r"\[(?:…|\.\.\.)\]|…", passage) if x.strip()]
    for piece in pieces:
        found = full.find(piece, at)
        if found < 0:
            return False
        at = found + len(piece)
    return bool(pieces)


def verify(prompts, material):
    """→ (problems, unchecked): passages that are not in the material, and passages it
    cannot settle. Both are lists of sentences; an empty `problems` means every quotation
    that could be checked is exact."""
    have = _quotable(material)
    listed = {}
    for b in material.get("reading") or []:
        listed[b.get("ref")] = b
        if books.arxiv_id(b.get("access")):
            listed[books.arxiv_id(b["access"])] = b
    problems, unchecked = [], []
    for p in prompts:
        for j, x in enumerate(p["passages"], 1):
            at = f"prompt {p['n']}, passage {j} ({x['source']} · {x['ref']})"
            if x["source"] == "reading":
                b = listed.get(x["ref"]) or listed.get(books.arxiv_id(x["ref"]) or None)
                if b is None:
                    problems.append(f"{at}: not on the reading list")
                elif b.get("status") == "planned":
                    problems.append(f"{at}: not read yet — a prompt shows again what has been")
                elif _quotes(x["text"], _squash(b.get("text"))):
                    if b.get("holds") != "abstract":
                        problems.append(f"{at}: that is the summary a session wrote, "
                                        "not the work itself")
                else:
                    unchecked.append(f"{at}: its full text is not in the material — check it "
                                     "against the work itself")
            elif (x["source"], x["ref"]) not in have:
                problems.append(f"{at}: no such item in the material")
            elif not _quotes(x["text"], have[x["source"], x["ref"]]):
                problems.append(f"{at}: not word for word in the source")
    return problems, unchecked


def _section(prompt):
    """Which section a prompt belongs under: its single source, or 'across'.

    Sections are still the sources — a run reads as *your notes, your writing, your
    recordings, your reading* — but a prompt that draws on more than one no longer needs a
    source of its own to live in. It leads the file, because a prompt that crosses two
    corpora is the one thing in a run that could not have come from reading one of them.
    """
    srcs = {s["source"] for s in prompt["sources"]}
    return srcs.pop() if len(srcs) == 1 else "across"


def render(prompts, stats=None):
    stats = stats or {}
    now = datetime.now(timezone.utc)
    L = [f"# Elicitations — {now.strftime('%Y-%m-%d')}", ""]
    L += ["_Written by a Claude session from `state/material.json`; rendered by "
          "`scripts/prompts.sh render` and overwritten on each run. Each one sets passages from "
          "your reading and writing side by side and asks what you say to them; what you "
          "answer, in what form, and how many times is yours. eliciter reads "
          "indexia, audua, perceptua, misc, and tweets through a read-only gate and writes to none "
          "of them; `scripts/write.sh <n>` opens a session to respond in._", ""]

    if stats.get("gathered_at"):
        L += [f"_From material gathered {stats['gathered_at']}._", ""]

    if not prompts:
        L += ["## Nothing to ask", "",
              stats.get("quiet") or
              "Nothing in the sources called to be seen again. That is a real answer.", ""]
        return "\n".join(L)

    tally = [f"{len(prompts)} presentation{'' if len(prompts) == 1 else 's'}"]
    # What you have done with the run, when you have done anything. Rendered from the same
    # field the UI writes, so a file re-rendered after a week of deciding says so — but a
    # fresh run stays a clean list rather than carrying three zeroes nobody asked for.
    decided = [(status_of(p), p) for p in prompts]
    n_written = sum(1 for st, _ in decided if st == "written")
    n_rejected = sum(1 for st, _ in decided if st == "rejected")
    if n_written or n_rejected:
        tally += [f"{n_written} written", f"{n_rejected} rejected",
                  f"{len(prompts) - n_written - n_rejected} still open"]
    L += ["_" + " · ".join(tally) + "._", ""]

    # Walk the run in the order the session wrote it, opening a section whenever the
    # section changes. Grouping by filtering instead would reorder the run, and the order
    # is a judgement the session made on purpose.
    section = None
    for p in prompts:
        sec = _section(p)
        if sec != section:
            section = sec
            L += [f"## {SOURCE_HEADINGS.get(sec, sec)}", ""]
        st = status_of(p)
        # The mark goes in the heading, where it is visible in a table of contents and in
        # the one-line grep people actually use on this file. A decided prompt keeps its
        # whole entry: what you turned down is part of what a run asked, and deleting it
        # here would make the file disagree with `state/prompts.json`.
        mark = {"written": "  ✓ written", "rejected": "  ✗ rejected"}.get(st, "")
        L += [f"### {p['n']}. {p['title']}{mark}", ""]
        for x in p["passages"]:
            when = f", {x['date']}" if x["date"] else ""
            L += [_quote(x["text"]), "",
                  f"— **{x['from']}**{when} ({x['source']} · `{x['ref']}`)", ""]
        if p["because"]:
            L += [f"_{p['because']}_", ""]
        L += [f"**{question(p)}**", ""]
        if st == "open":
            L += [f"→ `bash scripts/write.sh {p['n']} <indexia|perceptua|misc>` to respond", ""]
        else:
            when = (p.get("decided_at") or "")[:10]
            L += [f"— {st}{f' {when}' if when else ''} · "
                  f"`bash scripts/prompts.sh reopen {p['n']}` to put it back on offer", ""]
    return "\n".join(L)


def _quote(text):
    """Blockquote a block, keeping blank lines inside it part of the quote. A bare blank
    line would end the quote and dump the rest of a poem into the page body."""
    return "\n".join(f"> {ln}" if ln.strip() else ">" for ln in text.splitlines())
