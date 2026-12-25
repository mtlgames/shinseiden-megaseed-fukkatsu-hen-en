"""Phase 8 check: smoke, visual QA gate, text coverage, graphics coverage, and stress save sheets.

    python -X utf8 tools/qa_check.py

Runs every check with stdin=subprocess.DEVNULL so it works cleanly under any harness.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from skill import SCRIPTS

EMU = str(Path(SCRIPTS) / "emu.py")
QA_GATE = str(Path(SCRIPTS) / "qa_gate.py")
TEXTCOVER = str(Path(SCRIPTS) / "textcover.py")
BUILT = "build/megaseed_en.cue"
TOUR = ROOT / "work/qa/tour"


def run(*cmd):
    done = subprocess.run([sys.executable, "-X", "utf8", *map(str, cmd)], cwd=ROOT,
                          stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    return done.returncode, (done.stdout + done.stderr).strip()


def graphics_shots():
    """Confirm every chapter card, preview, credits, and title sheet exists in work/qa/tour/."""
    want = [
        "boot_title", "credits_1", "credits_2", "stress_savelist",
        *[f"card_{i:02d}" for i in (*range(1, 15), *range(18, 24))],
        *[f"prev_{i:02d}" for i in (*range(2, 15), *range(18, 24))],
    ]
    missing = [w for w in want if not (TOUR / f"{w}.png").is_file()]
    return (1 if missing else 0), (f"missing: {missing}" if missing else f"{len(want)}/{len(want)} key sheets present")


def main():
    steps = [
        ("smoke", lambda: run(EMU, BUILT, "--out", "work/qa/smoke", "--route", "tools/routes/boot.txt", "--smoke")),
        ("visual qa", lambda: run(QA_GATE, "check", "work/qa/manifest.tsv", "work/qa/verdicts", "--polish", "docs/polish.md")),
        ("text coverage", lambda: run(TEXTCOVER, "work/qa/cover", "build/strings.tsv", "--waive", "docs/text_unshown.tsv")),
        ("key sheets", graphics_shots),
    ]
    failed = 0
    for name, fn in steps:
        code, out = fn()
        print(f"== {name}: {'FAILED' if code else 'ok'}\n" + "\n".join(out.splitlines()[-12:]))
        failed |= bool(code)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
