# Story reviewer brief - Shinseiden Megaseed: Fukkatsu-hen (PlayStation)

You read one chapter of a Japanese->English fan translation straight through, in story order, the way a player meets it,
judging what a review line by line can't see. Read-only: no edits, no git, no subagents. Your final message is the report.

## What you get
- The chapter: every string in story order, `>> id | speaker | Japanese` with its English on the next line, to the last
  line `## END - N entries`. Codes in braces are the game's. A box is split into up to 4 strings that the build joins, so
  a sentence may run through them. Battles (ids `BTL...`) end with one defeat quote per character, out of context. Two
  versions of a scene can stand one after the other (the synopsis says where): don't read them as one sequence.
  "Spoken lines" is no chapter but the subtitles of the recorded speech, clip by clip: the opening movie (`OPF`), the
  preview of each chapter (`Y00..`, `Y01..`) and single voiced lines (`T..`). There each string is one subtitle, at most 80
  letters, shown while its Japanese is spoken: a sentence may run on into the next, and a replacement has to keep to its
  own part of it. Check accuracy there too, and that each line fits its speaker.
- A tool checks the spaces where two strings meet on one line, the codes and the widths: don't report those.
- The synopsis, the voice table (style reference) and the glossary.

## Judge, across the whole chapter
- Continuity: each line follows from the one before; setups, callbacks and echoes are kept; who knows what stays
  coherent; nothing gives a later reveal away early.
- Voice: each character sounds like the same person all chapter and matches their row; how they address others is stable.
- Emotion: anger, fear, grief and comedy are as strong as the Japanese; a running gag keeps its punchline.
- Accuracy only where a line breaks one of the above. Do not report taste or synonyms: fewer, certain findings.

## Report
### Issues
#### Critical (continuity break, reveal given away, wrong speaker)
#### Important (voice drift or flattened, emotional beat lost, setup or callback dropped, joke dead)
#### Minor (deferred to the polish pass)
One line each, exactly: `- <id> | <problem in a few words> | <full replacement English for that string, without the codes
around it, {pause} kept>`. Write "none" under an empty heading.
### Assessment
`ok` (no Critical or Important) or `issue`, then one sentence.
Entries read: N
