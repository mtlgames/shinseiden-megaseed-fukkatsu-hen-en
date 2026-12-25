"""Shoot every text box of docs/boxes.tsv on the marker disc: work/qa/shots/boxes/<name>.png.

    python -X utf8 tools/build.py --marker && python -X utf8 tools/debug/box_shots.py [name ...] [--jobs N]

Each box is reached the way a player does (tools/debug/warp.lua), except the memory card messages and the game over
line: tools/debug/view.py draws those in the game's own window. Exit 1 if a shot is missing.
"""
import argparse
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from skill import SCRIPTS

ROM = "build/megaseed_marker.cue"
OUT = ROOT / "work/qa/shots/boxes"
WORK = ROOT / "work/qa/boxes"
SCENES = {   # shot name: scene of warp.lua
    "conditions": "m_conditions_b5_2", "status": "m_status_b5_2", "endturn": "m_endturn_b5_2",
    "options": "m_options_b5_2", "textspeed": "m_textspeed_b5_2", "command": "m_command_b5_2",
    "attack": "m_attack_b5_2", "transform": "m_transform_b5_2", "terrain": "m_terrain_b5_2",
    "popup": "m_toofar_b5_2", "turn": "m_enemyturn_b5_2", "saveask": "m_save_b5_2", "savelist": "s8",
}
VIEWS = {    # shot name: (window, string)
    "dialogue": (0, "MEGA01_1:12-13"), "gameover": (0, "SLPS:0x008BD8"), "memcard": (18, "SLPS:0x076420"),
    "memcard2": (19, "SLPS:0x0772D8"),
}


def emu(out, *args):
    return [sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "emu.py"), ROM, "--out", str(out), *args]


def shoot(name):
    out = WORK / name
    if name in SCENES:
        cmd = emu(out, "--script", "tools/debug/warp.lua", "--var", f"SCENE='{SCENES[name]}'",
                  "--frames", "4800" if SCENES[name][0] == "s" else "90000")
        shot = out / "final.png"
    elif name == "title":
        cmd = emu(out, "--route", "tools/routes/boot.txt", "--smoke")
        shot = out / "final.png"
    else:
        window, spec = VIEWS[name]
        cmd = [sys.executable, "-X", "utf8", "tools/debug/view.py", "--build", "marker", "--window", str(window),
               "--out", str(out), spec]
        shot = out / "v00001.png"
    shot.unlink(missing_ok=True)
    r = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True)
    if r.returncode or not shot.is_file():
        return f"{name}: exit {r.returncode}, no shot"
    shutil.copyfile(shot, OUT / f"{name}.png")
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--jobs", type=int, default=9)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    names = a.names or [*SCENES, *VIEWS, "title"]
    with ThreadPoolExecutor(a.jobs) as pool:
        bad = [b for b in pool.map(shoot, names) if b]
    print("\n".join(bad + [f"{len(names) - len(bad)} of {len(names)} boxes shot"]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
