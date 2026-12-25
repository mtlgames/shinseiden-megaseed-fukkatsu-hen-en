"""Marker text: every string shows its own id and fills its box, with the codes of the Japanese in their places.

Used by `tools/build.py --marker`. A string that shows no id in the game, or shows Japanese, was missed by the extractor.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import entext

FILLER = "The quick brown fox jumps over the lazy dog while Major Watson waves and jogs by. ".split()
NAME = "Commander Watson"       # as wide as the longest speaker label is likely to be


def fill(start, px, limit=None):
    """start, then filler words up to px (exactly: the last word is cut, then i's and full stops)."""
    text, k = start, 0
    while True:
        more = text + (" " if text else "") + FILLER[k % len(FILLER)]
        if sum(entext.char_px(c) for c in more) > px:
            break
        text, k = more, k + 1
    left = px - sum(entext.char_px(c) for c in text)
    while left >= 2:
        c = "e" if left >= 7 else "." if left == 3 else "i"
        text += c
        left -= entext.char_px(c)
    return text


def script_text(entry, window):
    """Same codes as the Japanese; the first run holds the id, each run that ends a line fills it."""
    toks, out = [], []
    for name, raw in entext_tokens(entry["jp"]):
        if name is None and toks and toks[-1][0] is None:
            toks[-1] = (None, toks[-1][1] + raw)
        else:
            toks.append((name, raw))
    label, first = f"[{entry['id']}]", True
    x = 0
    for k, (name, raw) in enumerate(toks):
        if name is None:
            if k and toks[k - 1][1] == "{color:0E}" and entry["speaker"]:
                out.append(NAME)
                x += sum(entext.char_px(c) for c in NAME)
                continue
            if not raw.strip(" \u3000"):
                out.append(" " * len(raw))
                x += 3 * len(raw)
                continue
            lead = " " if raw.startswith(" ") else ""
            ends = k + 1 < len(toks) and toks[k + 1][0] in ("br", "nl", "page", "pause")
            room = entext.DIALOGUE - x - 3 * len(lead)
            start = label if first else ""
            # a string that just ends shares its line with the next one
            text = fill(start, room) if ends and room > 90 else (start or "fox") + " "
            first = False
            out.append(lead + text)
            x += 3 * len(lead) + sum(entext.char_px(c) for c in text)
        else:
            out.append(raw)
            if name in ("nl", "br", "page", "clear"):
                x = 0
    return "".join(out)


def entext_tokens(jp):
    """entext.tokens works on Japanese too: it only splits codes from letters."""
    return entext.tokens(jp)


def exe_text(entry, limit=None):
    """[offset] at the width of the Japanese line, with its number formats kept in order and its codes in place.

    "" for a string that is English already."""
    if not re.search(r"[^\x20-\x7e]", re.sub(r"\{\w+(:\w+)?\}", "", entry["jp"])):
        return ""
    off = int(entry["offset"], 16)
    if limit:   # copied by the code byte for byte: {prop}, the id, the end
        return f"{off:X}"[:limit - 2] + "{end}"
    out = []
    label = f"{off:X}"
    for name, run in runs(entry["jp"]):
        if name is not None:
            out.append(run)
            continue
        if not re.search(r"[^\x20-\x7e]", run):
            out.append(run)
            continue
        cells = sum(1 if ord(c) < 0x7F else 2 for c in re.sub(r"%[0-9.]*[a-zA-Z]", "", run))
        formats = entext.conversions(run)
        if entry["box"] in ("weapon_stat", "status_panel"):     # written into a small buffer: insert.BUFFERS
            cells = 0
        text = fill(label, max(cells * 6 - 3 * len(formats), 1)) if label else "fox"
        label = ""
        out.append((" " if run.startswith(" ") else "") + text + "".join(" " + f for f in formats))
    return "".join(out)


def runs(jp):
    out = []
    for name, raw in entext.tokens(jp):
        if name is None and out and out[-1][0] is None:
            out[-1] = (None, out[-1][1] + raw)
        else:
            out.append((name, raw))
    return out
