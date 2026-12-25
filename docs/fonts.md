# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `DATA/SYS/FONTS.BIN` (on the disc) | the game's own 6x11 letters | the game's | the patch carries only the bytes changed below | all text drawn by the game | `tools/font.py`: "." is two pixels wide, ":" lowered to rows 5 and 8, '"' straightened, 5C (a yen sign) is an em dash; the tilde is used from 7F; a width per letter is computed from the ink; also drawn into the staff roll and the level-up name tags |
| `fonts/LiberationSerif-Bold.ttf`, `LiberationSerif-Regular.ttf`, `LiberationSans-Regular.ttf` | https://github.com/liberationfonts/liberation-fonts, 2.x | SIL OFL 1.1 (`fonts/Liberation-OFL.txt`) | yes (drawn pixels only) | `tools/gfx_en.py`: chapter cards and "The End" (Serif Bold), "Next Episode" (Serif Regular), "SUNRISE" on the title (Sans) | none |
