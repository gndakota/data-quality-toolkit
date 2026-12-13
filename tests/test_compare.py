import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from dqtool import compare


class ExportTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.a, self.b = (Path(temp.name) / n for n in ("a.csv", "b.csv"))
        self.a.write_text('id,name\n001,"Doe, Jo"\n2,Ann\n', encoding="utf-8")

    def run_cli(self, content):
        self.b.write_text(content, encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-m", "dqtool", "compare", self.a, self.b, "--key", "id"],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_bom_quoted_fields_and_order(self):
        result = self.run_cli('\ufeffname,id\nAnn,2\n"Doe, Jo",001\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(any(json.loads(result.stdout).values()))

    def test_changes_and_leading_zeroes(self):
        result = self.run_cli("id,name\n1,Jo\n2,Ana\n")
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["only_left"], ["001"])
        self.assertEqual(report["only_right"], ["1"])
        self.assertEqual(report["changed"], {"2": ["name"]})

    def test_duplicate_keys_are_ambiguous(self):
        self.b.write_text("id,name\n2,A\n2,B\n", encoding="utf-8")
        report = compare(self.b, self.a, "id")
        self.assertEqual(report["duplicates_left"], {"2": 2})
        self.assertEqual(report["changed"], {})

    def test_invalid_inputs(self):
        for data in ("", "id,id", "id,other", "id,name\n ,Ann", "id,name\n1"):
            with self.subTest(data=data):
                result = self.run_cli(data)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)

    def test_duplicates_on_both_sides_and_one_sided_keys(self):
        self.a.write_text("id,n\nb,1\nb,2\na,1\na,2\n")
        self.b.write_text("id,n\nb,2\nb,3\nc,1\nc,2\nc,3\n")
        self.assertEqual(
            compare(self.a, self.b, "id"),
            {
                "only_left": ["a"],
                "only_right": ["c"],
                "duplicates_left": {"b": 2, "a": 2},
                "duplicates_right": {"b": 2, "c": 3},
                "changed": {},
            },
        )

    def test_multiple_changes_keep_exact_text_and_sort_fields(self):
        self.a.write_text("id,z,a\n01,x ,10.0\n")
        self.b.write_text("id,a,z\n01,10,x\n")
        self.assertEqual(compare(self.a, self.b, "id")["changed"], {"01": ["a", "z"]})

    def test_header_only_exports_are_equal(self):
        self.a.write_text("id,n\n")
        self.b.write_text("n,id\n")
        self.assertFalse(any(compare(self.a, self.b, "id").values()))
