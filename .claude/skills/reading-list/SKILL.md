---
name: reading-list
description: Add a book, paper or essay to eliciter's reading list, or update one already on it — started it, finished it, gave up on it, a date changed. Use when the user says they want to add something to their reading list, started or finished reading something, plans to read something, or asks what is on their reading list. To find something new to read on a topic use the find-reading skill.
---

# The reading list

One list for books, papers and essays. Each is a file in `books/` (gitignored) and shows on
the UI's **Reading** tab: reading now, to read, done. The only writer is
`eliciterlib/bookstore.py`, reached through `scripts/reading.sh`; never write a file in
`books/` yourself.

## Everything on it can be read

`--access` is required, and is one of two things:

- **`owned`** — the user has it. Mostly books.
- **the address of an open copy** — mostly papers. It must open in full, free, without an
  account. Open it before you save it. If the site refuses you, ask the user to check.

Nothing paywalled goes on the list. Mention it if it matters, and look for an open copy. A
DOI is refused, because it leads to the publisher.

## Adding

| field | notes |
|---|---|
| `--title`, `--author` | as the work has them; several authors comma-separated |
| `--kind` | `book` (the default), `paper` or `essay` |
| `--access` | as above |
| `--status` | `planned` (the default), `reading`, `finished` or `abandoned` |
| `--started`, `--finished` | a begun or finished book needs a start date; otherwise only if known. Never guess |
| `--why` | one line on why it is worth their time; for something found in a search |
| `--abstract` *or* `--summary` | see below |

1. **Ask only for what you don't have**, in one short message. "I just finished
   *Middlemarch*, started it in September" gives a title, a status and a rough start.
   For a book they mention reading, assume `owned` and say so when you read it back.
2. **Dates are `YYYY-MM-DD`.** Turn "last Tuesday" into a date and say which you used. If they
   only know the month, use the 1st and say so.
3. **The text.** For a paper, `--abstract` with its own abstract, **word for word**: it may
   later be quoted back to them as the authors' words. For anything else, `--summary`: two to
   four plain sentences of yours on what it is about, for later sessions to connect it by. If
   you don't know the work, say so and write only what the user told you. No verdict, and
   nothing about their opinion unless they gave one.
4. **Read back once, then save.** One line: *title — author, status, dates, access*. When
   they have just picked it from your recommendations, that is already their yes.

   ```bash
   bash scripts/reading.sh add --title "…" --author "…" --access owned \
     --status reading --started 2026-11-02 --summary "…"
   ```

   If `add` says it is already on the list, it is an update.

## Updating

"I finished *Coriolanus* yesterday" is an update. Find its ref with `bash scripts/reading.sh`
(a filename; an arxiv id works too), then:

```bash
bash scripts/reading.sh update coriolanus-william-shakespeare --status finished --finished 2026-11-20
```

Only the flags given change. `--finished ""` clears an end date. Something `planned` or
`reading` cannot carry an end date, so set the status in the same call. "Not for me" is
`abandoned`; it stays on record so that a later search does not offer it again. The Reading
tab's buttons do the same, and ask for the dates.

`bash scripts/reading.sh demo` writes sample plays flagged `demo: true`, and `demo --clear`
removes exactly those. Samples are never gathered.

## What the list is for

`scripts/gather.sh` puts every entry into `state/material.json` under `reading`, and `reading`
is a source a prompt may cite. Finishing something is what makes it material; what is
`planned` is only context.
