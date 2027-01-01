"""The reading list: what `bookstore` accepts and refuses, and the order the tab shows.

Every test runs against a temp folder, never the real `books/`.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from eliciterlib import config                       # noqa: E402

config.bootstrap()

from eliciterlib import books, bookstore             # noqa: E402


class TestBookStore(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.root = self._d.name

    def tearDown(self):
        self._d.cleanup()

    def add(self, title, status="finished", started="2026-01-01", finished="", **kw):
        kw.setdefault("access", "owned")
        return bookstore.add(title, kw.pop("author", "W. Shakespeare"), status, started,
                             finished=finished, root=self.root, **kw)

    def test_everything_on_the_list_can_be_read(self):
        """Owned, or open on the web. Nothing else is an entry."""
        for bad in ("", "paywalled", "www.jstor.org/stable/1", "https://doi.org/10.2307/1",
                    "javascript:alert(1)", "https://x.org/a b"):
            with self.assertRaises(bookstore.BookStoreError, msg=bad):
                self.add("Two Dogmas", kind="essay", access=bad)
        self.assertEqual(os.listdir(self.root), [])
        self.add("Two Dogmas", kind="essay", access="https://example.org/two-dogmas.pdf")
        with self.assertRaises(bookstore.BookStoreError):
            bookstore.update("two-dogmas-w-shakespeare", access="", root=self.root)

    def test_an_entry_from_before_access_is_an_owned_book(self):
        with open(os.path.join(self.root, "old.md"), "w") as fh:
            fh.write("---\ntitle: Old\nauthor: A\nstatus: reading\nstarted: 2026-01-01\n---\nx\n")
        b = books.find("old", self.root)
        self.assertEqual((b["kind"], b["access"], b["holds"]), ("book", "owned", "summary"))
        bookstore.update("old", status="finished", finished="2026-02-01", root=self.root)

    def test_papers_resolve_by_arxiv_id_and_are_added_once(self):
        name, _ = self.add("On Goals", status="planned", started="", kind="paper",
                           access="https://arxiv.org/abs/2609.19448v1", holds="abstract",
                           summary="We study goals.", why="Takes up your question.")
        for ref in (name, "2609.19448", "2609.19448v2"):
            self.assertEqual(books.find(ref, self.root)["title"], "On Goals")
        with self.assertRaises(bookstore.BookStoreError):
            self.add("On Goals, revised", status="planned", started="", kind="paper",
                     access="https://arxiv.org/pdf/2609.19448v3")
        b = books.find(name, self.root)
        self.assertEqual((b["holds"], b["why"], b["started"]),
                         ("abstract", "Takes up your question.", ""))

    def test_mark_fills_in_the_dates(self):
        name, _ = self.add("Process", status="planned", started="2027-04-01")
        b = bookstore.mark(name, "reading", today="2027-01-02", root=self.root)
        self.assertEqual((b["status"], b["started"]), ("reading", "2027-01-02"))
        b = bookstore.mark(name, "finished", today="2027-01-09", root=self.root)
        self.assertEqual((b["started"], b["finished"]), ("2027-01-02", "2027-01-09"))
        b = bookstore.mark(name, "reading", today="2027-01-10", root=self.root)
        self.assertEqual((b["started"], b["finished"]), ("2027-01-02", ""))
        b = bookstore.mark(name, "finished", started="2026-12-25", finished="2027-01-05",
                           today="2027-01-10", root=self.root)       # dates given win
        self.assertEqual((b["started"], b["finished"]), ("2026-12-25", "2027-01-05"))
        b = bookstore.mark(name, "planned", started="", root=self.root)
        self.assertEqual((b["status"], b["started"], b["finished"]), ("planned", "", ""))
        with self.assertRaises(bookstore.BookStoreError):
            bookstore.mark(name, "finished", started="2027-01-05", finished="2027-01-01",
                           root=self.root)
        paper, _ = self.add("A Paper", status="planned", started="", kind="paper",
                            access="https://example.org/a")
        b = bookstore.mark(paper, "finished", today="2027-01-09", root=self.root)
        self.assertEqual((b["started"], b["finished"]), ("", "2027-01-09"))

    def test_round_trip(self):
        name, _ = self.add("Hamlet", started="2026-01-04", finished="2026-01-18",
                           summary="A prince delays.")
        self.assertEqual(name, "hamlet-w-shakespeare.md")
        b = books.find("hamlet-w-shakespeare", self.root)
        self.assertEqual((b["title"], b["author"], b["status"], b["started"], b["finished"],
                          b["summary"], b["demo"]),
                         ("Hamlet", "W. Shakespeare", "finished", "2026-01-04", "2026-01-18",
                          "A prince delays.", False))
        self.assertTrue(b["added"])

    def test_refuses_bad_input(self):
        bad = [dict(title=""), dict(title="X", status="skimmed"),
               dict(title="X", started=""), dict(title="X", started="Jan 4"),
               dict(title="X", started="2026-02-30"),
               dict(title="X", started="2026-03-01", finished="2026-02-01"),
               dict(title="X", status="reading", finished="2026-02-01"),
               dict(title="X\nY")]
        for kw in bad:
            with self.assertRaises(bookstore.BookStoreError, msg=kw):
                self.add(**kw)
        self.assertEqual(os.listdir(self.root), [])

    def test_future_start_and_no_end_date_are_fine(self):
        self.add("Julius Caesar", status="planned", started="2099-01-01")
        self.add("Twelfth Night", status="finished")           # end date unknown

    def test_duplicate_is_refused_not_clobbered(self):
        self.add("Hamlet", summary="first")
        with self.assertRaises(bookstore.BookStoreError):
            self.add("Hamlet", summary="second")
        self.assertEqual(books.find("hamlet-w-shakespeare", self.root)["summary"], "first")
        self.assertEqual(os.listdir(self.root), ["hamlet-w-shakespeare.md"])

    def test_update_keeps_the_name_and_unchanged_fields(self):
        self.add("Coriolanus", status="reading", started="2026-11-03", summary="Rome.")
        with self.assertRaises(bookstore.BookStoreError):     # reading + end date
            bookstore.update("coriolanus-w-shakespeare", finished="2026-11-20", root=self.root)
        b = bookstore.update("coriolanus-w-shakespeare.md", status="finished",
                             finished="2026-11-20", title="The Tragedy of Coriolanus",
                             root=self.root)
        self.assertEqual((b["status"], b["finished"], b["summary"], b["started"]),
                         ("finished", "2026-11-20", "Rome.", "2026-11-03"))
        self.assertEqual(os.listdir(self.root), ["coriolanus-w-shakespeare.md"])
        bookstore.update("coriolanus-w-shakespeare", finished="", status="reading",
                         root=self.root)
        self.assertEqual(books.find("coriolanus-w-shakespeare", self.root)["finished"], "")
        with self.assertRaises(KeyError):
            bookstore.update("nope", status="finished", root=self.root)

    def test_clear_demo_removes_only_samples(self):
        self.add("Hamlet", demo=True)
        self.add("Middlemarch", author="George Eliot")
        with open(os.path.join(self.root, "notes.txt"), "w") as fh:
            fh.write("mine")
        self.assertEqual(bookstore.clear_demo(self.root), ["hamlet-w-shakespeare.md"])
        self.assertEqual(sorted(os.listdir(self.root)),
                         ["middlemarch-george-eliot.md", "notes.txt"])

    def test_order_newest_read_first_open_books_lead(self):
        self.add("Old", started="2025-01-01", finished="2025-02-01")
        self.add("New", started="2026-03-01", finished="2026-04-01")
        self.add("Mid", status="abandoned", started="2025-06-01", finished="2025-07-01")
        self.add("NoEnd", status="finished", started="2026-02-01")     # orders by start
        self.add("Next", status="planned", started="2026-12-01")
        self.add("Now", status="reading", started="2026-11-01")
        self.assertEqual([b["title"] for b in books.load(self.root)],
                         ["Now", "Next", "New", "NoEnd", "Mid", "Old"])


class TestSweepChoices(unittest.TestCase):
    """`sweep.sh save` and `pass`, against temp state."""

    def test_save_and_pass(self):
        import argparse
        import contextlib
        import importlib.util
        import io
        from unittest import mock
        from eliciterlib import candidates, config, status
        spec = importlib.util.spec_from_file_location("_sweep", os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "sweep.py"))
        sweep = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sweep)
        rows = [{"id": f"2612.0000{i}v1", "title": f"Paper {i}", "abstract": "a b c",
                 "authors": ["A. B."], "url": f"http://arxiv.org/abs/2612.0000{i}v1"}
                for i in (1, 2, 3)]
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(config, "out_dir", lambda name: d), \
                mock.patch.object(config, "books_dir", lambda: d), \
                contextlib.redirect_stdout(io.StringIO()):
            candidates.write({"candidates": rows}, log=None)
            sweep.cmd_save(argparse.Namespace(id="2612.00001v1", why="Because."), None)
            [b] = books.load(d)
            self.assertEqual((b["access"], b["why"], b["holds"], b["status"]),
                             ("https://arxiv.org/abs/2612.00001v1", "Because.", "abstract", "planned"))
            with self.assertRaises(SystemExit):        # already there, and never composed
                sweep.cmd_save(argparse.Namespace(id="2612.00001v1", why="Again."), None)
            with self.assertRaises(SystemExit):
                sweep.cmd_save(argparse.Namespace(id="2612.99999", why="Invented."), None)
            sweep.cmd_pass(argparse.Namespace(ids=["2612.00002v1"]), None)
            self.assertTrue(status.Queue().seen("2612.00002v3"))
            # The next sweep offers neither again.
            with mock.patch("eliciterlib.arxiv.sweep", lambda **k: rows):
                left = candidates.fetch(log=None)["candidates"]
            self.assertEqual([c["id"] for c in left], ["2612.00003v1"])


if __name__ == "__main__":
    unittest.main()
