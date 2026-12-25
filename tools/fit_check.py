"""Phase 7's check: everything is in the disc, fits, and nothing else changed. Exit 0 only if all of it holds.

    python -X utf8 tools/fit_check.py

  build     the English disc builds
  disc      unpacked again, it holds the built files byte for byte, and every other file is the original's
  program   each changed byte of SLPS_009.25 comes from a logged write that expected the original's bytes (romdiff.py)
  scripts   in every event script only the strings differ, not one other instruction
  widths, lint, tests
  polish    docs/polish.md has no open item
"""
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build
from skill import SCRIPTS

OUT = ROOT / "build/megaseed_en.bin"
TREE = ROOT / "work/disc/tree"
PROGRAM = "SLPS_009.25"


def run(*cmd):
    done = subprocess.run([sys.executable, "-X", "utf8", *map(str, cmd)], cwd=ROOT, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    return done.returncode, (done.stdout + done.stderr).strip()


def disc(files):
    """dumpsxiso needs paths relative to the repo root, so the copy goes under work/."""
    with tempfile.TemporaryDirectory(dir=ROOT / "work", prefix="fit_") as tmp:
        folder = Path(tmp).relative_to(ROOT).as_posix()
        build.tool("dumpsxiso", "-x", f"{folder}/tree", "-s", f"{folder}/layout.xml",
                   OUT.with_suffix(".cue").relative_to(ROOT).as_posix())
        new = {p.relative_to(ROOT / folder / "tree").as_posix(): p for p in (ROOT / folder / "tree").rglob("*")
               if p.is_file()}
        old = {p.relative_to(TREE).as_posix(): p for p in TREE.rglob("*") if p.is_file()}
        bad = [f"{n}: only on one of the discs" for n in sorted(set(new) ^ set(old))]

        def same(name):
            want = files.get(name)
            return new[name].read_bytes() == (old[name].read_bytes() if want is None else want)

        names = sorted(set(new) & set(old))
        with ThreadPoolExecutor(6) as pool:
            bad += [f"{n}: not what the build made" if n in files else f"{n}: changed, and the build did not mean to"
                    for n, ok in zip(names, pool.map(same, names)) if not ok]
    return bool(bad), "\n".join(bad) or f"{len(names)} files, {len(files)} changed"


def program(files):
    """The program is longer than the original; the added part was zeros before the build wrote to it."""
    new = files[PROGRAM]
    with tempfile.TemporaryDirectory() as tmp:
        a, b = Path(tmp) / "old.bin", Path(tmp) / "new.bin"
        a.write_bytes((TREE / PROGRAM).read_bytes().ljust(len(new), b"\0"))
        b.write_bytes(new)
        return run(f"{SCRIPTS}/romdiff.py", a, b, "--writes", "build/megaseed_en_writes.txt")


def scripts(files):
    import msb
    bad, count = [], 0
    for name, path in msb.scripts().items():
        new = files.get(path.relative_to(TREE).as_posix())
        if new is None:
            continue
        count += 1
        a, b = msb.parse(path.read_bytes()), msb.parse(new)
        if len(a) != len(b) or any(x.op != y.op or x.target != y.target or x.op != msb.TEXT and x.body != y.body
                                   for x, y in zip(a, b)) or path.read_bytes()[:msb.HEAD] != new[:msb.HEAD]:
            bad.append(f"{name}: more than its strings changed")
    return bool(bad), "\n".join(bad) or f"{count} scripts differ in their strings alone"


def polish():
    left = [x for x in (ROOT / "docs/polish.md").read_text(encoding="utf-8").splitlines() if x.startswith("- [ ]")]
    return bool(left), "\n".join(left) or "nothing open"


def main():
    files = build.edits("en")
    build.pack(files, OUT)
    steps = {
        "disc": lambda: disc(files),
        "program": lambda: program(files),
        "scripts": lambda: scripts(files),
        "widths": lambda: run("tools/width_gate.py"),
        "lint": lambda: run("tools/batches.py", "lint"),
        "tests": lambda: run("tools/check.py"),
        "polish": polish,
    }
    with ThreadPoolExecutor(len(steps)) as pool:
        done = dict(zip(steps, pool.map(lambda f: f(), steps.values())))
    for name, (code, text) in done.items():
        print(f"== {name}: {'FAILED' if code else 'ok'}\n" + "\n".join(text.splitlines()[-8:]))
    return 1 if any(code for code, _ in done.values()) else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
