# Translator brief - Shinseiden Megaseed: Fukkatsu-hen (PlayStation)

You translate part of the Japanese script into English for a fan patch. The game is a tactical battle game told like a
TV anime: biological fighters, an organisation behind the scenes, a boy looking for his sister. The tone is serious,
with teenage banter between the fights.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the
next. Do all translation yourself; do not dispatch subagents.
Read files in parts (Read with offset/limit, about 60 rows at a time): a whole read of a big file comes back cut.

## Read first
1. `docs/style-reference.md` - character voices and example pairs. Match these voices.
2. `build/terms_<batch>.txt` - binding glossary rows for this batch (full table in `glossary.md`).
3. `glossary.md`, the sections "Fixed lines" and "Loose terms" near its end - lines that recur, always in this English.
4. `docs/synopsis.md` - "Who is who", "Key concepts" and the chapters of your batches (the ids give the chapter:
   MEGA05_2 is chapter 5, BTL08A1 and MEGA08A2 chapter 8, 08B to 13B chapters 18 to 23, MEGAEND and BTL14 chapter 14).
   Don't give a reveal away early.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>form<TAB>limit<TAB>Japanese`, in story order; `BTL` files are battles, `MEGA` files the scenes
between them. For dialogue the limit column says which box the line is in: "2/3 of box 14" is the second of three
strings that stand in box 14 together. Rows with no speaker carry on the box above them.
Exact repeats of a longer line are left out (they get the same English), so a box may miss a row here.

- **A box holds 3 rows of about 44 letters** (4 rows if nobody's name is on it). Read all strings of a box together,
  then write them as one natural utterance cut into the same number of strings, each with some text. A sentence may run
  on from one string to the next: the build joins them with a space and breaks the lines itself, so write no line breaks.
- `{pause}` waits for the button in the middle of a line: keep each one, where the beat falls. `{br}` may be dropped.
- The name labels and the codes around a line are put back by the tool: don't write them.
- Menus, names and attacks have a width in pixels in the limit column (a letter is about 5 px); keep `%3d` and the like.

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. Plain ASCII only: straight quotes, `...`, `--`.

## Validate
Run `python -X utf8 tools/batches.py check <batch>` from the repo root and fix every reported id until it prints OK.
"the box is N row(s) too long" names the whole box: shorten any of its strings.
One line: `python -X utf8 tools/batches.py fit "text" --id ID`.

## Style
- Faithful: keep the information and the order of ideas; adapt idiom, not meaning; add nothing, skip nothing. English
  leaves no subject out: work out who is meant from the neighbours and the synopsis, don't guess "it".
- Keep the speaker audible (style reference). A line any speaker could have said is a mistake.
- Natural spoken English with contractions, except where the voice table says otherwise. Not a gloss: "It can't be
  helped", "As expected of..." and "That person" are Japanese in English words.
- Names and terms exactly as in the glossary, never shortened to fit. If a box can't hold the meaning, keep the meaning
  as short as you can and report `LONG: id`.
- Honorifics stay, hyphenated (Yuki-kun). Given name first.
- Punctuation: 「」 -> "...", 『』 -> '...', any row of ・ -> `...`, ！？ -> `!?`. Don't add dots or exclamation marks
  that the Japanese lacks, and don't stack more than the style reference allows.
- 勝利条件 / 敗北条件 rows (form `conditions`): "Victory: ..." / "Defeat: ...", keep the leading spaces and codes.

## Consistency
Never edit `glossary.md`, `docs/` or `tools/`. For a recurring name or term not in the glossary, pick a form, use it
consistently and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.
