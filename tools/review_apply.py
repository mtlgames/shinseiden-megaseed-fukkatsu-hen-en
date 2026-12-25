"""Apply reviews I have read: every finding of the reports goes into script/, and docs/review/batches.tsv gets the count.

    python -X utf8 tools/review_apply.py b010 b011 [--own FILE]     work/review/bNNN.md
    python -X utf8 tools/review_apply.py --story NAME ... [--own FILE]   work/qa/story/reports/NAME.md, and the verdict

--own FILE: id<TAB>English<TAB>reason rows that replace the reviewer's wording. English "-" keeps the line as it is; the
reason then goes into docs/review/answers.md. Nothing is written when batches.py finds a problem in any line.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import batches
import review

LOG = ROOT / "docs/review/batches.tsv"
ANSWERS = ROOT / "docs/review/answers.md"
SERIOUS = ("critical", "important")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="+")
    ap.add_argument("--story", action="store_true")
    ap.add_argument("--own", type=Path)
    a = ap.parse_args()
    own = {}
    if a.own:
        for line in a.own.read_text(encoding="utf-8").splitlines():
            ident, en, *why = line.split("\t")
            own[ident] = en, why[0] if why else ""
    fixes, answers, counts = {}, [], {}
    for name in a.names:
        path = review.STORY / f"reports/{name}.md" if a.story else ROOT / f"work/review/{name}.md"
        text = path.read_text(encoding="utf-8")
        serious = {i for i, _, _ in review.issues(text, SERIOUS)}
        kept = set()
        for ident, why, en in review.issues(text, (*SERIOUS, "minor")):
            mine, reason = own.pop(ident, (en, ""))
            if mine != "-":
                fixes[ident] = mine
                continue
            if ident in serious:
                kept.add(ident)
                answers.append(f"- {name} {ident}: {why} -> kept: {reason}")
        counts[name] = len(serious), len(serious) - len(kept), len(kept)
    fixes.update({ident: en for ident, (en, _) in own.items() if en != "-"})     # lines I found myself
    out = ROOT / "work/fix" / f"fix_{a.names[0]}.tsv"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(f"{k}\t{v}\n" for k, v in fixes.items()), encoding="utf-8", newline="\n")
    if fixes:
        run = subprocess.run([sys.executable, "-X", "utf8", "tools/batches.py", "fix", str(out), "--since", "none"],
                             cwd=ROOT, stdin=subprocess.DEVNULL)
        if run.returncode:
            return run.returncode
    if answers:
        with ANSWERS.open("a", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(answers) + "\n")
    if a.story:
        folder = review.STORY / "verdicts"
        folder.mkdir(parents=True, exist_ok=True)
        for name, (found, fixed, kept) in counts.items():
            word = "fixed" if fixed else "ok"
            (folder / f"{name}.tsv").write_text(f"{name}\t{word}\t{found} findings, {fixed} fixed, {kept} answered\n",
                                                encoding="utf-8", newline="\n")
    else:
        rows = [r for r in batches.read_tsv(LOG) if r[0] not in counts]
        rows += [[name, *map(str, c)] for name, c in counts.items()]
        rows.sort(key=lambda r: (not r[0].startswith("#"), r[0]))
        LOG.write_text("".join("\t".join(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
    print({k: v for k, v in counts.items()})
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
