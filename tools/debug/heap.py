"""Warp to scenes of a disc, and list the least free heap memory in each (tools/debug/heap.lua).

    python -X utf8 tools/debug/heap.py build/megaseed_marker.cue              # every scene of scenes.tsv
    python -X utf8 tools/debug/heap.py build/megaseed_marker.cue "b*" s167    # some
    options: --jobs N, --out DIR (default work/qa/heap/<disc name>), --low N (default 12)

Exit 1 if a scene is not reached. Each scene also leaves its last frame, DIR/<scene>/final.png. A scene that is newer
than the disc is not run again.
"""
import argparse
import fnmatch
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from skill import SCRIPTS


def scenes():
    for line in (ROOT / "tools/debug/scenes.tsv").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            name, flag, frames = line.split("\t")[:3]
            yield name, flag.split("="), frames


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rom")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--jobs", type=int, default=10)
    ap.add_argument("--out")
    ap.add_argument("--low", type=int, default=12)
    a = ap.parse_args()
    rom = Path(a.rom)
    out = Path(a.out) if a.out else ROOT / "work/qa/heap" / rom.stem.split(" ")[0]
    todo = [s for s in scenes() if not a.names or any(fnmatch.fnmatch(s[0], p) for p in a.names)]

    stack, room = [], set()

    def run(scene):
        name, (flag, value), frames = scene
        log = out / name / "log.txt"
        shot = out / name / "final.png"
        if not (shot.is_file() and shot.stat().st_mtime > rom.with_suffix(".bin").stat().st_mtime):
            cmd = [sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "emu.py"), str(rom), "--out", str(out / name),
                   "--script", "tools/debug/warp.lua", "--script", "tools/debug/heap.lua", "--var", f"SCENE='{name}'",
                   "--var", f"SCENE_FLAG={flag}", "--var", f"SCENE_VAL={value}", "--frames", frames,
                   "--timeout", "600"]
            subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True)
        text = log.read_text(errors="replace") if log.is_file() else ""
        lows = re.findall(r"HEAP free (\d+) largest (\d+).* step (\d+) frame", text)
        last = re.findall(r"SCENE_(OK|FAIL)", text)
        stack.extend((int(d), name) for d in re.findall(r"STACK (\d+) frame", text))
        room.update(map(int, re.findall(r"ROOM (\d+)", text)))
        return name, bool(last and last[-1] == "OK" and shot.is_file()), lows[-1] if lows else None

    with ThreadPoolExecutor(a.jobs) as pool:
        done = list(pool.map(run, todo))
    bad = [name for name, ok, _ in done if not ok]
    for name, _, low in sorted((d for d in done if d[2]), key=lambda d: int(d[2][1]))[:a.low]:
        print(f"{name}: largest free block {low[1]}, free {low[0]}, step {low[2]}")
    if stack:
        print("deepest stack: %d bytes in %s, of %s" % (*max(stack), room))
    print(f"{len(done)} scenes,{len(bad)} not reached {' '.join(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
