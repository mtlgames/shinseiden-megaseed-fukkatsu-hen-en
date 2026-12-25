"""The dump in rom/ is the one rom.sha1 lists; skipped on a clone without it."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import check_rom


def test_dump():
    if not any((ROOT / "rom").glob("*.bin")):
        pytest.skip("no dump in rom/")
    check_rom.check()
