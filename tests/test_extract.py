"""Extraction roundtrip and coverage tests for tbl/jp.tbl, script/macro/*.json and script/slps/*.json."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tbl


def test_tbl_codec_roundtrip():
    t = tbl.Table.load(ROOT / "tbl/jp.tbl")
    samples = [
        b"\x01\x0e\x83\x86\x83\x45\x83\x4c\x01\x0f\x0a\x20\x09\x82\xa0\x02\x1c\x00\x04\x00",
        b"\xcf\xbc\xdd\x00",  # half-width kana used in MEGA13A2
        b"HP %3d/%3d\x0a\x00",
        b"\x01\x0a\x83\x71\x81\x5b\x83\x8a\x83\x93\x83\x4f\x01\x0f\x00",  # color 0x0A in BTL01_1
    ]
    for raw in samples:
        text, used = t.decode(raw, length=len(raw))
        assert used == len(raw)
        assert t.encode(text) == raw


def test_extract_roundtrip_and_coverage():
    if not (ROOT / "work/disc/tree/DATA").exists() or not (ROOT / "work/disc/tree/SLPS_009.25").exists():
        import pytest
        pytest.skip("no unpacked disc in work/disc/tree")
    r = subprocess.run(
        [sys.executable, "-X", "utf8", "tools/extract.py", "--check"],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf8",
    )
    assert r.returncode == 0, r.stdout + r.stderr
