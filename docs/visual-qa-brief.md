# Visual-QA reviewer brief - Shinseiden Megaseed: Fukkatsu-hen (PS1)

You review contact sheets from the English translation's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original ROM's sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text. Where text is small, zoom into it with
  `python -X utf8 $SKILL/scripts/sheet.py SHEET.png --crop x,y,w,h --zoom 3 --out <scratch>/<your chunk>/crop.png` and read that.
- When something looks wrong, check the paired JP reference sheet (`EN|JP` pair). If the original shows the same thing,
  it is the game's own behaviour: `ok`, with a note.
- Check Yes/No prompts, selection boxes, menu rows and bubbles carefully for clipping, overlap, and alignment.

## Judge
An `issue` is any of:
- Japanese still visible (except the standing non-bugs listed below);
- text overflowing a box, clipped by a frame, overlapping borders, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a chapter card, a preview title;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-word across lines, a page ending mid-sentence awkwardly, a stub one-word last line;
- an empty box where text belongs, or missing/garbled subtitles;
- a cursor or icon covering a letter; two choices joined on one line; a page whose first row is blank; text left over from the previous entry or screen; a credits or list line cut off at a page edge; Japanese pixels left beside English;
- a name or term that differs from `glossary.md`.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok` (do NOT flag these):
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a map or scene still loading after a warp, or brief black fade frames between scenes/cards;
- anything identical in the original's JP sheet;
- the main title logo `神聖伝メガシード -復活編-` (kept Japanese per `docs/decisions.md` D5 because no official English logo exists; `SUNRISE` below it MUST be English);
- a paler pixel on the right side of letters in the right half of a window (original PS1/emulator rendering, `docs/re/engine.md`);
- the developers' debug menus (behind a hidden button code, kept Japanese per `docs/decisions.md` D10);
- the title-screen Banpresto logo and `PUSH START` / `BANPRESTO 1997` (already English in the original);
- portrait/map art drawn on top of or behind UI borders identically to the original;
- horizontal transition wipes mid-animation between two preview clips, and the tiny expanding square at screen centre as the preview clip opens over `Next Episode` (original preview animation);
- normal dialogue sentence endings wrapping onto the last line (only flag broken mid-word splits or tiny orphan stubs under 4 chars mid-sentence).

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
