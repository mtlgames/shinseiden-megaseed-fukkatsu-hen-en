"""Phase 6's check: the whole script is in English, reviewed, and fits; every surveyed picture is redrawn.

    python -X utf8 tools/translate_check.py

1. tools/batches.py lint: every line has English (or a reason in script/keep_jp.txt) and breaks no rule
2. tools/width_gate.py: every line fits its box in pixels
3. docs/review/batches.tsv: every batch was reviewed, and each Critical or Important finding was fixed or answered
4. the story pass: every chapter's text, as it is now, has an ok or fixed verdict
5. tests/test_gfx_en.py: every picture of the survey (docs/re/graphics.md) is drawn
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import batches
from skill import SCRIPTS

LOG = ROOT / "docs/review/batches.tsv"      # batch, findings, fixed, answered (each answer is in docs/review/answers.md)
STORY = "work/qa/story"


def run(*cmd):
    done = subprocess.run([sys.executable, "-X", "utf8", *map(str, cmd)], cwd=ROOT, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    return done.returncode, (done.stdout + done.stderr).strip()


def reviews():
    rows = {r[0]: r for r in batches.read_tsv(LOG) if not r[0].startswith("#")} if LOG.exists() else {}
    bad = [f"{p.stem}: no review in {LOG.name}" for p in batches.existing() if p.stem not in rows]
    bad += [f"{n}: {found} findings, {fixed} fixed and {answered} answered" for n, found, fixed, answered in rows.values()
            if int(found) != int(fixed) + int(answered)]
    return bool(bad), "\n".join(bad) or f"{len(rows)} batches reviewed, every finding settled"


def story():
    """The chapter files are written again first: a line edited since its review changes its file, and the gate sees it."""
    for cmd in (("tools/batches.py", "chapters", "--out", f"{STORY}/chapters"),
                (f"{SCRIPTS}/qa_gate.py", "init", f"{STORY}/manifest.tsv", f"{STORY}/chapters", "--glob", "*.txt")):
        code, text = run(*cmd)
        if code:
            return code, text
    return run(f"{SCRIPTS}/qa_gate.py", "check", f"{STORY}/manifest.tsv", f"{STORY}/verdicts")


def main():
    steps = {
        "script": lambda: run("tools/batches.py", "lint"),
        "widths": lambda: run("tools/width_gate.py"),
        "reviews": reviews,
        "story pass": story,
        "pictures": lambda: run("-m", "pytest", "-q", "tests/test_gfx_en.py"),
    }
    with ThreadPoolExecutor(len(steps)) as pool:
        done = dict(zip(steps, pool.map(lambda f: f(), steps.values())))
    for name, (code, text) in done.items():
        print(f"== {name}: {'FAILED' if code else 'ok'}\n" + "\n".join(text.splitlines()[-12:]))
    return 1 if any(code for code, _ in done.values()) else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
