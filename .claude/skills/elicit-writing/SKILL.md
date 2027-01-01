---
name: elicit-writing
description: Read the user's gathered source material and present connected passages from their reading and writing back to them, numbered, for their response. Use when the user asks what they should write, wants prompts or elicitations, asks to respond to a paper, a recorded run, or their own earlier work, or wants to open a session to respond to a prompt in indexia or perceptua. For managing which papers are queued use the reading-queue skill. For tweets or anything short to post, use elicit-tweets.
---

# Eliciting writing

**You show; they answer.** A prompt is a *presentation*: passages from what the user has
been reading and writing, quoted exactly and set side by side, then "What do you say to
these?" You choose the passages and find what connects them. You do not tell the user what
to write, what the passages mean, or what form a response should take.

This is ekphrasis in the sense that the user is answering something put in front of them.
Until 2027-01-01 prompts were assignments ("Write the essay that…"), each with a register
and a destination. The user found less interest in those than in simply seeing the connected
material again. The form of a response follows from the response (short or verbose,
sententious or argumentative), and one presentation may draw several.

**Gathering is a script, judging is you.** The script cannot tell the user's sense of a word
from the field's; you can.

```
                        one move, when the user asks for it
        ┌──────────────────────────────────────────────────────────┐
        │  scripts/gather.sh → state/material.json → YOU → state/prompts.json
        └──────────────────────────────────────────────────────────┘
                                                         ↓
                                            scripts/prompts.sh render
                                                         ↓
                                   prompts/latest.md  +  scripts/write.sh <n> <place>
```

## The loop

**Gathering and judging are one move.** Nothing runs on a schedule — there is no cron job,
deliberately — so a run of prompts stays exactly as it is until the user asks for new ones.
When they do, you do the whole thing: read the sources *now*, then judge what you read. An
old `state/material.json` is never a reason to skip the gather; a snapshot from Tuesday
would mean judging Friday against a corpus that has moved.

1. **Ask before replacing a run that is still standing.** If `prompts/latest.md` exists and
   the user has not clearly asked for a fresh set — "regenerate", "new prompts", "start
   over" — show them what is currently on offer (`bash scripts/prompts.sh show`) and check
   before going further. Rendering overwrites `prompts/latest.md`, and overwrites the dated
   file if it is the same day. That is fine when it is wanted and annoying when it is not,
   and prompts they have not acted on yet are the whole point of the file. `show` marks each
   one ✓ written or ✗ rejected: a run where everything is decided is spent and replacing it
   needs no ceremony, while one still full of open ones does. If they tell you which of the
   standing prompts to keep, mark the rest rejected (`bash scripts/prompts.sh reject <n>`)
   *before* writing the new run — that is the record the next run after this one reads.
2. **Gather.** `bash scripts/gather.sh`. Always, as part of the same move. It is a read —
   nothing is decided, and it takes a couple of seconds.
3. **Read `state/material.json`.** All of it. ~300KB, so read it in parts; it is meant to be read, not grepped.
   If a source shows up under `unavailable` (the indexia container is often down), say so
   plainly rather than quietly writing a run with a corpus missing.
4. **Look further back in indexia** for what belongs beside what you found: see *Older
   notes*. The snapshot holds only the recent and flagged ones.
5. **Choose the presentations and write `state/prompts.json`**: schema below.
6. **`bash scripts/prompts.sh check`** until it passes (it holds every quotation against
   the material), then **`bash scripts/prompts.sh
   render`**. Never hand-write `prompts/latest.md`; it is derived.
7. Show the user the presentations themselves, passages included, and stop. If they answer
   one right there, see *When they respond in the chat*.

## What is in the material

| key | what it is |
|---|---|
| `notes.flagged` | indexia moves 3–6: unnamed themes, ratified contradictions, orphans, anniversaries, structural debt. Each has `notes`: every note involved, with its `id`, `title`, `body`, `created_at` and `source_ref`. |
| `notes.recent` | the last 25 notes in full. What they have been thinking about lately. `source_ref` says whose words the body is: the user's own notes are signed Aphorikles; the rest are quotations, with titles the user wrote. |
| `posts` | **every** perceptua post, full text. `adjacent_to_current_reading` is a term-overlap hint from `rank.py` — a hint, not a shortlist. Ignore it when you disagree. |
| `tweets` | their tweets, full text, with `likes`. Their own finished writing, citable like a post (`source: "tweets"`, ref = filename). Prompts here never draft a tweet — that is the Tweets tab. `voice`, `previous_tweets` belong to `elicit-tweets`; ignore them. |
| `misc` | **every** file dropped in the gitignored `misc/` folder, full text — loose `.txt`/`.md` fragments, plus markdown made from scanned handwritten pages by the `scan-misc` skill. No scoring, no shortlist: the folder stays small on purpose, so everything in it is in play. |
| `sessions` | audua run recordings. Ones recorded in the last 30 days (`recent: true`) carry the whole `summary.md` and may be presented. The summary is a session's account of the run, so attribute it as one ("Summary of your run") except where it quotes the user; older ones carry `intro` only, as context. |
| `papers.read` | papers marked read, with abstracts. **Only these may be presented.** A passage the user noted down from a paper says more than its abstract. |
| `books` | their reading list outside arxiv (the `reading-list` skill adds to it), newest read first: `title`, `author`, `status` (`planned`/`reading`/`finished`/`abandoned`), `started`, `finished`, and `text` — a summary a session wrote of what the book is, not anything the user said about it. **Never present the summary**; `check` refuses it. Use a note the user took from the book, or words from the book itself that you have fetched and checked. |
| `papers.waiting` | the unread queue — context on where their attention is going, not prompt material. |
| `interests` / `exclude` | what they have said they care about, independent of what they have written. |
| `previous_prompts` | **what you presented last time, and what became of it.** Because nothing regenerates on a schedule, a standing run may be days old. Each carries a `status`: `open` (undecided), `written` (they have responded), `rejected` (they turned it down; see below). |

## Older notes

```bash
bash scripts/notes.sh                       # every note's title, newest first
bash scripts/notes.sh --like <id> [<id> …]  # nearest in meaning to these notes (~1s)
bash scripts/notes.sh --text silence        # containing these words (or --source Timaeus)
bash scripts/notes.sh -q "a phrase"         # nearest in meaning to a phrase (~30s)
bash scripts/notes.sh --show <id> [<id> …]  # these notes, whole
```

Do this every run. Read the titles through once, then use `--like` on the two or three live
notes or passages you are building around; `-q` is for when the seed is not a note (a line of
verse, a paper). Given several ids, `--like` finds what belongs with all of them.

Search finds *likeness*, which is the weakest connection. Nearest is a candidate, not a
verdict, and the note that strains against a passage may be far down the list or found only
by reading the titles. Anything found here can be presented: `check` reads it from indexia.

## Choosing what to show

Aim for **3–5** presentations, each of one to four passages.

- **Connection is the point of reading everything.** The best presentation puts together
  passages no single source could have: a line of Plato noted in October, the user's own
  sentence from November, a paper from last week. Lead with these when they are real.
- **Real means the connection survives reading both.** A shared word is not one: `hills` in
  a pantoum is prosody and `hills` in a run recording is a hill. Drop a pun silently.
- **Agreement is the weakest connection.** Passages that strain against each other, answer
  each other across centuries, or meet from different fields give more to respond to.
- **Put the user's own words in the company of their reading** whenever they bear on it.
- **Strong passages over complete coverage.** Choose the lines worth seeing again, and quote
  enough to be reread properly: a sentence if it stands alone, a paragraph if it needs it,
  whole stanzas of verse. Keep the original language beside a translation when the note has both.
- **One passage alone is a fine presentation** if it is strong enough.
- **Prefer live over structural.** What they are circling now beats a technically orphaned
  note from June.
- **Order is part of the presentation.** Put the passages where they speak to each other.

**What may come back.** An `open` presentation can return when new material joins it; do not
reissue it unchanged. A `rejected` one is an answer: it does not come back, reworded or
rearranged, unless something genuinely new has landed on it, and then that leads. A
`written` one is done, but the response may itself be a passage worth showing later.

**And say so when there is nothing.** Two good presentations beat five thin ones, and "nothing
calls to be seen again" is a real answer.

Papers are presented only once marked read, never from `papers.waiting`. Recordings are
eligible for 30 days, run after run.

## Saying nothing about them

You have read the corpus and will see what the connection implies. Keep it to yourself: this
is indexia's spec §8.2 boundary, and it is why the project exists. The passages do the work.

- **`title`** names what is there, plainly: "Motion, rest, silence". Not a claim, not a
  question, not a task.
- **`because`** is usually empty. Use it only when the passages do not show their own
  connection, for one factual line: "You noted the second three days after finishing the
  first." Never what it means, and never why it ought to interest them.
- **The closing question is fixed** and supplied for you. You cannot write one, because a
  question composed for the passages is where a thesis gets back in.
- **Form is not your concern.** Never mention essay, note, verse, journal or length, in the
  file or in the chat, unless the user does.

## The schema

Write `state/prompts.json`. Order is preserved exactly, of prompts and of passages.

```json
{
  "prompts": [
    {
      "title": "Motion, rest, silence",
      "passages": [
        {"source": "indexia", "ref": "20261006T142804557Z",
         "from": "Plato, Timaeus 57e–58a", "date": "noted 2026-10-06",
         "text": "motion never consents to exist within uniformity."},
        {"source": "indexia", "ref": "20261125T200545648Z",
         "from": "You", "date": "2026-11-25",
         "text": "There must be \"places\" within the soul where inequality is brought into balance & where thought comes to rest in knowledge."}
      ],
      "because": "optional, usually absent"
    }
  ]
}
```

- `source` is one of `indexia`, `perceptua`, `misc`, `tweets`, `audua`, `books`, `arxiv`.
  `ref` is the note id, filename, audua stem or arxiv id, as it appears in the material
  or in `notes.sh`.
- `from` says **whose words** these are: the author and work, or "You". Get this right: most
  note bodies are quotations.
- `text` is **word for word**. Line breaks may differ. Mark anything left out with `…` or
  `[…]`. `check` and `render` refuse a passage that is not in its source.
- Write the file fresh each run. Don't carry over `generated_at`: a run that has it is
  treated as already rendered, and misquotations only warn.
- `n` and `sources` are derived. `ask`, `register`, `form` and the other fields that
  assigned writing are refused.

## When they respond in the chat

A response may come right away, in this session. Take it as it comes: let them finish,
follow what they say, and hand over the source if they want to read further. Don't draft for
them, summarise them into a thesis, or propose a form. If they want to keep it, open a
session in the place they name (below); eliciter cannot save it.

## Opening a session to respond in

```bash
bash scripts/write.sh              # list what is on offer
bash scripts/write.sh 3            # show prompt 3
bash scripts/write.sh 3 perceptua  # respond to it in a session there
bash scripts/write.sh indexia      # a session there with no particular prompt
bash scripts/write.sh 3 indexia --print  # show the brief and the command, launch nothing
```

**The user names the place** (indexia, perceptua or misc). Don't pick one or suggest one; if
they haven't said, ask. The same prompt can be opened in several. The new session gets the
passages with their refs, and is told to let the user speak first.

Opening a session marks nothing. When the user says they are done with a prompt,
`bash scripts/prompts.sh written <n>`.

eliciter cannot commit anything: that is enforced, not conventional. Saving is done in the
target project, with its own tools.
