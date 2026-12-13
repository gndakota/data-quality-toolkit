import csv
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from html import escape
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from dqtool import check, compare
from dqtool.__main__ import main
from dqtool.report import render_check, render_compare


class CliTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.source = self.folder / "data.csv"
        self.other = self.folder / "other.csv"
        self.html = self.folder / "results.html"
        self.json = self.folder / "results.json"
        self.source.write_text("id,n\n01,3\n", encoding="utf-8")

    def cli(self, expected, *args):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main(list(map(str, args)))
            except SystemExit as exc:
                code = exc.code
        self.assertEqual(code, expected, err.getvalue())
        if expected == 2:
            self.assertIn("error:", err.getvalue())
            self.assertEqual(out.getvalue(), "")
        else:
            self.assertEqual(err.getvalue(), "")
        return out.getvalue()

    def test_clean_json_and_html(self):
        out = self.cli(
            0, "check", self.source, "--type", "n=integer", "--html", self.html
        )
        self.assertEqual(json.loads(out), check(self.source, types={"n": "integer"}))
        html = self.html.read_text(encoding="utf-8")
        self.assertIn("Passed", html)
        self.assertNotIn(str(self.folder), html)
        self.assertNotIn("Repeated keys", html)

    def test_findings_saved_to_files(self):
        out = self.cli(
            1,
            "check",
            self.source,
            "--type",
            "n=date",
            "--html",
            self.html,
            "--json",
            self.json,
        )
        self.assertEqual(out, "")
        self.assertEqual(
            json.loads(self.json.read_text())["columns"][1]["invalid"], [1]
        )
        self.assertIn("Review needed", self.html.read_text(encoding="utf-8"))

    def test_invalid_options(self):
        for options in (
            ["--key", "absent"],
            ["--type", "absent=date"],
            ["--type", "id=fake"],
            ["--type", "id"],
            ["--type", "id="],
            ["--type", "=date"],
            ["--type", "id=date", "--type", "id=email"],
        ):
            with self.subTest(options=options):
                self.cli(2, "check", self.source, *options)

    def test_input_errors_leave_no_report(self):
        self.cli(2, "check", self.other, "--html", self.html)
        self.other.write_bytes(b"id\n\xff\n")
        self.cli(2, "check", self.other, "--html", self.html)
        self.assertFalse(self.html.exists())

    def test_output_must_be_distinct(self):
        before = self.source.read_bytes()
        self.cli(2, "check", self.source, "--html", self.source)
        self.cli(2, "check", self.source, "--html", self.html, "--json", self.html)
        self.cli(2, "check", self.source, "--html", self.html, "--json", self.source)
        self.assertEqual(self.source.read_bytes(), before)
        self.assertFalse(self.html.exists())

    def test_failed_staging_preserves_previous_report(self):
        self.html.write_text("previous")
        self.cli(
            2,
            "check",
            self.source,
            "--html",
            self.html,
            "--json",
            self.folder / "missing" / "out.json",
        )
        self.assertEqual(self.html.read_text(), "previous")
        self.assertEqual(set(self.folder.iterdir()), {self.html, self.source})

    def test_empty_export_html(self):
        self.source.write_text("id,n\n")
        self.cli(1, "check", self.source, "--html", self.html)
        self.assertIn("Empty export", self.html.read_text(encoding="utf-8"))

    def test_matching_exports(self):
        out = self.cli(
            0, "compare", self.source, self.source, "--key", "id", "--html", self.html
        )
        self.assertFalse(any(json.loads(out).values()))
        self.assertIn("Exports match", self.html.read_text(encoding="utf-8"))

    def test_escaped_labels_identifiers_and_files(self):
        key = '<img src=x onerror="x">'
        field = "<script>alert(1)</script>"
        identifier = "A&B</code><svg/onload='x'>"
        filename = "<unsafe>.csv"
        for path, value in [(self.source, "BEFORE"), (self.other, "AFTER")]:
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow([key, field])
                writer.writerow([identifier, value])
        audit = render_check(check(self.source, key), filename)
        diff = render_compare(
            compare(self.source, self.other, key), filename, "b.csv", key
        )
        for html in (audit, diff):
            for label in (key, field, filename):
                self.assertIn(escape(label), html)
            for unsafe in ("<script", "<img", "<svg", "<link", "BEFORE", "AFTER"):
                self.assertNotIn(unsafe, html)
            self.assertIn("<style>", html)
            self.assertIn("default-src 'none'", html)
        self.assertIn(escape(identifier), diff)
        self.assertNotIn(escape(identifier), audit)
