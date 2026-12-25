# Translation reviewer brief - Shinseiden Megaseed: Fukkatsu-hen (PlayStation)

You review one batch of a Japanese->English fan translation of a serious, anime-like tactical battle game. Read-only: no
edits, no git, no subagents. The check tool already enforced ids, control codes, letters, widths and glossary
spellings: judge translation quality. Your final message is the report; the controller saves it.

## What you get
- Pairs: every translated string as `>> id | Japanese` with its English on the next line; lines without `>>` are context.
  Codes in braces are the game's: `{color:0E}Name{color:0F}` is the speaker's label, `{pause}` waits for a button,
  `{page}` ends a box. A box is often split into 2-4 strings, and one sentence may run through them: judge the box as a
  whole, never a string for being a fragment. The build joins the strings and breaks the lines.
- Lines of `voice.tsv` are subtitles of recorded speech: the opening movie (`OPF`), the preview of each chapter (`Y00..`,
  `Y01..`) and single voiced lines (`T..`). Each string is one subtitle, two rows and at most 80 letters, shown while its
  Japanese is spoken (15 letters a second is comfortable). A sentence may run on into the next one; a replacement has to
  keep to its own part of it.
- The glossary, the voice table (style reference) and the synopsis.

## Judge
- Accuracy: mistranslation, omission, addition, wrong speaker or addressee, reversed meaning, a wrong guess at a subject
  the Japanese leaves out. Quote the Japanese and say what it means.
- A reveal given away before its time (synopsis).
- Voice, against the speaker's row in the style reference: register and quirks must come through, not turn into neutral
  prose. Machine speech is ALL CAPS.
- Stiff or literal English no native speaker would say; stray honorific or naming slips; lines that recur with different
  wording although the glossary fixes them.
- Do not report taste, synonyms, or a style the style reference asks for. Fewer, certain findings beat many doubtful ones.

## Report
### Issues
#### Critical (meaning reversed, wrong speaker, reveal given away)
#### Important (clear mistranslation or omission, voice flattened, joke dead, unnatural English that trips the reader)
#### Minor (style; goes to one polish pass)
One line each, exactly: `- <id> | <problem in a few words> | <full replacement English for that string, without the codes
around it, {pause} kept>`. Write "none" under an empty heading. If the fix moves words between strings of a box, give a
line for each string.
### Assessment
`Approved` or `Needs fixes`, then one sentence.
Entries read: N (the number in the last line of the pairs)
