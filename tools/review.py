"""Independent reviews by the review agent (docs/decisions.md D8), several at a time.

    python -X utf8 tools/review.py batch b001 b002 ...     # work/review/bNNN.txt (pairs) -> work/review/bNNN.md
    python -X utf8 tools/review.py story                   # every chapter without a current verdict -> work/qa/story/
    python -X utf8 tools/review.py fixes FILE.md ...       # the reports' Critical/Important lines as id<TAB>English
    python -X utf8 tools/review.py all FILE.md ...         # the same with the Minor lines
    python -X utf8 tools/review.py minor FILE.md ...       # only the Minor lines, added to docs/polish.md

Reviews are read-only; `fixes` prints proposals: read them before tools/batches.py fix.
"""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from skill import SCRIPTS

AGENT = "antigravity:gemini-4-neon-high"
AT_ONCE = 4
STORY = ROOT / "work/qa/story"
ISSUE = re.compile(r"^\s*[-*]\s*`?([A-Z0-9]+(?:_\d)?:[0-9A-Za-z]+)`?\s*\|\s*(.*?)\s*\|\s*(.*?)\s*$")


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def python(*cmd, **kw):
    return subprocess.run([sys.executable, "-X", "utf8", *map(str, cmd)], cwd=ROOT, text=True, encoding="utf-8",
                          errors="replace", capture_output=True, **{"stdin": subprocess.DEVNULL, **kw})


def ask(brief, body, report):
    """One review; the report's text, or an error line."""
    prompt = "\n\n".join((
        read(brief), "# Glossary\n" + read("glossary.md"), "# Style reference\n" + read("docs/style-reference.md"),
        "# Synopsis\n" + read("docs/synopsis.md"), "# The text to review\n" + body,
        "Everything you need is above: open no files. Write the report now, in the format of the brief."))
    kw = {"stdin": None, "input": prompt}
    del kw["stdin"]
    for _ in range(2):
        run = subprocess.run([sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "review_agent.py"), AGENT, "--out",
                              str(report)], cwd=ROOT, text=True, encoding="utf-8", errors="replace",
                             capture_output=True, **kw)
        if run.returncode == 0 and report.is_file() and "Assessment" in report.read_text(encoding="utf-8"):
            return report.read_text(encoding="utf-8")
    raise RuntimeError(f"{report.name}: no usable report: {(run.stdout + run.stderr)[-300:]}")


def complete(text, body, name):
    """The reviewer has to have read to the end: its count against the text's own."""
    want = int(re.search(r"## END - (\d+) entries", body)[1])
    got = re.search(r"Entries read:\D*(\d+)", text)
    note = "" if got and int(got[1]) == want else f"  (says it read {got[1] if got else '?'} of {want})"
    n = len(issues(text, ("critical", "important")))
    return f"{name}: {n} Critical/Important, {len(issues(text, ('minor',)))} Minor{note}"


def issues(text, wanted):
    """[(id, problem, English)] under the headings in `wanted`."""
    out, on = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            on = any(line.lower().lstrip("# ").startswith(w) for w in wanted)
        elif on and (m := ISSUE.match(line)):
            out.append((m[1], m[2], m[3].strip("`")))
    return out


def batch(name):
    pairs = ROOT / f"work/review/{name}.txt"
    run = python("tools/batches.py", "pairs", name, "--out", f"work/review/{name}.txt")
    if run.returncode:
        return f"{name}: {run.stdout}{run.stderr}"
    body = pairs.read_text(encoding="utf-8")
    try:
        return complete(ask("docs/reviewer-brief.md", body, ROOT / f"work/review/{name}.md"), body, name)
    except RuntimeError as e:
        return str(e)


def chapter(path):
    body = path.read_text(encoding="utf-8")
    report = STORY / "reports" / f"{path.stem}.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    try:
        return complete(ask("docs/story-reviewer-brief.md", body, report), body, path.stem)
    except RuntimeError as e:
        return str(e)


def main():
    cmd, names = sys.argv[1], sys.argv[2:]
    if cmd == "batch":
        jobs, work = names, batch
    elif cmd == "story":
        jobs, work = [p for p in sorted((STORY / "chapters").glob("*.txt")) if not names or p.stem in names], chapter
    else:
        wanted = {"fixes": ("critical", "important"), "minor": ("minor",), "all": ("critical", "important", "minor")}[cmd]
        for name in names:
            for ident, why, en in issues((ROOT / name).read_text(encoding="utf-8"), wanted):
                if cmd != "minor":
                    print(f"{ident}\t{en}\t# {why}")
                else:
                    with open(ROOT / "docs/polish.md", "a", encoding="utf-8", newline="\n") as f:
                        f.write(f"- [ ] {ident} - {why} -> {en}\n")
        return 0
    with ThreadPoolExecutor(AT_ONCE) as pool:
        lines = []
        for line in pool.map(work, jobs):
            print(line, flush=True)
            lines.append(line)
    return 1 if any("no usable report" in x for x in lines) else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
