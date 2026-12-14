import csv
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARSER = ROOT / "build" / "dataclean-parser.exe"


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        (self.folder / "input.csv").write_text(
            'id,amount,note\r\nA,120,"hello, world"\r\n,250,missing\r\nB,150,"multi\nline"\r\nC,nope,ok\r\n',
            encoding="utf-8", newline="")
        self.script = self.folder / "clean.dc"
        self.script.write_text(
            'LOAD "input.csv";\nREMOVE NULLS IN id;\nFILTER WHERE amount >= 100;\n'
            'RENAME id TO customer;\nEXPORT TO "out.csv" REJECTS TO "rejected.csv";\n', encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def run_script(self, script=None):
        return subprocess.run(["python", str(ROOT / "dataclean.py"), str(script or self.script)],
                              cwd=self.folder, capture_output=True, text=True)

    def test_filter_remove_null_rename_and_csv_quote(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        with (self.folder / "out.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(rows, [{"customer": "A", "amount": "120", "note": "hello, world"},
                                {"customer": "B", "amount": "150", "note": "multi\nline"}])
        with (self.folder / "rejected.csv").open(encoding="utf-8", newline="") as stream:
            rejected = list(csv.DictReader(stream))
        self.assertEqual(rejected[0]["_cleanql_source_row"], "2")
        self.assertEqual(rejected[0]["_cleanql_column"], "id")
        self.assertEqual(rejected[0]["_cleanql_expected_type"], "NON_NULL")
        self.assertEqual(rejected[0]["_cleanql_reason"], "missing value")

    def test_null_markers_and_quoted_headers(self):
        (self.folder / "input.csv").write_text(
            'Account ID,Net Amount\nA,NA\nB,9\nC,10\nD,12\nE,inf\n', encoding="utf-8")
        self.script.write_text(
            'LOAD "input.csv";\nREMOVE NULLS IN "Account ID";\n'
            'FILTER WHERE "Net Amount" >= 10;\n'
            'EXPORT TO "out.csv" REJECTS TO "rejected.csv";\n', encoding="utf-8")
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        with (self.folder / "out.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.reader(stream))
        self.assertEqual(rows, [["Account ID", "Net Amount"], ["C", "10"], ["D", "12"]])
        with (self.folder / "rejected.csv").open(encoding="utf-8", newline="") as stream:
            self.assertEqual(list(csv.DictReader(stream)), [])

    def test_escaped_string(self):
        self.script.write_text(
            'LOAD "input.csv";\nRENAME id TO "line\\nkey";\nEXPORT TO "out.csv";\n',
            encoding="utf-8")
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        with (self.folder / "out.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.reader(stream))
        self.assertEqual(rows[0][0], "line\nkey")

    def test_latin1_csv(self):
        (self.folder / "input.csv").write_bytes(
            'id,amount,note\nA,120,caf\xe9\n'.encode("latin-1"))
        self.script.write_text(
            'LOAD "input.csv";\nFILTER WHERE amount >= 100;\nEXPORT TO "out.csv";\n',
            encoding="utf-8")
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        with (self.folder / "out.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.reader(stream))
        self.assertEqual(rows, [["id", "amount", "note"], ["A", "120", "caf\u00e9"]])

    def test_validate_integer_and_decimal(self):
        (self.folder / "input.csv").write_text(
            "id,quantity,price\nA,10,2.5\nB,-3,1e2\nC,4.0,9\nD,1-2,0.75\n"
            "E,,NA\nF,7,inf\n", encoding="utf-8")
        self.script.write_text(
            'LOAD "input.csv";\nVALIDATE quantity AS INTEGER;\n'
            'VALIDATE price AS DECIMAL;\nREMOVE NULLS IN quantity;\n'
            'EXPORT TO "out.csv" REJECTS TO "rejected.csv";\n', encoding="utf-8")
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Quarantined 2 rows with invalid integer values", result.stdout)
        self.assertIn("Quarantined 1 rows with invalid decimal values", result.stdout)
        with (self.folder / "out.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.reader(stream))
        self.assertEqual(rows, [["id", "quantity", "price"], ["A", "10", "2.5"],
                                ["B", "-3", "1e2"]])
        with (self.folder / "rejected.csv").open(encoding="utf-8", newline="") as stream:
            rejected = list(csv.DictReader(stream))
        self.assertEqual([row["_cleanql_source_row"] for row in rejected], ["3", "4", "5", "6"])
        self.assertEqual([row["_cleanql_expected_type"] for row in rejected],
                         ["INTEGER", "INTEGER", "NON_NULL", "DECIMAL"])
        self.assertEqual(rejected[0]["_cleanql_value"], "4.0")
        self.assertEqual(rejected[1]["_cleanql_value"], "1-2")
        self.assertEqual(rejected[2]["_cleanql_reason"], "missing value")
        self.assertEqual(rejected[3]["_cleanql_value"], "inf")

    def test_rejects_file_required_for_data_quality_rules(self):
        self.script.write_text(
            'LOAD "input.csv";\nREMOVE NULLS IN id;\nEXPORT TO "out.csv";\n', encoding="utf-8")
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("require REJECTS TO", result.stderr)
        self.assertFalse((self.folder / "out.csv").exists())

    def test_rejects_path_must_be_distinct(self):
        self.script.write_text(
            'LOAD "input.csv";\nVALIDATE amount AS DECIMAL;\n'
            'EXPORT TO "out.csv" REJECTS TO "input.csv";\n', encoding="utf-8")
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("paths must be different", result.stderr)
        self.assertFalse((self.folder / "out.csv").exists())

    def test_reject_metadata_names_do_not_collide_with_input_columns(self):
        (self.folder / "input.csv").write_text(
            "_cleanql_source_row,id\nsource,\n", encoding="utf-8")
        self.script.write_text(
            'LOAD "input.csv";\nREMOVE NULLS IN id;\n'
            'EXPORT TO "out.csv" REJECTS TO "rejected.csv";\n', encoding="utf-8")
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        with (self.folder / "rejected.csv").open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            row = next(reader)
        self.assertIn("__cleanql_source_row", row)
        self.assertEqual(row["_cleanql_source_row"], "source")

    def test_syntax_error(self):
        self.script.write_text('LOAD 4;\n', encoding="utf-8")
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Syntax error", result.stderr)
        self.assertFalse((self.folder / "out.csv").exists())

    def test_missing_column(self):
        self.script.write_text('LOAD "input.csv";\nFILTER WHERE price > 1;\nEXPORT TO "out.csv";\n', encoding="utf-8")
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("price", result.stderr)
        self.assertFalse((self.folder / "out.csv").exists())

    def test_filter_rejects_non_finite_threshold(self):
        huge_number = "9" * 400
        self.script.write_text(
            f'LOAD "input.csv";\nFILTER WHERE amount > {huge_number};\nEXPORT TO "out.csv";\n',
            encoding="utf-8")
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("finite number", result.stderr)
        self.assertFalse((self.folder / "out.csv").exists())

    def test_source_output_collision(self):
        self.script.write_text('LOAD "input.csv";\nEXPORT TO "input.csv";\n', encoding="utf-8")
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("different", result.stderr)

    def test_bad_row_shape(self):
        (self.folder / "input.csv").write_text("id,amount\nA\n", encoding="utf-8")
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("field count", result.stderr)

    def test_late_bad_row_keeps_previous_outputs(self):
        (self.folder / "input.csv").write_text("id,amount\nA,10\nB\n", encoding="utf-8")
        (self.folder / "out.csv").write_text("previous clean output\n", encoding="utf-8")
        (self.folder / "rejected.csv").write_text("previous reject output\n", encoding="utf-8")
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("field count", result.stderr)
        self.assertEqual((self.folder / "out.csv").read_text(encoding="utf-8"),
                         "previous clean output\n")
        self.assertEqual((self.folder / "rejected.csv").read_text(encoding="utf-8"),
                         "previous reject output\n")
        self.assertFalse(list(self.folder.glob("out-*.tmp")))
        self.assertFalse(list(self.folder.glob("rejected-*.tmp")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
