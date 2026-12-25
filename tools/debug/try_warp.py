"""Warp to several flow-table steps at once and write one contact sheet each (debug-tool helper).

    python -X utf8 tools/debug/try_warp.py 7 40 100 [--frames 4200] [--every 150] [--lua tools/debug/x.lua]

Runs on the original disc unless --rom is given. Sheets: work/qa/warp/s<N>/sheet.png.
"""
import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from skill import SCRIPTS


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("steps", nargs="+", type=int)
    ap.add_argument("--rom", default="rom/Shinseiden Megaseed - Fukkatsu-hen (Japan).cue")
    ap.add_argument("--frames", default="4200")
    ap.add_argument("--every", default="150")
    ap.add_argument("--lua", action="append", default=[])
    ap.add_argument("--mash", help="press circle every N frames after the warp")
    a = ap.parse_args()

    def run(n):
        cmd = [sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "emu.py"), a.rom, "--out", f"work/qa/warp/s{n}",
               "--script", "tools/debug/warp.lua", "--var", f"SCENE='s{n}'", "--frames", a.frames,
               "--shot-every", a.every, "--sheet"]
        for lua in a.lua:
            cmd += ["--script", lua]
        if a.mash:
            cmd += ["--mash", a.mash, "--mash-key", "circle"]
        r = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
        return n, r.returncode, (r.stdout + r.stderr)[-500:]

    bad = 0
    with ThreadPoolExecutor(6) as pool:
        for n, code, out in pool.map(run, a.steps):
            print(f"s{n}: exit {code}" + (f"\n{out}" if code else ""))
            bad |= code
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
