"""Build the translated disc: build/megaseed_en.cue + .bin.

    python -X utf8 tools/build.py              # the translation
    python -X utf8 tools/build.py --identity   # no edits: exit 1 unless the image equals the dump byte for byte
    python -X utf8 tools/build.py --marker     # build/megaseed_marker.cue: every string shows its id (tools/marker.py)

Checks the dump against rom.sha1, unpacks it to work/disc/ if that is missing, then packs it again with mkpsxiso.
edits() returns the changed files. They reach the image through `source` attributes in a generated layout, so
work/disc/tree stays the original disc: never edit it.
"""
import argparse
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import check_rom

DISC = ROOT / "work/disc"
LAYOUT = DISC / "layout.xml"
CUE = ROOT / "rom/Shinseiden Megaseed - Fukkatsu-hen (Japan).cue"
MKPSXISO = ROOT / "tools/mkpsxiso/mkpsxiso-2.30-win64"
SECTOR = 2352


def tool(name, *args):
    exe = MKPSXISO / f"{name}.exe"
    if not exe.is_file():
        sys.exit(f"missing {exe.relative_to(ROOT)}: restore it with the skill's fetch_emu.py mkpsxiso --version v2.30")
    # Paths stay relative to ROOT: dumpsxiso writes the one it is given into layout.xml.
    r = subprocess.run([str(exe), *args], cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       errors="replace")
    if r.returncode:
        sys.exit(f"{name} failed ({r.returncode}):\n{r.stdout[-2000:]}{r.stderr[-2000:]}")


def unpack():
    if not LAYOUT.is_file() or not (DISC / "tree").is_dir():
        tool("dumpsxiso", "-x", "work/disc/tree", "-s", "work/disc/layout.xml", CUE.relative_to(ROOT).as_posix())


def pack(files, out):
    """Write out (.bin) and its .cue: the original disc with files ({"DATA/SYS/X.TIM": bytes}) replaced."""
    unpack()
    tree = ET.parse(LAYOUT)
    left = dict(files)
    new = DISC / "patched" / out.stem
    shutil.rmtree(new, ignore_errors=True)

    def walk(node, folder):
        for child in node:
            path = folder + child.get("name", "")
            if child.tag == "dir":
                walk(child, path + "/")
            elif child.tag == "file" and path in left:
                target = new / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(left.pop(path))
                child.set("source", target.relative_to(DISC).as_posix())

    walk(tree.find("track/directory_tree"), "")
    if left:
        sys.exit(f"not on the disc: {', '.join(sorted(left))}")
    layout = DISC / f"{out.stem}.xml"  # beside layout.xml: its paths resolve from its own folder
    tree.write(layout, encoding="utf-8")
    cue = out.with_suffix(".cue")
    out.parent.mkdir(parents=True, exist_ok=True)
    for old in (out, cue):
        old.unlink(missing_ok=True)  # a failed run must not leave the last image looking new
    tool("mkpsxiso", "-y", "-q", "-o", str(out), "-c", str(cue), layout.relative_to(ROOT).as_posix())
    if not out.is_file() or not cue.is_file():
        sys.exit(f"mkpsxiso wrote no {out.name}")


def differences(image):
    """Sector numbers where image differs from the dump; -1 first when the sizes differ."""
    dump = CUE.with_suffix(".bin")
    bad = [] if image.stat().st_size == dump.stat().st_size else [-1]
    with open(image, "rb") as new, open(dump, "rb") as old:
        at = 0
        while a := old.read(SECTOR * 4096):
            b = new.read(len(a))
            if a != b:
                bad += [at + i // SECTOR for i in range(0, len(a), SECTOR) if a[i:i + SECTOR] != b[i:i + SECTOR]]
            at += len(a) // SECTOR
    return bad


def edits(mode="en"):
    """{disc path: new bytes} for the translation, or for the marker build."""
    unpack()
    import insert  # needs the unpacked disc and capstone: --identity doesn't
    return insert.files(mode, f"megaseed_{mode}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--identity", action="store_true")
    ap.add_argument("--marker", action="store_true")
    a = ap.parse_args()
    check_rom.check()
    if a.identity:
        out = ROOT / "build/identity.bin"
        pack({}, out)
        bad = differences(out)
        print(f"identity: {len(bad)} sectors differ {bad[:20]}" if bad else "identity: byte-identical to the dump")
        return 1 if bad else 0
    mode = "marker" if a.marker else "en"
    out = ROOT / f"build/megaseed_{mode}.bin"
    pack(edits(mode), out)
    print(f"built {out.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
