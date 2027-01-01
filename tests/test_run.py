"""Deciding about a prompt: the status survives, and it survives a re-render.

Two things are worth pinning here, and the second is the one that would actually break.

`Run.mark` is small enough to read, but it is the only writer of `state/prompts.json` after
a session has written it, so "open is the absence of the field" and "reopen removes it
again" are the contract everything else reads through.

The re-render case is the trap. `prompts.sh render` rebuilds every prompt from the session's
JSON, deriving `n` and `sources` rather than trusting them — and a field it does
not know about is a field it drops. Rendering a run you had already marked would have
quietly put every rejected prompt back on offer, and nothing would have said so.

These run against a temp file, never the real run.
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from eliciterlib import config                       # noqa: E402

config.bootstrap()

from eliciterlib import corpus, render, run          # noqa: E402

PROMPTS = [
    {"title": "A claim", "passages": [
        {"source": "indexia", "ref": "20260905T014545161Z", "from": "You", "date": "2026-09-05",
         "text": "Thought comes to rest in knowledge."}]},
    {"title": "An argument", "because": "Both speak of rest.", "passages": [
        {"source": "misc", "ref": "a.md", "from": "You", "text": "first line\n\nthird line"},
        {"source": "arxiv", "ref": "2609.00001v1", "from": "Fedosov & al.", "text": "triggered by silence"}]},
]

MATERIAL = {
    "notes": {"recent": [], "flagged": [{"notes": [
        {"id": "20260905T014545161Z", "title": "Rest",
         "body": "If so,\nThought comes to rest\nin knowledge. And motion ends."}]}]},
    "misc": [{"ref": "a.md", "text": "first line\nsecond\nthird line"}],
    "reading": [
        {"ref": "goals.md", "kind": "paper", "status": "finished", "holds": "abstract",
         "access": "https://arxiv.org/abs/2609.00001v1", "text": "action triggered by silence"},
        {"ref": "later.md", "kind": "paper", "status": "planned", "holds": "abstract",
         "access": "https://arxiv.org/abs/2609.00002v1", "text": "unread"},
        {"ref": "b.md", "kind": "book", "status": "reading", "holds": "summary",
         "access": "owned", "text": "A novel about a whale."}],
}


class TestRun(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, "prompts.json")
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"generated_at": "2026-09-17T16:00:00+00:00",
                       "prompts": render.validate(PROMPTS)}, fh)

    def reload(self):
        return run.Run(self.path)

    def test_open_by_default(self):
        r = self.reload()
        self.assertEqual([run.status_of(p) for p in r.prompts], ["open", "open"])
        self.assertNotIn("status", r.prompts[0])

    def test_mark_round_trip(self):
        r = self.reload()
        r.mark(1, "written")
        r.mark(2, "rejected")
        r.save()

        r2 = self.reload()
        self.assertEqual(run.status_of(r2.find(1)), "written")
        self.assertEqual(run.status_of(r2.find(2)), "rejected")
        self.assertTrue(r2.find(1)["decided_at"])
        self.assertEqual(r2.counts(), {"open": 0, "written": 1, "rejected": 1})

        r2.mark(1, "open")
        r2.save()
        self.assertNotIn("status", self.reload().find(1))

    def test_meta_is_preserved(self):
        """Saving a decision must not drop what the session wrote around the prompts."""
        r = self.reload()
        r.mark(1, "written")
        r.save()
        with open(self.path, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["generated_at"], "2026-09-17T16:00:00+00:00")

    def test_status_survives_a_re_render(self):
        """The one that would silently un-reject a whole run."""
        r = self.reload()
        r.mark(2, "rejected")
        r.save()
        again = render.validate(self.reload().prompts)
        self.assertEqual(run.status_of(again[1]), "rejected")
        self.assertTrue(again[1]["decided_at"])
        self.assertEqual(run.status_of(again[0]), "open")

    def test_rendered_markdown_says_so(self):
        r = self.reload()
        r.mark(2, "rejected")
        r.save()
        text = render.render(render.validate(self.reload().prompts))
        self.assertIn("✗ rejected", text)
        self.assertIn("1 rejected", text)
        # A decided prompt does not advertise the command that writes it.
        self.assertNotIn("scripts/write.sh 2", text)
        self.assertIn("scripts/write.sh 1", text)

    def test_bad_status_and_missing_prompt(self):
        r = self.reload()
        with self.assertRaises(ValueError):
            r.mark(1, "finished")
        with self.assertRaises(KeyError):
            r.mark(99, "written")

    def test_stale_run_is_refused(self):
        """The UI's window: the run was replaced between painting and clicking."""
        r = self.reload()
        with self.assertRaises(run.StaleRun):
            r.mark(1, "written", expect_title="Some prompt from last week")
        self.assertEqual(run.status_of(self.reload().find(1)), "open")
        r.mark(1, "written", expect_title="A claim")     # the title it really has


class TestPresentation(unittest.TestCase):
    """A prompt shows passages and asks one fixed question. It assigns nothing."""

    def one(self, source, ref, text):
        return render.validate([{"title": "t", "passages": [
            {"source": source, "ref": ref, "from": "x", "text": text}]}])

    def problems(self, *a):
        return render.verify(self.one(*a), MATERIAL)[0]

    def test_assigning_fields_are_refused(self):
        for field in render.RETIRED:
            with self.assertRaises(render.InvalidPrompts) as cm:
                render.validate([{**PROMPTS[0], field: "essay"}])
            self.assertIn(field, str(cm.exception))

    def test_passages_are_required_and_attributed(self):
        good = PROMPTS[0]["passages"][0]
        for bad in ([], None, [{**good, "from": ""}], [{**good, "text": " "}],
                    [{**good, "source": "twitter"}]):
            with self.assertRaises(render.InvalidPrompts):
                render.validate([{"title": "t", "passages": bad}])

    def test_sources_are_derived(self):
        out = render.validate(PROMPTS)
        self.assertEqual([(s["source"], s["ref"]) for s in out[1]["sources"]],
                         [("misc", "a.md"), ("reading", "2609.00001v1")])

    def test_rendered_passages_and_question(self):
        text = render.render(render.validate(PROMPTS))
        self.assertIn("> first line\n>\n> third line", text)
        self.assertIn("What do you say to this?", text)
        self.assertIn("What do you say to these?", text)

    def test_exact_quotations_pass(self):
        [p1, p2] = render.validate(PROMPTS)
        self.assertEqual(render.verify([p1], MATERIAL), ([], []))
        # "first … third" dropped a line without marking it.
        self.assertEqual(len(render.verify([p2], MATERIAL)[0]), 1)
        self.assertEqual(self.problems("misc", "a.md", "first line […] third line"), [])

    def test_misquotation_and_bad_refs_are_caught(self):
        self.assertTrue(self.problems("indexia", "20260905T014545161Z", "Thought rests in knowledge."))
        self.assertTrue(self.problems("misc", "a.md", "third line … first line"))
        self.assertTrue(self.problems("misc", "a.md", "…"))
        self.assertTrue(self.problems("misc", "nope.md", "first line"))
        self.assertTrue(self.problems("reading", "later.md", "unread"))

    def test_a_book_summary_is_not_the_book(self):
        self.assertTrue(self.problems("reading", "b.md", "A novel about a whale."))
        problems, unchecked = render.verify(self.one("reading", "b.md", "Call me Ishmael."), MATERIAL)
        self.assertEqual((problems, len(unchecked)), ([], 1))


class TestOlderNotes(unittest.TestCase):
    """Searching past the snapshot, with no database up."""

    class DB:
        rows = [
            {"id": "20260101T000000001Z", "title": "a", "body": "A", "embedding": [1, 0]},
            {"id": "20260101T000000002Z", "title": "b", "body": "B", "embedding": [0, 1]},
            {"id": "20260101T000000003Z", "title": "c", "body": "C", "embedding": [1, 1]},
            {"id": "20260101T000000004Z", "title": "d", "body": "D", "embedding": None}]

        def query(self, sql, params=None):
            return {"result": [dict(r) for r in self.rows]}

    def ids(self, **kw):
        return [n["title"] for n in corpus.nearest(self.DB(), **kw)]

    def test_nearest_ranks_and_leaves_out_the_seed(self):
        self.assertEqual(self.ids(like=["20260101T000000001Z"]), ["c", "b"])
        self.assertEqual(self.ids(vectors=[[0, 2]], limit=2), ["b", "c"])

    def test_several_seeds_want_what_belongs_with_all(self):
        self.assertEqual(self.ids(like=["20260101T000000001Z", "20260101T000000002Z"]), ["c"])

    def test_unembedded_or_unknown_seed_is_named(self):
        for bad in ("20260101T000000004Z", "nope"):
            with self.assertRaises(KeyError) as cm:
                self.ids(like=[bad])
            self.assertIn(bad, str(cm.exception))

    def test_an_older_note_is_checked_against_the_graph(self):
        import importlib.util
        from unittest import mock
        path = os.path.join(config.ROOT, "scripts", "prompts.py")
        spec = importlib.util.spec_from_file_location("_prompts_under_test", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        prompts = lambda text: render.validate([{"title": "t", "passages": [       # noqa: E731
            {"source": "indexia", "ref": "20260101T000000001Z", "from": "x", "text": text}]}])
        with mock.patch.object(mod.corpus, "connect", self.DB):
            for text, wrong in (("A", 0), ("Z", 1)):
                p = prompts(text)
                self.assertEqual(
                    len(render.verify(p, mod.with_older_notes(p, MATERIAL))[0]), wrong)
        def down():
            raise SystemExit("down")
        with mock.patch.object(mod.corpus, "connect", down), \
                mock.patch("sys.stderr"):
            p = prompts("A")
            self.assertEqual(len(render.verify(p, mod.with_older_notes(p, MATERIAL))[0]), 1)


class TestBrief(unittest.TestCase):
    """The handoff: every place is offered, and the brief carries the passages."""

    def setUp(self):
        import importlib.util
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "scripts", "write.py")
        spec = importlib.util.spec_from_file_location("_write_under_test", path)
        self.write = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.write)

    def test_seed_text_carries_the_passages(self):
        text = self.write.seed_text(render.validate(PROMPTS)[1])
        for bit in ("> first line", "triggered by silence", "`2609.00001v1`", "What do you say to these?"):
            self.assertIn(bit, text)

    def test_a_run_from_before_still_opens(self):
        text = self.write.seed_text({"n": 1, "title": "t", "ask": "Old ask.",
                                     "sources": [{"source": "misc", "ref": "a.md"}]})
        self.assertIn("Old ask.", text)

    def test_the_ui_offers_every_place(self):
        from unittest import mock
        from eliciterlib import webui
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "prompts.json"), "w", encoding="utf-8") as fh:
                json.dump({"prompts": render.validate(PROMPTS)}, fh)
            with mock.patch.object(config, "out_dir", lambda *_: d):
                b = webui.brief_for(2)
        self.assertEqual(set(b["commands"]), set(self.write.PLACES))
        self.assertTrue(b["commands"]["perceptua"].endswith("scripts/write.sh 2 perceptua"))


class TestTweetRunDecisions(unittest.TestCase):
    """The same `Run`, holding tweet drafts: its own statuses, its own decision fields."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, "tweets.json")
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"drafts": [{"n": 1, "title": "A", "text": "x"}]}, fh)

    def test_posted_with_fields_then_reopened(self):
        r = run.tweet_run(self.path)
        with self.assertRaises(ValueError):
            r.mark(1, "written")                  # a prompt status, not a tweet one
        r.mark(1, "posted", extra={"posted_text": "x", "posted_file": "f.md"})
        r.save()
        c = run.tweet_run(self.path).find(1)
        self.assertEqual((run.status_of(c, run.TWEET_STATUSES), c["posted_text"]),
                         ("posted", "x"))
        r = run.tweet_run(self.path)
        r.mark(1, "open")
        r.save()
        c = run.tweet_run(self.path).find(1)
        self.assertFalse({"status", "posted_text", "posted_file"} & set(c))

    def test_unknown_decision_field_is_refused(self):
        with self.assertRaises(ValueError):
            run.tweet_run(self.path).mark(1, "posted", extra={"title": "rewritten"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
