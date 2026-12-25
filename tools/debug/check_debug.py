"""Phase 2 check: the debug tool reaches every scene from a cold boot, loads an edited save and shows strings.

    python -X utf8 tools/debug/check_debug.py [--jobs 8] [--rom DISC.cue]

1. tools/debug/scenes.tsv matches the game's flow table (gen_scenes.py).
2. Every scene regenerates with its flag and a proof shot (scene_states.py, work/states/<disc name>/).
3. The game writes a save (make_save.lua); save.py moves it to another step; that card loads there.
4. The string viewer shows a few strings, all pages (view.py).
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from skill import SCRIPTS

STEP = 100  # where the edited save must land


def run(*args):
    print("==", *args, flush=True)
    if subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], cwd=ROOT, stdin=subprocess.DEVNULL).returncode:
        sys.exit(f"check_debug: FAILED at {' '.join(map(str, args))}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs", default="8")
    ap.add_argument("--rom", default="rom/Shinseiden Megaseed - Fukkatsu-hen (Japan).cue")
    a = ap.parse_args()
    emu, states = Path(SCRIPTS) / "emu.py", Path(SCRIPTS) / "scene_states.py"
    scenes = ROOT / "tools/debug/scenes.tsv"
    before = scenes.read_text(encoding="utf-8")
    run("tools/debug/gen_scenes.py")
    if scenes.read_text(encoding="utf-8") != before:
        sys.exit("check_debug: scenes.tsv was out of date (now rewritten: review and commit it)")

    out = "work/states/" + ("jp" if a.rom.startswith("rom") else "en")
    regen = [states, "regen", scenes, "--rom", a.rom, "--warp", "tools/debug/warp.lua", "--out", out,
             "--jobs", a.jobs]
    run(*regen)

    card = ROOT / "work/qa/save/memcard1.mcd"
    card.unlink(missing_ok=True)
    run(emu, a.rom, "--out", "work/qa/save", "--script", "tools/debug/warp.lua", "--script",
        "tools/debug/make_save.lua", "--var", "SCENE='s8'", "--frames", "5400")
    for old in (ROOT / "work/saves").glob("check_*.mcd"):
        old.unlink()
    run("tools/debug/save.py", card, "--step", STEP, "--out", f"work/saves/check_{STEP}.mcd")
    # no scenes this time (an empty list): only the save case
    empty = ROOT / "work/qa/no_scenes.tsv"
    empty.write_text("", encoding="utf-8")
    route = ";".join(s for s in (ROOT / "tools/routes/load.txt").read_text(encoding="utf-8").splitlines()
                     if s and not s.startswith("#"))  # scene_states.py takes the route as a string
    run(states, "regen", empty, "--rom", a.rom, "--warp", "tools/debug/warp.lua", "--out", out,
        "--sav-cases", "work/saves/check_*.mcd", "--sav-route", route,
        "--sav-flag", f"0x800A0258=0x{STEP:02X}")

    run("tools/debug/view.py", "--rom", a.rom, "MEGA05_1:0-3", "exe:0x80085BA0", "text:Hello, world.\\nSecond line.")
    print("check_debug: ok")


if __name__ == "__main__":
    main()
