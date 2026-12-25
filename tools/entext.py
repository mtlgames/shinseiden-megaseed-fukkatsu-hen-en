"""English text: encode it, measure it in pixels, break its lines. Shared by the build, the lint and the marker build.

English is written with the same codes as the Japanese ({color:0E}, {nl}, {indent}, {br}, {pause}, {page}, {end}).
Lines need no {br}: Page breaks them at word gaps. Boxes and their widths: docs/boxes.tsv, docs/re/engine.md.
"""
import re
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import font
from tbl import TOKEN, Table

DIALOGUE = 232      # px: the box is 240 wide, the page arrow stands on the last 8 of the bottom row
DIALOGUE_ROWS = 4   # the name line included; a fifth row scrolls the first one away
PROP = "{prop}"
INLINE = ("color", "wait", "prop", "fixed", "pause", "end")    # codes that don't move the cursor
# Boxes whose lines are broken by the build: (px, rows). The others hold single lines: docs/boxes.tsv has their widths.
WRAPPED = {"dialogue": (DIALOGUE, DIALOGUE_ROWS), "conditions": (DIALOGUE, DIALOGUE_ROWS), "turn_banner": (DIALOGUE, 4),
           "gameover": (DIALOGUE, 4), "memcard_msg": (240, 2)}


@lru_cache(None)
def table():
    return Table.load(ROOT / "tbl/en.tbl")


@lru_cache(None)
def spans():
    return font.spans()


def tokens(text):
    """[(name, raw)] for codes, [(None, char)] for letters."""
    out, i = [], 0
    while i < len(text):
        m = TOKEN.match(text, i)
        if m:
            out.append((m[1] or "raw", m[0]))
            i = m.end()
        else:
            out.append((None, text[i]))
            i += 1
    return out


def char_px(ch, prop=True):
    code = table().enc.get(ch)
    if code is None:
        raise ValueError(f"no letter for {ch!r}")
    if len(code) == 2:
        return font.WIDE
    return spans()[code[0]][1] if prop and code[0] <= font.LAST else font.CELL


def line_px(text, prop=True):
    """Pixel width of each line of the text, codes left out."""
    lines = [0]
    for name, raw in tokens(text):
        if name in ("nl", "br"):
            lines.append(0)
        elif name == "prop":
            prop = True
        elif name == "fixed":
            prop = False
        elif name is None:
            lines[-1] += char_px(raw, prop)
    return lines


def encode(text, prop=True):
    """Bytes for the game. Proportional text gets its {prop} code in front."""
    has_letters = any(name is None for name, _ in tokens(text))
    if prop and has_letters and not text.startswith((PROP, "{fixed}")):
        text = PROP + text
    return table().encode(text)


class Page:
    """Breaks lines through the strings of one window, which can share lines and pages.

    add(text) returns the text with {br} put at the word gaps where a line would pass the edge. It also:
    - starts the hanging indent after the space that opens a paragraph, so the second line stands under the first;
    - puts {pause} before a break that would scroll away a row the player has had no time to read.
    """

    def __init__(self, limit=DIALOGUE, rows=DIALOGUE_ROWS):
        self.limit, self.rows = limit, rows
        self.paused = 0     # rows scrolled off only after an added pause: the lint reports these pages
        self.clear()

    def clear(self):
        self.x = self.indent = 0
        self.gap = False    # the last thing drawn on this line is a space, in this string or the one before
        self.fresh = True   # the game ignores the first line break after a clear
        self.unread = 1     # rows with words since the last wait, this one included
        self.words = False  # this row holds more than dots

    def newline(self, out, code):
        if self.fresh:
            self.fresh = False
        else:
            if self.unread >= self.rows and self.words:
                out.append("{pause}")
                self.paused += 1
                self.unread = 1
            self.unread += self.words   # a row of dots is a silence that scrolls by, as in the original
        self.words = False
        out.append(code)
        self.x = self.indent if code == "{br}" else 0
        if code == "{nl}":
            self.indent = 0

    def add(self, text):
        out, toks = [], tokens(text)
        hang = "{indent}" not in text and "{nl} " in text
        k = 0
        while k < len(toks):
            name, raw = toks[k]
            if name is None and raw == " ":
                out.append(raw)
                self.x += char_px(raw)
                self.gap = True
                k += 1
                if hang and out[-2:] == ["{nl}", " "]:
                    out.append("{indent}")
                    self.indent, self.gap = self.x, False
                self.fresh = False
            elif name is None:
                word = ""
                while k < len(toks) and toks[k][0] is None and toks[k][1] != " ":
                    word += toks[k][1]
                    k += 1
                wide = sum(char_px(c) for c in word)
                whole, j = wide, k      # the word goes on behind a code: {color:0E}Name{color:0F}'s
                while j < len(toks) and (toks[j][0] in INLINE or toks[j][0] is None and toks[j][1] != " "):
                    whole += char_px(toks[j][1]) if toks[j][0] is None else 0
                    j += 1
                if self.x + whole > self.limit and self.gap and self.x > self.indent:
                    while out and out[-1] == " ":
                        out.pop()
                    self.fresh = False
                    self.newline(out, "{br}")
                out.append(word)
                self.x += wide
                self.words = self.words or bool(word.strip("."))
                self.fresh = self.gap = False
            else:
                self.gap = self.gap and name in INLINE
                if name in ("nl", "br"):
                    self.newline(out, raw)
                else:
                    out.append(raw)
                    if name in ("page", "clear"):
                        self.clear()
                    elif name == "pause":
                        self.unread = 1
                    elif name == "indent":
                        self.indent = self.x
                k += 1
        return "".join(out)


def glued(texts):
    """[k]: texts[k] and the text after it draw on one line, a new word or sentence starts there and no space stands
    between them ("But" + "this" comes out as "Butthis"). texts: one page as Page laid it out."""
    out, before = [], None      # before: (number, its last thing drawn)
    for k, text in enumerate(texts):
        drawn = [raw if name is None else "\n" for name, raw in tokens(text)
                 if name is None or name in ("nl", "br", "page", "clear")]
        if not drawn:
            continue
        if before and not before[1].isspace() and re.match(r"\.*[\w\"']", "".join(drawn)):
            out.append(before[0])
        before = k, drawn[-1]
    return out


def conversions(text):
    """The printf conversions, in order: English must keep them."""
    return re.findall(r"%[-0-9.]*[a-zA-Z%]", text)
