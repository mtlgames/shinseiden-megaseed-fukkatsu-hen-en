"""Release check: is any Japanese the game can show left in the built scripts or program?

    python -X utf8 tools/jp_left_check.py

Builds the changed files (build.edits) and runs the skill's jp_left.py on every script and on the program. A run of
Japanese that the build left unchanged is allowed only inside a text entry that is
  - a developers' debug string (script/slps/debug_*.json or a debug_* box, docs/decisions.md D10), or
  - translated: the build moved the English elsewhere, so these are the old bytes (tools/qa_check.py's text coverage
    proves each translated string draws in English).
Anything else, a run outside every entry included, fails. Scripts are rewritten whole, so any run in one fails.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build
from skill import SCRIPTS

TREE = ROOT / "work/disc/tree"
PROGRAM = "SLPS_009.25"


def japanese_runs(name, data, tmp):
    path = tmp / Path(name).name
    path.write_bytes(data)
    done = subprocess.run([sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "jp_left.py"), str(path), "--orig",
                           str(TREE / name), "--tbl", str(ROOT / "tbl/jp.tbl"), "--limit", "100000"],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    runs = [(int(m[1], 16), line) for line in done.stdout.splitlines() if (m := re.match(r"(0x[0-9A-F]+) ", line))]
    if done.returncode and not runs:
        sys.exit(f"jp_left.py failed on {name}:\n{done.stdout}{done.stderr}")
    return runs


def entries():
    """[(start, end, allowed)] for every text entry of the program."""
    found = []
    for path in sorted((ROOT / "script/slps").glob("*.json")):
        for e in json.loads(path.read_text(encoding="utf-8"))["entries"]:
            start = int(e["offset"], 16)
            debug = path.stem.startswith("debug_") or e["box"].startswith("debug")
            found.append((start, start + e["len"], debug or bool(e["en"])))
    return found


def main():
    files = build.edits("en")
    spans, bad, kept, scripts = entries(), [], 0, 0
    with tempfile.TemporaryDirectory() as tmp:
        for name, data in files.items():
            if name != PROGRAM and not name.endswith(".MSB"):
                continue
            scripts += name != PROGRAM
            for offset, line in japanese_runs(name, data, Path(tmp)):
                if name == PROGRAM and any(a <= offset < b and ok for a, b, ok in spans):
                    kept += 1
                else:
                    bad.append(f"{name} {line}")
    if PROGRAM not in files or not scripts:
        bad.append("the build changed no program or no script: nothing was checked")
    print("\n".join(bad[:50]))
    print(f"jp_left: {scripts} scripts and the program scanned, {kept} old or debug runs, {len(bad)} unexplained")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
