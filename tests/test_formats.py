"""The format tools read the original files and write them back; skipped on a clone without the unpacked disc."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("tool", ["msb", "lzss"])
def test_roundtrip(tool):
    if not (ROOT / "work/disc/tree/DATA").exists():
        pytest.skip("no unpacked disc in work/disc/tree")
    run = subprocess.run([sys.executable, "-X", "utf8", f"tools/{tool}.py", "--check"], cwd=ROOT,
                         capture_output=True, text=True, encoding="utf8")
    assert run.returncode == 0, run.stdout + run.stderr
