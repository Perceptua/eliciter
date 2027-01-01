---
name: find-reading
description: Find papers, essays or books on a topic the user names, across arxiv, philosophy archives, open journals, archive.org and the wider web, narrowed by what they care about; recommend 3–5 and save only the ones they choose to the reading list. Use when the user wants something to read on a topic, secondary literature on what they are reading, recent papers on a question, or asks to browse a field ("anything riveting in the history of maths lately?"). Also covers sweeping arxiv's recent papers. For adding or updating something they already have in mind use the reading-list skill; for citations for a prompt they are drafting use elicit-research.
---

# Finding something to read

The user brings a topic, usually because they are in the middle of reading something. You
find the best few things on it. **The topic decides what counts; their interests decide the
order.** Nothing here runs unasked, and nothing is queued.

## The loop

1. **Know the question.** Take it from what they said. If it is broad ("something on
   Quine"), look at what they are on before asking: `bash scripts/reading.sh` for what is
   under way, and `bash scripts/notes.sh` for their latest notes (`-q "…"` or `--text …` for
   the topic). Ask one short question only if the topic is still open to two quite different
   searches.
2. **Know the filter.** `bash scripts/interests.sh` (interests, and excludes, which mark the
   field's sense of a shared word), their notes on the topic, the books under way, and what
   they turned down: `abandoned` entries on the list and `rejected` ones in
   `state/papers.json`. In this profile `agency`, `agents` and `alignment` mean Levin and
   basal cognition, not LLM tooling.
3. **Search wide.** Several WebSearch queries in one turn, worded differently: the topic
   plainly, its terms of art, the names in the debate. Aim some at archives with
   `allowed_domains`. Look for older work and books as well as papers; on a philosophical or
   historical topic the best thing is often decades old.
4. **Open what looks best, and read it** before recommending. Shortlist about ten, and read
   enough of each to say what it argues and to quote a passage that bears on the question.
   Search summaries are not reading: they misattribute and overstate.
5. **Recommend 3–5**, as below. Fewer if fewer are good; say when the search came up thin.
6. **Save only what they choose**, with the `reading-list` skill's `add`.

## Everything on the list can be read

The user owns it, or it opens on the web in full, free, without an account. So each
recommendation needs the address of an open copy. A preprint, an author's page or a
university repository often has one when the journal does not. An archive.org scan that says
"Borrow" is a loan, not an open copy.

**Something important behind a paywall may be named, never listed.** One line after the
recommendations: what it is, why it matters, and that it is paywalled. Do this only when a
reader of this topic really ought to know it exists. If they have a copy, it is `owned`.

## Where to look, and what opens from here

Tested 2027-01-01.

| where | reading it from a session |
|---|---|
| arxiv | `https://arxiv.org/html/<id>` is the full text; older papers have only the PDF (`https://arxiv.org/pdf/<id>`) |
| plato.stanford.edu, iep.utm.edu | opens in full; the bibliographies are the best map of a debate |
| archive.org | older books; the "full text" link opens as plain text |
| university repositories, open journals | usually a PDF; see below |
| philarchive.org | search finds its papers, but it refuses automated reading |

**PDFs** open too. Take an HTML version if there is one; otherwise download the file to your
scratchpad, never into the repo, and extract its text:

```bash
curl -sL -m 60 -o paper.pdf "<url>" && file paper.pdf   # a refusal often arrives as HTML
pdfinfo paper.pdf | grep Pages
pdftotext paper.pdf paper.txt                           # -f 3 -l 5 for pages 3 to 5
```

- **Almost no text means a scan.** Open the pages as images instead: the Read tool takes a
  PDF with `pages`.
- **Before quoting, look at the page itself** the same way. Extraction runs headers, page
  numbers and footnotes into sentences, drops hyphens at line ends, and garbles formulas.
- If `pdftotext` is missing, the package is `poppler-utils`; tell the user, and say which
  works you could not read.

**If you could not read one, say so.** You may still recommend it on its abstract when it is
clearly strong: "I couldn't open this one from here". Ask them to confirm that it opens
before you save it. Never describe an argument you have not read, and never work around a
site that refuses.

## How to present them

Mark one as the place to start, and put it first. For each:

- **Title**, author, year, kind, and the link
- what it is, in a sentence or two
- why it suits *them*: the note it answers, the book it bears on
- one short passage, word for word, that bears on their question

Something essential to the topic but outside their interests is still shown, and marked that
way. Don't list what you considered and dropped. End by asking which to keep.

## "Anything recent?" and browsing

Recent work on a topic is the same loop with dates in the queries. To browse a field on
arxiv, sweep it:

```bash
bash scripts/sweep.sh fetch --lookback 90 --categories math.HO,physics.hist-ph
bash scripts/sweep.sh titles [--top 40]     # every title, small categories first
bash scripts/sweep.sh show <id> [<id>…]     # full abstracts
bash scripts/sweep.sh save <id> --why "…"   # one the user chose → the reading list
bash scripts/sweep.sh pass <id> [<id>…]     # one they turned down; never offered again
```

Without flags it takes the profile's categories and the lookback in `.env`. A sweep stops at
`ELICITER_ARXIV_MAX_RESULTS` papers, newest first, so name one or two categories for a long
window. The score orders the titles and filters nothing; a 0.00 can be the best paper there.
Read small categories whole, skim the big ones (cs.AI, cs.LG). Recommend 3–5, as above.

If the profile keeps putting the wrong papers on top, that is the `tune-interests` skill.
