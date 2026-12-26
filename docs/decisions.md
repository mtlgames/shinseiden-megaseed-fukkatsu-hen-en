# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-25 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order, given name first (owner's standing answer) |
| D2 | 2026-12-25 | Romanization source for names | official art, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons (owner's standing answer) |
| D3 | 2026-12-25 | Credits | stay Japanese, translate | English (owner's standing answer) |
| D4 | 2026-12-25 | Abbreviations | engine work first (default), abbreviate | Default: full names and terms, engine work before shortening |
| D5 | 2026-12-25 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards); the original logo stays only if it has no official English version (owner's standing answer) |
| D6 | 2026-12-25 | Specs and plans | need approval, pre-approved | Pre-approved; every checkpoint too. Never `gh release create`, never change the repo's visibility: the run ends at a built and verified release zip |
| D7 | 2026-12-25 | Saves the user already has | - | None provided; build the debug tool as usual |
| D8 | 2026-12-25 | Review agent for independent reviews | claude, codex, opencode, antigravity | `antigravity:gemini-4-neon-high`, run with the skill's `scripts/review_agent.py` (harness setting; it wins over this file if it changes) |
| D9 | 2026-12-25 | English letters and line breaks (agent's choice, pre-approved) | the game's fixed 6 px letters; the same letters with their own widths; a new font | The game's letters with their own widths: about 45 letters a line instead of 38, and the look stays the game's. The build breaks lines at words, so the script files need no line codes |
| D12 | 2026-12-25 | Speech with no text: opening movie and chapter previews (agent's choice, pre-approved; the skill's default) | leave unsubtitled, burn subtitles into the movie, draw them at run time | English subtitles drawn at run time, so the patch carries no re-encoded footage. Text in `script/voice.tsv`, drawn since phase 7 (`docs/re/subtitles.md`) |
| D11 | 2026-12-25 | The original's wrong speaker labels (agent's choice, pre-approved) | copy them, correct them | Corrected where the text leaves no doubt: BTL14_2:0040 (Meysarth, not Yuki), MEGA11B3:0136 (Yui, not Miyu), MEGA13B4:0038 (Ruma, not Alma). `docs/speakers.tsv` lists them |
| D10 | 2026-12-25 | The developers' debug menus, 158 strings behind a hidden button code (agent's default, the owner may overrule) | translate, leave Japanese | Left Japanese: not part of the game, and their boxes are not measured |
| D13 | 2026-12-26 | Publish v1.0 | - | The user played the build in a human QA session, filed no reports, and asked to add screenshots, publish and clean up. Replaces D6's "never publish" for v1.0 only; a later release needs a new go-ahead |
