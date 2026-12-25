"""The one-command check (the pre-commit hook runs it): dump hash, every test, then the script lint once tools/batches.py exists.

Exit 1 if any step fails. A clone without the dump skips the hash step; a wrong dump still fails.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    steps = []
    if any((ROOT / "rom").glob("*.bin")):
        steps.append(["tools/check_rom.py"])
    else:
        print("no dump in rom/: hash check skipped")
    # One process per test file, side by side: they share no output files (test_engine.py builds test_en/test_marker,
    # test_identity.py its own image). Keep it that way when adding one.
    steps += [["-m", "pytest", "-q", f"tests/{p.name}"] for p in sorted((ROOT / "tests").glob("test_*.py"))]
    if (ROOT / "tools/batches.py").exists():
        steps.append(["tools/batches.py", "check"])
    failed = []
    with ThreadPoolExecutor(max_workers=min(6, os.cpu_count() or 1)) as pool:
        runs = pool.map(lambda step: subprocess.run(
            [sys.executable, "-X", "utf8", *step], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace"), steps)
        for step, run in zip(steps, runs):
            print(f"== {' '.join(step)}\n{run.stdout.rstrip()}", flush=True)
            if run.returncode:
                failed.append(" ".join(step))
    print("check: " + (f"FAILED ({'; '.join(failed)})" if failed else "ok"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
