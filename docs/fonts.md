# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `DATA/SYS/FONTS.BIN` (on the disc) | the game's own 6x11 letters | the game's | the patch carries only the bytes changed below | all text drawn by the game | `tools/font.py`: "." is two pixels wide, 5C (a yen sign) is an em dash; the tilde is used from 7F; a width per letter is computed from the ink |
