"""Story order of the scripts, and the codes around a line that translators never see (used by tools/batches.py).

    python -X utf8 tools/story.py              # chapters and their scripts, in story order
    python -X utf8 tools/story.py read DIR     # the whole story as plain text, one file per chapter
"""
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import flow
import insert
import msb
import tbl

SCENES = ROOT / "tools/debug/scenes.tsv"
SPEAKERS = ROOT / "docs/speakers.tsv"   # Japanese name label, English name label
HEAD = re.compile(r"(?:\{clear\})?(?:\{color:0E\}([^{}]*)\{color:0F\}\{nl\} ?)?(?:\{indent\})?")
TAIL = re.compile(r"(?:\{(?:page|br|pause|nl|end)\})+$")
DOTS = re.compile(r"[・　 。、！？!?…]*")
MARKS = str.maketrans({"・": ".", "　": " ", "。": ".", "、": ",", "！": "!", "？": "?", "…": "..."})


@lru_cache(None)
def order():
    """[(chapter, [script names])]. The flow table names event scripts by resource id (1200 is the first MEGA file) and
    battles by number (0 is the first BTL file); a chapter card opens each chapter."""
    every = sorted(p.stem for p in (ROOT / "script/macro").glob("*.json"))
    events, battles = ([n for n in every if n.startswith(k)] for k in ("MEGA", "BTL"))
    # battles 14-26 are route A's (08A1..13A3), 27-39 route B's
    battles.sort(key=lambda n: (0 if n < "BTL08" else 3 if n > "BTL14" else 1 if n[5] == "A" else 2, n))
    chapters, before, after_preview = [], [], False
    for line in SCENES.read_text(encoding="utf-8").splitlines():
        cells = line.split("\t")
        if not re.fullmatch(r"s\d+", cells[0]):
            continue
        what = cells[-1].lstrip("# ").strip()
        if m := re.fullmatch(r"chapter card (\d+)", what):
            chapters.append((int(m[1]), before))
            before, after_preview = [], False
        elif m := re.fullmatch(r"(event script|battle) (\d+)", what):
            name = events[int(m[2]) - 1200] if m[1] == "event script" else battles[int(m[2])]
            # an event between the preview and the next card belongs to the next chapter
            (before if after_preview else chapters[-1][1]).append(name)
        after_preview = after_preview or what.startswith("next-episode preview")
    placed = {n for _, names in chapters for n in names}
    for name in every:      # MEGA01_6: no step of the game runs it; keep it beside the script before it
        if name not in placed:
            names = next(names for _, names in chapters if every[every.index(name) - 1] in names)
            names.insert(names.index(every[every.index(name) - 1]) + 1, name)
    return chapters


def places():
    """{script name: place in the story}"""
    return {name: n for n, name in enumerate(n for _, names in order() for n in names)}


@lru_cache(None)
def speakers():
    if not SPEAKERS.exists():
        return {}
    rows = (line.split("\t") for line in SPEAKERS.read_text(encoding="utf-8").splitlines() if line and line[0] != "#")
    return {r[0]: r[1] for r in rows}


def cut(entry):
    """(head, body, tail) of a dialogue line's Japanese; other text is all body."""
    jp = entry["jp"]
    if entry["id"] == "BTL07_1:0037":   # the one name the developers left without its colour codes
        jp = jp.replace("ブレスオー{nl}", "{color:0E}ブレスオー{color:0F}{nl}", 1)
    if entry.get("box") != "dialogue":
        m = re.search(r"\{end\}$", jp)
        return "", jp[:m.start()] if m else jp, m[0] if m else ""
    head = HEAD.match(jp)
    rest = jp[head.end():]
    tail = TAIL.search(rest)
    at = tail.start() if tail else len(rest)
    return head[0], rest[:at], rest[at:]


def wrap(entry, body):
    """The translator's English with the line's own codes and the speaker's English name put back."""
    head, _, tail = cut(entry)
    m = HEAD.match(head)
    if m[1]:
        name = speakers().get(entry["id"]) or speakers().get(m[1])
        if name is None:
            raise SystemExit(f"{entry['id']}: no English for the speaker {m[1]!r} in {SPEAKERS.name}")
        head = head[:m.start(1)] + name + head[m.end(1):]
    return head + body + tail


def unwrap(entry, en):
    """The other way round: the English without the codes a translator doesn't write."""
    if entry.get("box") == "dialogue":
        en = en[HEAD.match(en).end():]
        return TAIL.sub("", en)
    return re.sub(r"\{end\}$", "", en)


def plain_marks(entry):
    """The English of a line that is only dots and marks, else None: nobody has to translate those."""
    _, body, _ = cut(entry)
    text = tbl.TOKEN.sub("", body)
    if entry.get("box") != "dialogue" or not text.strip("　 ") or not DOTS.fullmatch(text):
        return None
    parts = re.split(r"(\{[^}]*\})", body)
    return "".join(p if p.startswith("{") else marks(p) for p in parts)


def marks(text):
    """A row of dots is an ellipsis, a single one stays a dot (the scripts draw rows of dots downwards)."""
    out = re.sub(r"・{2,}", "・・・", text).translate(MARKS)
    return re.sub(r"[!?]{2,}", lambda m: "!?" if len(set(m[0])) > 1 else m[0][:3], out)


@lru_cache(None)
def pages(name):
    """{string number: (window, page)}"""
    return flow.walk(msb.scripts()[name].read_bytes())


def read(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for n, (chapter, names) in enumerate(order(), 1):
        out = []
        for name in names:
            out.append(f"## {name}")
            last = None
            for k, e in enumerate(json.loads((ROOT / f"script/macro/{name}.json").read_text(encoding="utf-8"))["entries"]):
                _, body, _ = cut(e)
                text = tbl.TOKEN.sub("", body)
                if not text.strip("　 ") or e["box"] == "turn_banner":
                    continue
                page = pages(name).get(k)
                if e["speaker"] or page != last or not out[-1] or out[-1].startswith("##"):
                    out.append((f"{e['speaker']}: " if e["speaker"] else "") + text)
                else:
                    out[-1] += "/" + text
                last = page
        (folder / f"{n:02d}_ch{chapter}.txt").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


def main():
    if sys.argv[1:2] == ["read"]:
        return read(Path(sys.argv[2]))
    for chapter, names in order():
        print(chapter, *names)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
