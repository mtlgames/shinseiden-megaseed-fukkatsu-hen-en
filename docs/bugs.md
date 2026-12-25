# Bugs

Reports and what was done. Agent playtest of 2026-12-26 on the release candidate (seven playtesters, chapters 1-14 and
18-23, both endings, suspend save and Continue, game over). Evidence under `work/playtest/`.

## Fixed

- [x] p2 step 0042, p3 step 0106, p4 step 0134: pages of five rows scroll the speaker's name away (7 pages found by a
  script, all shortened)
- [x] p3 steps 0089, 0098, p7 step 0232: one word alone on a wrapped line (the build now takes the word before it
  along, `balanced` in `tools/insert.py`; "data." and "ALMA." reworded)
- [x] p1 step 0005: "Never mind him. Get rid of him!" reads against itself (MEGA01_1)
- [x] p1 step 0006: lone full stops on the robot's scan page (MEGA01_1)
- [x] p3 step 0093: "saying is one of yours" (MEGA08A3)
- [x] p4 step 0135: the road marking 止まれ on MAP10 and MAP21 was still Japanese (redrawn as STOP, `tools/gfx_en.py`; checked in game on the battle map, see `docs/re/graphics.md` for the tile rim)
- [x] p5 s166: the broken radio's pauses showed as two periods (MEGAEND3)
- [x] p5 s152: "...AND BECAME / ALMA." (MEGA13A2)
- [x] p6 step 0192: preview subtitle "Why does Bydonor control him alone?" (Y0102:06)
- [x] p6 step 0184: "It was only me." answering "Wasn't Yuki with you?" (MEGA09B1)

## Not a bug (ruled)

- [x] p2 step 0054: green plate on the command-room wall screen: three unreadable smudges, part of the art
  (`docs/re/graphics.md`)
- [x] p4, p6, p7: empty save slots read "From Start 0:00:00": the original shows 最初から 0:00:00
- [x] p1: "You two do not have a single lead" (MEGA02): the two are on screen
- [x] p1: the battle map is black from the s5 debug state only; from the story (s2) it draws
- [x] p7: the cards of route B read "SCENE 12", "SCENE 13": the original's numbers
