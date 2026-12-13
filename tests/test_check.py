import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from dqtool import check
from dqtool.checks import has_findings


class CheckTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.csv = Path(temp.name) / "data.csv"

    def audit(self, content, **kwargs):
        self.csv.write_text(content, encoding="utf-8")
        return check(self.csv, **kwargs)

    def test_exact_duplicates_and_keys_have_separate_groups(self):
        report = self.audit("id,n\n001,x\n1,x\n001,y\n001,x\n1,x\n001,x\n", key="id")
        self.assertEqual(report["duplicate_rows"], [[1, 4, 6], [2, 5]])
        self.assertEqual(report["duplicate_keys"], [[1, 3, 4, 6], [2, 5]])
        self.assertTrue(has_findings(report))

    def test_duplicate_rows_work_without_key(self):
        report = self.audit("id\n004\n004\n")
        self.assertEqual(report["duplicate_rows"], [[1, 2]])
        self.assertEqual(report["duplicate_keys"], [])
        self.assertTrue(has_findings(report))

    def test_blanks_are_missing_and_skip_other_checks(self):
        report = self.audit("id,n\n, \n,1\n  ,2\n", key="id", types={"n": "integer"})
        key, value = report["columns"]
        self.assertEqual(key["missing"], [1, 2, 3])
        self.assertEqual(value["missing"], [1])
        self.assertEqual(value["invalid"], [])
        self.assertEqual(report["duplicate_keys"], [])
        self.assertTrue(has_findings(report))

    def test_record_numbers_count_multiline_values_once(self):
        report = self.audit('\ufeffid,note\n001,"one,\ntwo"\n002,\n')
        self.assertEqual(report["rows"], 2)
        self.assertEqual(report["columns"][1]["missing"], [2])

    def test_types(self):
        cases = {
            "date": (
                ["2024-02-29"],
                ["2023-02-29", "20240101", "2024-W01-1", "2020-1-1"],
            ),
            "integer": (["+001", "-2", "0"], ["1.0", "1_0", "2 ", "٢"]),
            "decimal": (
                ["0", "-1.90", "+1.2"],
                ["NaN", "inf", "1e9", "2.", ".5", " 3"],
            ),
            "email": (
                ["alex+demo@example.org"],
                ["a@b", "two words@a.co", "a@@b.net", "x@b..c"],
            ),
            "boolean": (["TRUE", "False", "0", "1"], ["yes", "2", "true "]),
        }
        for kind, (valid, invalid) in cases.items():
            with self.subTest(kind=kind):
                report = self.audit(
                    "value\n" + "\n".join(valid + invalid), types={"value": kind}
                )
                self.assertEqual(
                    report["columns"][0]["invalid"],
                    list(range(len(valid) + 1, len(valid + invalid) + 1)),
                )
                self.assertTrue(has_findings(report))

    def test_check_json_excludes_values(self):
        report = self.audit(
            "id,mail\nSECRET,PRIVATE\nSECRET,PRIVATE\n",
            key="id",
            types={"mail": "email"},
        )
        self.assertNotIn("SECRET", json.dumps(report))
        self.assertNotIn("PRIVATE", json.dumps(report))

    def test_header_only_is_a_finding(self):
        report = self.audit("id,name\n")
        self.assertEqual(report["rows"], 0)
        self.assertTrue(has_findings(report))

    def test_valid_export(self):
        report = self.audit("id,n\n001,0\n1,+1\n", key="id", types={"n": "integer"})
        self.assertFalse(has_findings(report))

    def test_invalid_structure(self):
        for data in ("", " ,n\n", "a,a\n", "a,b\n1", "a\n1,2", 'a\n"open', "id\n\n"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.audit(data)
