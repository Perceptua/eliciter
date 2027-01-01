"""What flows through eliciter: signals in, and the closed vocabulary around a prompt.

A **Signal** is something a source noticed — a note the corpus is leaning on, a session
nothing has answered. Sources emit signals and know nothing about writing; `material.py`
serializes them into `state/material.json` for a session to read.

A prompt is a *presentation*: passages from those sources, set side by side by a Claude
session, and a request for a response. It lives as JSON in `state/prompts.json`;
`render.py` validates and renders it. What this module holds of it is the corpora a passage
may come from and the decisions you can record.

There were registers here (`note`, `verse`, `essay`, `journal`), each with a length and a
project to route to. They went on 2027-01-01, on purpose: the form of a response follows
from the response, which does not exist when the prompt is made, and one presentation may
draw several. eliciter neither assigns a form nor guesses one.
"""
from dataclasses import dataclass, field

# The corpora a prompt may cite. `render.validate` refuses provenance outside this list: a
# prompt naming a source that does not exist is a prompt whose material cannot be opened,
# which is the shape a made-up citation takes here.
#
# The order is the order sections appear in a rendered run, for prompts that cite exactly
# one source. Your own material leads and your reading comes last: an indexia, perceptua, misc
# or audua prompt continues work only you can continue, while a paper prompt is available to
# anyone who read the paper, so when you only get through the top of a run the part that
# survives is the part nobody else could write. misc sits after perceptua because it is also
# finished writing — a dropped fragment or a transcribed page — asking for a reply, same as a
# published poem; tweets are finished writing too, only shorter; audua sits after them
# because a recording is still raw.
#
# A prompt citing *several* corpora is not in this list at all — it heads the file under
# "across", because crossing two corpora is the one thing reading one of them could not
# have produced.
#
# `reading` (your reading list, see `books.py`) comes last: a book or a paper is someone
# else's writing.
SOURCES = ("indexia", "perceptua", "misc", "tweets", "audua", "reading")

# Books and papers were two sources until 2027-01-01. Runs and drafts saved before then
# still name them, and still open.
RENAMED = {"books": "reading", "arxiv": "reading"}


def canonical(source):
    return RENAMED.get(source, source)

# What you can have decided about a prompt. **open** is the absence of a decision, so it is
# never written to the file — see `run.status_of`. The other two are the two things that
# actually happen to a standing offer: you took it up, or you did not want it.
#
# `written` is deliberately not set by `write.sh` opening a session. Opening a session is
# starting, and a run of prompts is a list of things to write, not a list of sessions
# opened — so the only thing that marks a prompt written is you saying you wrote it. One
# presentation may draw several responses; it stays open until you say you are done with it.
PROMPT_STATUSES = ("open", "written", "rejected")

# The same three decisions for a card on the Tweets tab, with `posted` in place of
# `written`: what happens to a drafted tweet is that it goes out, and marking it posted is
# also what saves the text you actually posted into tweets/ (see `tweetstore.py`).
TWEET_STATUSES = ("open", "posted", "rejected")


def source_rank(source):
    """Position in `SOURCES`; an unknown source sorts last rather than raising."""
    try:
        return SOURCES.index(source)
    except ValueError:
        return len(SOURCES)


@dataclass
class Signal:
    """Something a source thinks is worth a reader's attention.

    Note what this no longer claims. It used to carry a `score` that decided which signals
    became prompts, and sources competed on it. Now every signal a source produces reaches
    the session, and `score` is only the source's own note of salience — how loud move 7
    thinks a piece of structural debt is — passed along as one input among many rather than
    as a ranking anything is obliged to honour.

    source      — 'indexia' | 'perceptua' | 'misc' | 'tweets' | 'audua' | 'reading'
    kind        — source-specific discriminator ('move3', 'orphan', 'post-response', …)
    title       — short human label
    detail      — the excerpt the source considers salient
    ref         — provenance a reader can follow: a note id, a post filename, an arxiv id
    score       — 0..1 salience, comparable *within* a source only
    meta        — the rest, including `meta["text"]`: the whole material, not the excerpt
    """
    source: str
    kind: str
    title: str
    detail: str = ""
    ref: str = ""
    score: float = 0.0
    meta: dict = field(default_factory=dict)
