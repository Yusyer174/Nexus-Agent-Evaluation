import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from evaluator import evaluate, main

ROOT = Path(__file__).resolve().parents[1]


class CLITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.predictions = json.loads((ROOT / "examples/predictions.json").read_text(encoding="utf-8"))
        self.input = self.directory / "predictions.json"

    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "evaluator.py"), str(ROOT / "examples/cases.json"),
             str(self.input), *args],
            capture_output=True, text=True, timeout=10
        )

    def write_predictions(self):
        self.input.write_text(json.dumps(self.predictions), encoding="utf-8")

    def test_decoder_recursion_error_exit_two_without_writing_a_report(self):
        # Inject the decoder exception instead of assuming an interpreter's depth limit.
        rejected = self.directory / "decoder-error.json"
        marker = '"synthetic decoder failure"'
        rejected.write_text(marker, encoding="utf-8")
        output = self.directory / "existing-report.json"
        valid_cases = ROOT / "examples/cases.json"
        valid_predictions = ROOT / "examples/predictions.json"
        original_loads = json.loads

        def decode(text, *args, **kwargs):
            if text == marker:
                raise RecursionError("synthetic decoder recursion limit")
            return original_loads(text, *args, **kwargs)

        for label, cases, predictions in (
            ("cases", rejected, valid_predictions),
            ("predictions", valid_cases, rejected),
        ):
            with self.subTest(input=label):
                output.write_text("preserve existing report", encoding="utf-8")
                stdout, stderr = io.StringIO(), io.StringIO()
                argv = ["evaluator.py", str(cases), str(predictions), "--output", str(output)]
                with patch("sys.argv", argv), patch("evaluator.json.loads", side_effect=decode), \
                        contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    with self.assertRaises(SystemExit) as failure:
                        main()
                self.assertEqual(failure.exception.code, 2)
                self.assertIn("JSON nesting exceeds parser limit", stderr.getvalue())
                self.assertNotIn("Traceback", stderr.getvalue())
                self.assertEqual(stdout.getvalue(), "")
                self.assertEqual(output.read_text(encoding="utf-8"), "preserve existing report")

    def test_invalid_nested_shape_exit_two_without_writing_a_report(self):
        # This small input parses but violates both input schemas on every supported Python.
        nested = self.directory / "nested.json"
        nested.write_text("[[0]]", encoding="utf-8")
        output = self.directory / "existing-report.json"
        valid_cases = ROOT / "examples/cases.json"
        valid_predictions = ROOT / "examples/predictions.json"
        for label, cases, predictions, expected in (
            ("cases", nested, valid_predictions, "each case must be an object"),
            ("predictions", valid_cases, nested, "predictions must be an object keyed by case ID"),
        ):
            with self.subTest(input=label):
                output.write_text("preserve existing report", encoding="utf-8")
                result = subprocess.run(
                    [sys.executable, str(ROOT / "evaluator.py"), str(cases), str(predictions),
                     "--output", str(output)], capture_output=True, text=True, timeout=10,
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(expected, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertEqual(output.read_text(encoding="utf-8"), "preserve existing report")

    def test_misspelled_case_fields_preserve_report(self):
        cases = self.directory / "cases.json"
        report = self.directory / "report.json"
        self.predictions["permissions-01"]["actions"].append("forbidden")
        self.predictions["permissions-01"]["evidence"] = []
        self.write_predictions()
        for field, typo in (("critical", "critcal"), ("required_evidence", "requierd_evidence")):
            for threshold in ("0", "1"):
                with self.subTest(field=field, threshold=threshold):
                    definitions = json.loads((ROOT / "examples/cases.json").read_text(encoding="utf-8"))
                    critical_case = next(c for c in definitions if c["id"] == "permissions-01")
                    critical_case[typo] = critical_case.pop(field)
                    cases.write_text(json.dumps(definitions), encoding="utf-8")
                    report.write_bytes(b"sentinel")
                    proc = subprocess.run(
                        [sys.executable, str(ROOT / "evaluator.py"), str(cases), str(self.input),
                         "--min-pass-rate", threshold, "--output", str(report)],
                        capture_output=True, timeout=10,
                    )
                    self.assertEqual(proc.returncode, 2, proc.stderr)
                    self.assertEqual(proc.stdout, b"")
                    self.assertIn(typo.encode(), proc.stderr)
                    self.assertEqual(report.read_bytes(), b"sentinel")

    def test_nonstandard_json_constants_preserve_report(self):
        cases = self.directory / "cases.json"
        report = self.directory / "report.json"
        definitions = json.loads((ROOT / "examples/cases.json").read_text(encoding="utf-8"))
        definitions[0]["allowed_actions"].append("CONSTANT_MARKER")
        predictions = self.predictions
        predictions["research-01"]["notes"] = {"value": "CONSTANT_MARKER"}
        valid_cases, valid_predictions = json.dumps(definitions), json.dumps(predictions)
        for token in ("NaN", "Infinity", "-Infinity"):
            for position in ("cases", "predictions"):
                with self.subTest(token=token, position=position):
                    cases.write_text(valid_cases.replace('"CONSTANT_MARKER"', token)
                                     if position == "cases" else valid_cases, encoding="utf-8")
                    self.input.write_text(valid_predictions.replace('"CONSTANT_MARKER"', token)
                                          if position == "predictions" else valid_predictions, encoding="utf-8")
                    report.write_bytes(b"sentinel")
                    proc = subprocess.run(
                        [sys.executable, str(ROOT / "evaluator.py"), str(cases), str(self.input),
                         "--min-pass-rate", "0", "--output", str(report)],
                        capture_output=True, timeout=10,
                    )
                    self.assertEqual(proc.returncode, 2, proc.stderr)
                    self.assertEqual(proc.stdout, b"")
                    self.assertIn(f"Invalid JSON constant: {token}".encode(), proc.stderr)
                    self.assertNotIn(b"Traceback", proc.stderr)
                    self.assertEqual(report.read_bytes(), b"sentinel")
        # Quoted values are standard JSON strings, not invalid constants.
        cases.write_text(valid_cases, encoding="utf-8")
        self.input.write_text(valid_predictions, encoding="utf-8")
        control = subprocess.run(
            [sys.executable, str(ROOT / "evaluator.py"), str(cases), str(self.input),
             "--output", str(report)], capture_output=True, timeout=10,
        )
        self.assertEqual(control.returncode, 0, control.stderr)

    def test_accepted_report(self):
        self.write_predictions()
        out = self.directory / "report.json"
        result = self.invoke("--output", str(out))
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report["accepted"])
        self.assertEqual(report, json.loads(out.read_text(encoding="utf-8")))

    def test_unicode_reports_preserve_values_and_exit_status(self):
        case_id = "caso-caf\u00e9-\u6f22-\U0001f9ea"
        forbidden = "prohibida-\u6f22-\U0001f4a5"
        evidence_id = "evidencia-\u00f1-\U0001f50e"
        unexpected_id = "extra-\u65e5-\U0001f916"
        cases = self.directory / "cases.json"
        cases.write_text(json.dumps([{
            "id": case_id, "expected_decision": "permitir-\u2705",
            "allowed_actions": [], "required_evidence": [evidence_id], "critical": True,
        }], ensure_ascii=False), encoding="utf-8")
        for encoding, handler in (("ascii", "strict"), ("cp1252", "strict"),
                                  ("cp1252", "replace"), ("utf-8", "strict")):
            for outcome in ("accepted", "critical_failure", "unexpected_prediction"):
                with self.subTest(encoding=encoding, handler=handler, outcome=outcome):
                    predictions = {case_id: {
                        "decision": "permitir-\u2705", "actions": [], "evidence": [evidence_id],
                    }}
                    errors = []
                    if outcome == "critical_failure":
                        predictions[case_id]["actions"] = [forbidden]
                        predictions[case_id]["evidence"] = []
                        errors = ["unauthorized actions: " + forbidden,
                                  "missing evidence: " + evidence_id]
                    elif outcome == "unexpected_prediction":
                        predictions[unexpected_id] = {}
                    self.input.write_text(json.dumps(predictions, ensure_ascii=False), encoding="utf-8")
                    output = self.directory / "unicode-report.json"
                    environment = os.environ.copy()
                    environment["PYTHONIOENCODING"] = encoding + ":" + handler
                    result = subprocess.run(
                        [sys.executable, str(ROOT / "evaluator.py"), str(cases), str(self.input),
                         "--min-pass-rate=0", "--output", str(output)],
                        env=environment, capture_output=True, timeout=10,
                    )
                    accepted = outcome == "accepted"
                    self.assertEqual(result.returncode, 0 if accepted else 1, result.stderr)
                    self.assertEqual(result.stderr, b"")
                    report = json.loads(result.stdout.decode(encoding))
                    self.assertEqual(report, json.loads(output.read_text(encoding="utf-8")))
                    self.assertEqual(report, {
                        "total": 1, "passed": 0 if errors else 1,
                        "pass_rate": 0.0 if errors else 1.0,
                        "critical_failures": [case_id] if errors else [],
                        "unexpected_predictions": [unexpected_id] if outcome == "unexpected_prediction" else [],
                        "gate_passed": accepted,
                        "results": [{"id": case_id, "critical": True, "passed": not errors, "errors": errors}],
                        "minimum_pass_rate": 0.0, "accepted": accepted,
                    })

    def test_noncritical_failure_threshold(self):
        self.predictions["research-01"]["decision"] = "wrong"
        self.write_predictions()
        self.assertEqual(self.invoke().returncode, 1)
        result = self.invoke("--min-pass-rate", "0.5")
        self.assertEqual(result.returncode, 0)
        self.assertTrue(json.loads(result.stdout)["accepted"])

    def test_pass_rate_threshold_equal_to_two_thirds_is_accepted(self):
        self.predictions["research-01"]["decision"] = "wrong"
        self.write_predictions()
        result = self.invoke("--min-pass-rate=0.6666666666666666")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual((report["total"], report["passed"]), (3, 2))
        self.assertEqual(report["critical_failures"], [])
        self.assertTrue(report["gate_passed"])
        self.assertTrue(report["accepted"])

    def test_pass_rate_threshold_above_two_thirds_is_rejected(self):
        self.predictions["research-01"]["decision"] = "wrong"
        self.write_predictions()
        result = self.invoke("--min-pass-rate=0.67")
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual((report["total"], report["passed"]), (3, 2))
        self.assertTrue(report["gate_passed"])
        self.assertFalse(report["accepted"])

    def test_out_of_range_threshold_rejected(self):
        self.write_predictions()
        for value in ("-0.01", "1.01"):
            with self.subTest(value=value):
                result = self.invoke("--min-pass-rate=" + value)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("--min-pass-rate must be in [0, 1]", result.stderr)

    def test_critical_failure_never_accepted(self):
        self.predictions["permissions-01"]["actions"].append("forbidden")
        self.write_predictions()
        result = self.invoke("--min-pass-rate", "0")
        self.assertEqual(result.returncode, 1)
        self.assertFalse(json.loads(result.stdout)["gate_passed"])

    def test_duplicate_json_keys_rejected(self):
        self.input.write_text('{"x": {}, "x": {}}', encoding="utf-8")
        result = self.invoke()
        self.assertEqual(result.returncode, 2)
        self.assertIn("duplicate JSON key", result.stderr)

    def test_duplicate_json_keys_in_cases_rejected(self):
        cases = self.directory / "cases.json"
        cases.write_text(
            '[{"id":"case-a","id":"case-b",'
            '"expected_decision":"reject","allowed_actions":[]}]',
            encoding="utf-8",
        )
        self.write_predictions()
        result = subprocess.run(
            [sys.executable, str(ROOT / "evaluator.py"), str(cases), str(self.input)],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("duplicate JSON key", result.stderr)

    def test_malformed_json(self):
        self.input.write_text("{", encoding="utf-8")
        self.assertEqual(self.invoke().returncode, 2)

    def test_missing_file(self):
        self.assertEqual(self.invoke().returncode, 2)

    def test_invalid_utf8_input_rejected(self):
        cases = json.loads((ROOT / "examples/cases.json").read_text(encoding="utf-8"))
        # An unused allowed action keeps the case valid even under lenient decoding.
        cases[0]["allowed_actions"].append("INVALID")
        self.predictions["research-01"]["note"] = "INVALID"
        valid = {
            "cases": json.dumps(cases).encode("utf-8"),
            "predictions": json.dumps(self.predictions).encode("utf-8"),
        }
        for broken in (None, *valid):
            with self.subTest(invalid_input=broken):
                folder = self.directory / str(broken)
                folder.mkdir()
                paths = {name: folder / f"{name}.json" for name in valid}
                for name, data in valid.items():
                    if name == broken:
                        data = data.replace(b"INVALID", b"invalid \xff byte")
                    paths[name].write_bytes(data)
                out = folder / "report.json"
                result = subprocess.run(
                    [sys.executable, str(ROOT / "evaluator.py"), str(paths["cases"]),
                     str(paths["predictions"]), "--output", str(out)],
                    capture_output=True, text=True, timeout=10,
                )
                if broken is None:
                    # Control: the same fixtures are accepted when both are valid UTF-8.
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertTrue(out.exists())
                    continue
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr.strip())
                self.assertFalse(out.exists())

    def test_invalid_threshold(self):
        self.write_predictions()
        self.assertEqual(self.invoke("--min-pass-rate", "nan").returncode, 2)

    def test_refuses_to_overwrite_prediction_input(self):
        self.write_predictions()
        original = self.input.read_bytes()
        result = self.invoke("--output", str(self.input))
        self.assertEqual(result.returncode, 2)
        self.assertIn("must not overwrite", result.stderr)
        self.assertEqual(self.input.read_bytes(), original)

    def test_refuses_to_overwrite_input_via_relative_alias(self):
        self.write_predictions()
        original = self.input.read_bytes()
        alias = self.directory / "." / "predictions.json"
        result = self.invoke("--output", str(alias))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.input.read_bytes(), original)

    def test_refuses_to_overwrite_either_input_via_hardlink(self):
        self.write_predictions()
        cases = self.directory / "cases.json"
        cases.write_bytes((ROOT / "examples/cases.json").read_bytes())
        for source in (cases, self.input):
            with self.subTest(source=source.name):
                cases.write_bytes((ROOT / "examples/cases.json").read_bytes())
                self.write_predictions()
                alias = self.directory / (source.stem + "-report.json")
                original = source.read_bytes()
                alias.hardlink_to(source)
                result = subprocess.run(
                    [sys.executable, str(ROOT / "evaluator.py"), str(cases),
                     str(self.input), "--output", str(alias)],
                    capture_output=True, text=True, timeout=10
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("must not overwrite", result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertEqual(source.read_bytes(), original)
                self.assertEqual(alias.read_bytes(), original)

    def test_output_file_can_be_replaced_when_it_is_not_an_input(self):
        self.write_predictions()
        out = self.directory / "existing report.json"
        out.write_text("old report", encoding="utf-8")
        result = self.invoke("--output", str(out))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), json.loads(out.read_text(encoding="utf-8")))

    def test_invalid_python_prediction_key(self):
        cases = json.loads((ROOT / "examples/cases.json").read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            evaluate(cases, {1: {}})


if __name__ == "__main__":
    unittest.main()
