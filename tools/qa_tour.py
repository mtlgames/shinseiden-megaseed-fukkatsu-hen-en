"""Phase 8 visual QA tour: captures contact sheets for EN (work/qa/tour/) and JP reference (work/qa/tour_jp/).

    python -X utf8 tools/qa_tour.py [--side en|jp|both] [--only id1,id2,...] [--jobs 6]

Sheet conventions (docs/visual-qa-brief.md):
- Menus, cards, previews, subtitles, status, save, credits: full frames at --div 1.
- Dialogue windows: cropped around window 0 at --zoom 2.
- Every EN sheet writes matching SLPS draw logs under work/qa/cover/tour_<id>/ when using --debugger.
"""
import argparse
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from skill import SCRIPTS
import entext
import insert

EN_ROM = "build/megaseed_en.cue"
JP_ROM = "rom/Shinseiden Megaseed - Fukkatsu-hen (Japan).cue"
EMU = str(Path(SCRIPTS) / "emu.py")
SHEET = str(Path(SCRIPTS) / "sheet.py")

CARDS = [
    ("card_01", 1), ("card_02", 15), ("card_03", 28), ("card_04", 41), ("card_05", 53),
    ("card_06", 65), ("card_07", 76), ("card_08", 86), ("card_09", 97), ("card_10", 109),
    ("card_11", 121), ("card_12", 133), ("card_13", 145), ("card_14", 158), ("card_18", 173),
    ("card_19", 183), ("card_20", 194), ("card_21", 206), ("card_22", 219), ("card_23", 231),
]
PREVIEWS = [
    ("prev_02", 13), ("prev_03", 26), ("prev_04", 38), ("prev_05", 51), ("prev_06", 63),
    ("prev_07", 74), ("prev_08", 84), ("prev_09", 95), ("prev_10", 107), ("prev_11", 119),
    ("prev_12", 131), ("prev_13", 143), ("prev_14", 156), ("prev_18", 171), ("prev_19", 181),
    ("prev_20", 192), ("prev_21", 204), ("prev_22", 216), ("prev_23", 229), ("prev_14b", 243),
]
MENUS = [
    "conditions", "status", "endturn", "options", "command", "attack", "textspeed",
    "voice", "cursor", "transform", "terrain", "toofar", "enemyturn", "save",
]

# Dialogue box crop rectangles (window border included)
CROP_WIN0 = "20,152,280,88"
CROP_WIN18 = "20,168,280,56"
CROP_WIN19 = "20,84,280,88"


def run_cmd(cmd):
    r = subprocess.run([sys.executable, "-X", "utf8", *map(str, cmd)], cwd=ROOT, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout + r.stderr)[-600:]


def make_sheet(pngs, out_png, div=1, zoom=None, crop=None, cols=2):
    if not pngs:
        return 1, "no pngs"
    cmd = [SHEET, *map(str, pngs), "--out", str(out_png), "--cols", str(cols)]
    if crop:
        cmd += ["--crop", crop]
    if zoom:
        cmd += ["--zoom", str(zoom)]
    else:
        cmd += ["--div", str(div)]
    return run_cmd(cmd)


def widest_dialogue_specs(limit=8):
    """Pick top widest multi-line/full dialogue strings across scripts for visual QA."""
    best = []
    for name, _, items in insert.scripts():
        laid, _ = insert.lay_out(name, {n: e["en"] for n, e in enumerate(items) if e["en"]})
        for n, e in enumerate(items):
            if e["box"] != "dialogue" or not laid.get(n):
                continue
            px = max(entext.line_px(laid[n]))
            rows = laid[n].count("{br}") + laid[n].count("{nl}") + 1
            if px >= 220 and rows >= 3:
                best.append((px, rows, f"{name}:{n}"))
    # spread across scripts
    seen, out = set(), []
    for _, _, spec in sorted(best, key=lambda x: (-x[0], -x[1], x[2])):
        sc = spec.split(":")[0]
        if sc in seen:
            continue
        seen.add(sc)
        out.append(spec)
        if len(out) >= limit:
            break
    return out


def build_jobs():
    jobs = []
    # Title menu (boot route)
    jobs.append(("boot_title", "boot"))
    # Chapter cards
    for name, step in CARDS:
        jobs.append((name, ("card", step)))
    # Previews + subtitles
    for name, step in PREVIEWS:
        jobs.append((name, ("preview", step)))
    # Opening movie subtitles
    jobs.append(("movie_op", "movie"))
    # News report subtitles (MEGA08A1, step 87)
    jobs.append(("sub_mega08a1", ("sub_event", 87, 12000, 60)))
    # Battle menus
    for m in MENUS:
        jobs.append((f"m_{m}", ("menu", m)))
    # Save list, Status/GP screens, Eyecatch
    jobs.append(("savelist", ("shot_step", 8, "3600")))
    jobs.append(("status_gp", ("shot_step", 9, "3600")))
    jobs.append(("eyecatch_01", ("shot_step", 7, "2650")))
    # Stress save list (7 full slots with max play time)
    jobs.append(("stress_savelist", "stress_load"))
    # Staff roll / credits (split into 2 sheets of 6 frames each)
    jobs.append(("credits", ("credits", 167)))
    # Dialogue box crops at --zoom 2
    jobs.append(("dlg_mega01_1", ("view", 0, CROP_WIN0, ["MEGA01_1:0-5"])))
    jobs.append(("dlg_mega02_5", ("view", 0, CROP_WIN0, ["MEGA02_5:0-3"])))
    jobs.append(("dlg_megaend3", ("view", 0, CROP_WIN0, ["MEGAEND3:73-76"])))
    jobs.append(("dlg_gameover", ("view", 0, CROP_WIN0, ["SLPS:0x008BD8"])))
    jobs.append(("dlg_memcard", ("view", 18, CROP_WIN18, ["SLPS:0x076420"])))
    jobs.append(("dlg_memcard2", ("view", 19, CROP_WIN19, ["SLPS:0x0772D8"])))
    jobs.append(("dlg_widest", ("view", 0, CROP_WIN0, widest_dialogue_specs(8))))
    return jobs


def run_one(job, side):
    name, kind = job
    rom = EN_ROM if side == "en" else JP_ROM
    tour_dir = ROOT / ("work/qa/tour" if side == "en" else "work/qa/tour_jp")
    work_dir = ROOT / "work/qa/tour_work" / side / name
    tour_dir.mkdir(parents=True, exist_ok=True)
    if work_dir.exists():
        shutil.rmtree(work_dir, ignore_errors=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    out_sheet = tour_dir / f"{name}.png"
    cover_flag = ["--debugger", "--script", "tools/debug/cover_hook.lua"] if side == "en" else []

    if kind == "boot":
        code, msg = run_cmd([EMU, rom, "--out", work_dir, "--route", "tools/routes/boot.txt",
                             "--script", "tools/debug/shot_at.lua", "--var", "SHOT_FRAMES='1550'",
                             "--frames", "2400", *cover_flag])
        if code:
            return name, side, code, msg
        shots = [work_dir / "final.png"] if (work_dir / "final.png").is_file() else sorted(work_dir.glob("f[0-9]*.png"))
        code, msg = make_sheet(shots, out_sheet, zoom=2, crop="80,148,144,84", cols=1)
    elif kind == "movie":
        if side == "jp":
            # JP has no subtitles drawn at runtime; skip redundant frame-identical JP sheet
            return name, side, 0, "skipped jp"
        code, msg = run_cmd([EMU, rom, "--out", work_dir,
                             "--route-str", "2000 -;6 start;200 -;6 down;45 -;6 down;45 -;6 circle;4000 -",
                             "--script", "tools/debug/subs_tour.lua", "--frames", "6300"])
        if code:
            return name, side, code, msg
        shots = sorted(work_dir.glob("f[0-9]*.png"))
        # split into max 4 per sheet at zoom 2 (cropped to bottom subtitle band) for readability
        chunks = [shots[i:i + 4] for i in range(0, len(shots), 4)]
        for k, ch in enumerate(chunks, 1):
            target = out_sheet if k == 1 else tour_dir / f"{name}_{k}.png"
            code, msg = make_sheet(ch, target, zoom=2, crop="0,152,320,88", cols=1)
            if code:
                break
    elif kind == "stress_load":
        card = ROOT / "work/saves/stress_full7.mcd"
        if not card.is_file():
            return name, side, 1, "missing stress_full7.mcd"
        code, msg = run_cmd([EMU, rom, "--out", work_dir, "--sav", str(card), "--route", "tools/routes/load.txt",
                             "--script", "tools/debug/shot_at.lua", "--var", "SHOT_FRAMES='3140,3350'",
                             "--frames", "3600", *cover_flag])
        if code:
            return name, side, code, msg
        shots = sorted(work_dir.glob("f[0-9]*.png"))
        code, msg = make_sheet(shots, out_sheet, zoom=2, cols=1)
    elif kind[0] == "card":
        step = kind[1]
        code, msg = run_cmd([EMU, rom, "--out", work_dir, "--script", "tools/debug/warp.lua",
                             "--var", f"SCENE='s{step}'", "--script", "tools/debug/shot_at.lua",
                             "--var", "SHOT_AT=2700", "--frames", "2850"])
        shot = work_dir / "f002700.png"
        if code or not shot.is_file():
            return name, side, code or 1, msg or "no shot"
        shutil.copyfile(shot, out_sheet)
    elif kind[0] == "preview":
        if side == "jp":
            step = kind[1]
            code, msg = run_cmd([EMU, rom, "--out", work_dir, "--script", "tools/debug/warp.lua",
                                 "--var", f"SCENE='s{step}'", "--script", "tools/debug/shot_at.lua",
                                 "--var", "SHOT_FRAMES='2520,2900'", "--frames", "3200"])
            if code:
                return name, side, code, msg
            shots = sorted(work_dir.glob("f[0-9]*.png"))
            code, msg = make_sheet(shots, out_sheet, div=1, cols=2)
        else:
            step = kind[1]
            code, msg = run_cmd([EMU, rom, "--out", work_dir, "--script", "tools/debug/warp.lua",
                                 "--var", f"SCENE='s{step}'", "--script", "tools/debug/subs_tour.lua",
                                 "--var", "PREVIEW_TITLE_AT=2520", "--frames", "6000"])
            if code:
                return name, side, code, msg
            shots = sorted(work_dir.glob("f[0-9]*.png"))
            # Drop any shot taken after the preview step ended (e.g. the following save screen)
            if (work_dir / "log.txt").is_file():
                lines = (work_dir / "log.txt").read_text(errors="replace").splitlines()
                end_f = next((int(l.split()[3]) for l in lines if l.startswith("STEP ") and int(l.split()[1]) > step), None)
                if end_f:
                    shots = [p for p in shots if int(p.stem[1:]) < end_f]
            chunks = [shots[i:i + 4] for i in range(0, len(shots), 4)]
            for k, ch in enumerate(chunks, 1):
                target = out_sheet if k == 1 else tour_dir / f"{name}_{k}.png"
                code, msg = make_sheet(ch, target, zoom=2, cols=2)
                if code:
                    break
    elif kind[0] == "sub_event":
        if side == "jp":
            return name, side, 0, "skipped jp"
        _, step, frames, mash = kind
        code, msg = run_cmd([EMU, rom, "--out", work_dir, "--script", "tools/debug/warp.lua",
                             "--var", f"SCENE='s{step}'", "--script", "tools/debug/subs_tour.lua",
                             "--mash", str(mash), "--mash-key", "circle", "--frames", str(frames)])
        if code:
            return name, side, code, msg
        shots = sorted(work_dir.glob("f[0-9]*.png"))
        code, msg = make_sheet(shots[:8], out_sheet, div=1, cols=2)
    elif kind[0] == "menu":
        m = kind[1]
        code, msg = run_cmd([EMU, rom, "--out", work_dir, "--script", "tools/debug/warp.lua",
                             "--var", f"SCENE='m_{m}_b5_2'", "--frames", "90000", *cover_flag])
        shot = work_dir / "final.png"
        if code or not shot.is_file():
            return name, side, code or 1, msg or "no shot"
        shutil.copyfile(shot, out_sheet)
    elif kind[0] == "shot_step":
        _, step, at = kind
        code, msg = run_cmd([EMU, rom, "--out", work_dir, "--script", "tools/debug/warp.lua",
                             "--var", f"SCENE='s{step}'", "--script", "tools/debug/shot_at.lua",
                             "--var", f"SHOT_AT={at}", "--frames", str(int(at) + 200), *cover_flag])
        shot = work_dir / f"f{int(at):06d}.png"
        if code or not shot.is_file():
            return name, side, code or 1, msg or "no shot"
        shutil.copyfile(shot, out_sheet)
    elif kind[0] == "credits":
        step = kind[1]
        code, msg = run_cmd([EMU, rom, "--out", work_dir, "--script", "tools/debug/warp.lua",
                             "--var", f"SCENE='s{step}'", "--shot-every", "1200", "--frames", "18500"])
        if code:
            return name, side, code, msg
        shots = [p for p in sorted(work_dir.glob("f[0-9]*.png")) if int(p.stem[1:]) >= 3600]
        for k, ch in enumerate([shots[i:i + 3] for i in range(0, len(shots), 3)], 1):
            if ch:
                target = tour_dir / f"credits_{k}.png"
                code, msg = make_sheet(ch, target, zoom=2, crop="40,0,240,240", cols=1)
                if code:
                    break
    elif kind[0] == "view":
        _, win, crop, specs = kind
        extra = ["--build", "en", "--window", str(win)] if side == "en" else ["--window", str(win)]
        code, msg = run_cmd(["tools/debug/view.py", *extra, "--out", str(work_dir), *specs])
        if code:
            return name, side, code, msg
        shots = sorted(work_dir.glob("v*.png"))
        code, msg = make_sheet(shots, out_sheet, zoom=2, crop=crop, cols=2)

    # Preserve EN text-coverage log for textcover.py
    if side == "en" and (work_dir / "log.txt").is_file():
        cov_dir = ROOT / "work/qa/cover" / f"tour_{name}"
        cov_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(work_dir / "log.txt", cov_dir / "log.txt")
    return name, side, code, msg


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--side", choices=("en", "jp", "both"), default="both")
    ap.add_argument("--only", help="comma-separated job ids")
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    jobs = build_jobs()
    if a.only:
        want = set(a.only.split(","))
        jobs = [j for j in jobs if j[0] in want]
    sides = ("en", "jp") if a.side == "both" else (a.side,)
    tasks = [(j, s) for s in sides for j in jobs]
    bad = 0
    with ThreadPoolExecutor(a.jobs) as pool:
        for name, side, code, msg in pool.map(lambda t: run_one(*t), tasks):
            status = "ok" if code == 0 else f"FAIL ({code})"
            print(f"[{side}] {name}: {status}" + (f"\n  {msg}" if code else ""), flush=True)
            bad |= bool(code)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
