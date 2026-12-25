"""The disc unpacked and repacked with no edits equals the dump byte for byte; skipped without rom/."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_identity_build():
    if not any((ROOT / "rom").glob("*.bin")):
        pytest.skip("no dump in rom/")
    run = subprocess.run([sys.executable, "-X", "utf8", "tools/build.py", "--identity"], cwd=ROOT,
                         stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf8")
    assert run.returncode == 0, run.stdout + run.stderr
    assert "byte-identical to the dump" in run.stdout, run.stdout
