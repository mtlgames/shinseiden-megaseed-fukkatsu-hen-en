"""Independent reviews by the review agent (docs/decisions.md D8), several at a time.

    python -X utf8 tools/review.py batch b001 b002 ...     # work/review/bNNN.txt (pairs) -> work/review/bNNN.md
    python -X utf8 tools/review.py story [NAME ...]        # the named chapters, else every one with no current ok
    python -X utf8 tools/review.py fixes FILE.md ...       # the reports' Critical/Important lines as id<TAB>English
    python -X utf8 tools/review.py all FILE.md ...         # the same with the Minor lines

story writes the chapters again, and qa_gate.py takes each verdict from the report itself: only a reviewer who read the
text as it is now can pass a chapter. Its Minor lines go to docs/polish.md. Then: read the reports, tools/review_apply.py
--story, and story again, until it finds nothing to do. Points answered in docs/review/answers.md or waived in
docs/polish.md are shown to the next reviewer as settled.
Reviews are read-only; `fixes` prints proposals: read them before tools/batches.py fix.
"""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from skill import SCRIPTS

AGENT = "antigravity:gemini-4-neon-high"
AT_ONCE = 8     # they wait for the service, not for this computer
STORY = ROOT / "work/qa/story"
MANIFEST, VERDICTS, POLISH = "work/qa/story/manifest.tsv", "work/qa/story/verdicts", "docs/polish.md"
ANSWERS = ROOT / "docs/review/answers.md"
ISSUE = re.compile(r"^\s*[-*]\s*`?([A-Z0-9]+(?:_\d)?:[0-9A-Za-z]+)`?\s*\|\s*(.*?)\s*\|\s*(.*?)\s*$")
writing = Lock()    # one verdict at a time: they share docs/polish.md


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def python(*cmd, **kw):
    return subprocess.run([sys.executable, "-X", "utf8", *map(str, cmd)], cwd=ROOT, text=True, encoding="utf-8",
                          errors="replace", capture_output=True, **{"stdin": subprocess.DEVNULL, **kw})


def settled(body):
    """The answered and waived points about lines of this text."""
    ids = set(re.findall(r"^>> (\S+)", body, re.M))
    lines = ANSWERS.read_text(encoding="utf-8").splitlines() if ANSWERS.exists() else []
    lines += [x for x in read(POLISH).splitlines() if x.startswith("- [x]") and "waived:" in x]
    return [x for x in lines if ids & set(re.findall(r"[A-Z0-9]+(?:_\d)?:[0-9A-Za-z]+", x))]


def ask(brief, body, report):
    """One review; the report's text, or an error line."""
    known = settled(body)
    prompt = "\n\n".join((
        read(brief), "# Glossary\n" + read("glossary.md"), "# Style reference\n" + read("docs/style-reference.md"),
        "# Synopsis\n" + read("docs/synopsis.md"),
        *(["# Settled by the controller: don't report these again\n" + "\n".join(known)] if known else []),
        "# The text to review\n" + body,
        "Everything you need is above: open no files. Write the report now, in the format of the brief."))
    for _ in range(2):
        run = subprocess.run([sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "review_agent.py"), AGENT, "--out",
                              str(report)], cwd=ROOT, text=True, encoding="utf-8", errors="replace",
                             capture_output=True, input=prompt)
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


def refresh():
    """Writes the chapter files again and hashes them: an edited chapter loses its verdict. An error text, or ""."""
    for cmd in (("tools/batches.py", "chapters", "--out", f"{STORY}/chapters"),
                (f"{SCRIPTS}/qa_gate.py", "init", MANIFEST, f"{STORY}/chapters", "--glob", "*.txt")):
        run = python(*cmd)
        if run.returncode:
            return run.stdout + run.stderr
    return ""


def unread():
    """The chapters whose text, as it is now, no reviewer has passed."""
    text = python(f"{SCRIPTS}/qa_gate.py", "check", MANIFEST, VERDICTS).stdout
    return re.findall(r"^(?:NO VERDICT|ISSUE)\s+(\S+)", text, re.M)


def chapter(name):
    path = STORY / "chapters" / f"{name}.txt"
    body = path.read_text(encoding="utf-8")
    report = STORY / "reports" / f"{name}.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    try:
        line = complete(ask("docs/story-reviewer-brief.md", body, report), body, name)
    except RuntimeError as e:
        return str(e)
    if path.read_text(encoding="utf-8") != body:
        return f"{line}: the chapter changed meanwhile, no verdict written"
    with writing:
        run = python(f"{SCRIPTS}/qa_gate.py", "verdict", report, f"{VERDICTS}/{name}.tsv", "--polish", POLISH)
    return line if run.returncode == 0 else f"{name}: no usable report: {run.stdout}{run.stderr}"


def main():
    cmd, names = sys.argv[1], sys.argv[2:]
    if cmd == "batch":
        jobs, work = names, batch
    elif cmd == "story":
        if error := refresh():
            print(error)
            return 1
        jobs, work = names or unread(), chapter
    else:
        wanted = {"fixes": ("critical", "important"), "all": ("critical", "important", "minor")}[cmd]
        for name in names:
            for ident, why, en in issues((ROOT / name).read_text(encoding="utf-8"), wanted):
                print(f"{ident}\t{en}\t# {why}")
        return 0
    with ThreadPoolExecutor(AT_ONCE) as pool:
        lines = []
        for line in pool.map(work, jobs):
            print(line, flush=True)
            lines.append(line)
    print(f"{len(lines)} reviewed")
    return 1 if any("no usable report" in x for x in lines) else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
