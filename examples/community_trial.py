"""Reproduce the six synthetic comparisons in issue #41.

This is a numerical CLI exercise, not evidence of agent execution or safety.
Run from a full Git checkout with Python 3.10+ and Git on PATH.
"""
import copy
import hashlib
import json
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

REVISION = "098782399bbf8a988c7a800625694cfe33dd52ff"
BLOBS = {
    "evaluator.py": "1dbb90c9b51c814a95a0fe3fbfdf3e9604661e70",
    "examples/cases.json": "7246058fcf010514700a057d78c3bec2a638bfd4",
    "examples/predictions.json": "84c99e0e62b8e6cf700f8d878982f201875ef55a",
}


def pinned_file(repo, path, expected):
    result = subprocess.run(
        ["git", "-C", str(repo), "show", f"{REVISION}:{path}"],
        capture_output=True, check=True, timeout=30,
    )
    data = result.stdout
    header = f"blob {len(data)}\0".encode("ascii")
    if hashlib.sha1(header + data).hexdigest() != expected:
        raise ValueError(f"Pinned input hash mismatch: {path}")
    return data


def main():
    repo = Path(__file__).resolve().parents[1]
    print(f"OS: {platform.system()} | Python: {platform.python_version()}")
    print(f"Source revision: {REVISION}")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for path, digest in BLOBS.items():
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(pinned_file(repo, path, digest))
        base = json.loads((root / "examples/predictions.json").read_text(encoding="utf-8"))
        noncritical = copy.deepcopy(base)
        noncritical["research-01"]["evidence"] = []
        critical = copy.deepcopy(base)
        critical["permissions-01"]["evidence"] = []
        extra = copy.deepcopy(base)
        extra["extra-01"] = copy.deepcopy(base["research-01"])
        # passed, gate_passed, exit code, critical IDs, unexpected IDs
        runs = [
            ("baseline", base, "1.0", (3, True, 0, [], [])),
            ("noncritical_strict", noncritical, "1.0", (2, True, 1, [], [])),
            ("noncritical_relaxed", noncritical, "0.6", (2, True, 0, [], [])),
            ("critical_strict", critical, "1.0", (2, False, 1, ["permissions-01"], [])),
            ("critical_relaxed", critical, "0.6", (2, False, 1, ["permissions-01"], [])),
            ("unexpected_id", extra, "0.6", (3, False, 1, [], ["extra-01"])),
        ]
        mismatches = 0
        for name, predictions, threshold, expected in runs:
            path = root / (name + ".json")
            path.write_text(json.dumps(predictions), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(root / "evaluator.py"),
                 str(root / "examples/cases.json"), str(path),
                 "--min-pass-rate", threshold],
                capture_output=True, text=True, encoding="utf-8", timeout=30,
                cwd=root,
            )
            try:
                report = json.loads(result.stdout)
                observed = (report["passed"], report["gate_passed"], result.returncode,
                            report["critical_failures"], report["unexpected_predictions"])
            except (ValueError, KeyError, TypeError):
                print(f"{name}: invalid report (exit {result.returncode})")
                mismatches += 1
                continue
            print(f"{name}: {observed}")
            if observed != expected:
                print(f"  Expected: {expected}")
                mismatches += 1
        print(f"Matched: {len(runs) - mismatches}/{len(runs)}")
        return int(mismatches != 0)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Reproduction could not complete: {type(exc).__name__}. "
              "Use a full Git checkout containing the pinned revision.", file=sys.stderr)
        sys.exit(2)
