"""Phase 0 check: the skill's doctor with --guard, plus a smoke boot of the original disc.

`python -X utf8 tools/doctor_check.py`: no shell substitution in the command, so any harness can run it.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from skill import SCRIPTS

SMOKE = [sys.executable, "-X", "utf8", (Path(SCRIPTS) / "emu.py").as_posix(),
         "rom/Shinseiden Megaseed - Fukkatsu-hen (Japan).cue", "--out", "work/qa/smoke_jp",
         "--route", "tools/routes/boot.txt", "--smoke"]

if __name__ == "__main__":
    # stdin=DEVNULL: a harness may start us with an invalid stdin handle, which makes emu.py's Popen fail (WinError 6)
    sys.exit(subprocess.run([sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "doctor.py"), str(ROOT), "--guard",
                             "--smoke", " ".join(f'"{a}"' for a in SMOKE)], cwd=ROOT,
                            stdin=subprocess.DEVNULL).returncode)
