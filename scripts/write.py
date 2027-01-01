#!/usr/bin/env python3
"""Open a session to respond to a prompt in, wherever you want to write.

eliciter is read-only over your projects, so the writing happens *there*, in a session with
that project's own tools, skills and conventions. This is the handoff. A prompt does not
know where its response belongs, because that depends on what you turn out to say, so the
place is yours to name; the same prompt can be opened in several.

  scripts/write.sh                 # list what is on offer
  scripts/write.sh 3               # show prompt 3, and how to open it
  scripts/write.sh 3 perceptua     # respond to it in a session there
  scripts/write.sh indexia         # open a session there with no particular prompt
  scripts/write.sh 3 indexia --print   # show the brief and the command, launch nothing
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from eliciterlib import config                       # noqa: E402

config.bootstrap()

from eliciterlib import render                       # noqa: E402

PLACES = {
    "indexia": lambda: os.environ["ELICITER_INDEXIA_ROOT"],
    # posts live at <repo>/_posts, so the project root is its parent.
    "perceptua": lambda: os.path.dirname(os.path.abspath(config.posts_dir())),
    "misc": lambda: config.misc_dir(),
}


def load_prompts():
    path = os.path.join(config.out_dir("state"), "prompts.json")
    if not os.path.isfile(path):
        raise SystemExit(
            "no prompts yet — `bash scripts/gather.sh`, then ask a session for prompts")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh).get("prompts", [])


def seed_text(p):
    """What the new session is told: the presentation itself, and to let you speak first.

    It names no form and makes no suggestion. This session has not read the corpus, so each
    passage carries its ref and the session is told where to read the rest.
    """
    lines = ["I want to respond to these. eliciter set them side by side from what I have "
             f"been reading and writing (prompt {p['n']}: {p['title']}).", ""]
    if p.get("passages"):
        for x in p["passages"]:
            when = f", {x['date']}" if x.get("date") else ""
            lines += [*(f"> {ln}".rstrip() for ln in x["text"].splitlines()), "",
                      f"— **{x['from']}**{when} ({x['source']} · `{x['ref']}`)", ""]
        if p.get("because"):
            lines += [p["because"], ""]
        lines += [f"**{render.question(p)}**", ""]
    else:                            # a run from before prompts were presentations
        lines += [f"**{p.get('ask', '')}**", ""]
        lines += [f"- {s.get('title') or s['ref']} ({s['source']} · `{s['ref']}`)"
                  for s in p.get("sources") or []] + [""]
    lines += [
        "The passages are excerpts. You can read any of them whole: notes are in indexia, "
        "posts in perceptua/_posts, recordings in audua's output as summary.md, tweets, misc "
        "and books in eliciter's folders, papers at the address on the reading list.",
        "",
        "Ask me what I say to them, then wait: the response starts in my words. Don't offer "
        "a claim, and don't propose a form. What I say will show what it wants to be, and it "
        "may turn out to be more than one thing. When it is ready, save it with this "
        "project's own tools; eliciter cannot write here."]
    return "\n".join(lines)


def launch(project, text, dry):
    cwd = PLACES[project]()
    if not os.path.isdir(cwd):
        raise SystemExit(f"{project} is not at {cwd} — check .env")
    claude = shutil.which("claude")
    if dry or not claude:
        if not claude and not dry:
            print("claude CLI not found on PATH; showing the session brief instead.\n",
                  file=sys.stderr)
        print(f"# cd {cwd} && claude\n")
        print(text)
        return 0
    print(f"[write] opening a session in {project} ({cwd})", file=sys.stderr)
    # Hand the terminal over. The session is interactive and belongs to the user, so this
    # replaces the process rather than capturing it.
    return subprocess.call([claude, text], cwd=cwd)


def main():
    p = argparse.ArgumentParser(prog="write", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("target", nargs="?",
                   help="a prompt number, or a place (indexia|perceptua|misc)")
    p.add_argument("place", nargs="?", choices=tuple(PLACES),
                   help="where to respond to that prompt")
    p.add_argument("--print", dest="dry", action="store_true",
                   help="show the brief and the command; launch nothing")
    a = p.parse_args()

    if a.target in PLACES:
        return launch(a.target, f"I want to do some writing in {a.target}.", a.dry)

    prompts = load_prompts()
    if a.target is None:
        if not prompts:
            print("no prompts — gather, then ask a session for them")
            return 0
        print("on offer:\n")
        for p_ in prompts:
            print(f"  {p_['n']:>2}. {p_['title'][:70]}")
        print(f"\nrespond with:  bash scripts/write.sh <n> <{'|'.join(PLACES)}>")
        return 0

    if not a.target.isdigit():
        raise SystemExit(f"{a.target!r} is neither a prompt number nor a place")
    match = next((x for x in prompts if x["n"] == int(a.target)), None)
    if match is None:
        raise SystemExit(f"no prompt {a.target} — there are {len(prompts)}")
    if a.place is None:
        print(seed_text(match))
        print(f"\n# respond with:  bash scripts/write.sh {a.target} <{'|'.join(PLACES)}>")
        return 0
    return launch(a.place, seed_text(match), a.dry)


if __name__ == "__main__":
    sys.exit(main() or 0)
