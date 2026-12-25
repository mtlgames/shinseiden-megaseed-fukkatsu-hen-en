"""The review agent (docs/decisions.md D8) listens to the voice files: what is said, when, and by what kind of voice.

    python -X utf8 tools/listen.py [NAME ...]    # work/voice/NAME.wav (tools/voices.py) -> work/voice/heard/NAME.tsv

With no names: every clip of script/voice.tsv that has no answer yet. Rows: start, end, Japanese, one per phrase between two
pauses. It isn't shown the transcript in script/voice.tsv, so the two can be compared. Each row's times are checked against
the sound itself: a phrase that starts in silence, or sound that no phrase covers, is printed.
"""
import re
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import review
import voice_uses
from skill import SCRIPTS

VOICE = ROOT / "work/voice"
OUT = VOICE / "heard"
ASK = """Listen to the audio file work/voice/{name}.wav ({length:.2f} s of Japanese speech from the PlayStation game
Shinseiden Megaseed: Fukkatsu-hen, 16 kHz mono). Open no other file.
Write down exactly what is said, to the last word, one row per phrase between two pauses of the speaker, with the times in
seconds at which its first sound starts and its last sound ends (without the echo). Mark a word you are not sure of with
(?) after it. Names in this game: ユウキ ルマ ミユ セイ ユイ ゼグ マリィ エディ ジーン バイドナー バイオファイター
メガシード メイザース アルマ ブレスオー リグナ キカン ミン ミューソルジャー ワトソン ベクター.
Answer with these rows and nothing else, "|" between the columns:
VOICE | sex, age and kind of voice in a few words (robot, echo, loudspeaker...); more than one speaker: say which rows
<start> | <end> | <Japanese>
### Assessment
done, or CANNOT HEAR if you can't listen to audio files."""
ROW = re.compile(r"^\W*(\d+(?:\.\d+)?)\s*\|\s*(\d+(?:\.\d+)?)\s*\|\s*(.+?)\s*\|?$")


def spoken(name, floor_db=-35, gap=0.25):
    """([(start, end)] of the sound louder than floor_db, split at silences of `gap` seconds or more; the length)."""
    with wave.open(str(VOICE / f"{name}.wav")) as f:
        rate = f.getframerate()
        sound = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(np.float32) / 32768
    step = rate // 100
    loud = np.abs(sound[:len(sound) // step * step].reshape(-1, step)).max(1) > 10 ** (floor_db / 20)
    out = []
    for k in np.nonzero(loud)[0]:
        t = k / 100
        if out and t - out[-1][1] < gap:
            out[-1][1] = t + 0.01
        else:
            out.append([t, t + 0.01])
    return [(a, b) for a, b in out if b - a > 0.05], len(sound) / rate


def rows(name):
    """[(start, end, Japanese)] the agent heard."""
    text = (OUT / f"{name}.md").read_text(encoding="utf-8")
    return [(float(m[1]), float(m[2]), m[3]) for line in text.splitlines() if (m := ROW.match(line.strip()))]


def one(name):
    parts, length = spoken(name)
    report = OUT / f"{name}.md"
    for _ in range(2):
        subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/review_agent.py", review.AGENT, "--out", str(report)],
                       cwd=ROOT, text=True, encoding="utf-8", errors="replace", capture_output=True,
                       input=ASK.format(name=name, length=length))
        if report.is_file() and rows(name):
            break
    else:
        return f"{name}: no usable answer"
    heard = rows(name)
    (OUT / f"{name}.tsv").write_text("".join(f"{a:.2f}\t{b:.2f}\t{jp}\n" for a, b, jp in heard), encoding="utf-8",
                                     newline="\n")
    odd = [f"{a:.2f} starts in silence" for a, _, _ in heard if not any(x - 0.4 <= a <= y for x, y in parts)]
    odd += [f"sound at {x:.2f}-{y:.2f} has no words" for x, y in parts
            if y - x > 0.6 and not any(a < y and b > x for a, b, _ in heard)]
    return f"{name}: {len(heard)} phrases" + "".join(f"\n  {x}" for x in odd)


def clip(path, channel):
    return f"{Path(path).stem}_{int(channel):02d}"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    names = sys.argv[1:] or [n for n in dict.fromkeys(clip(f, ch) for f, ch, *_ in voice_uses.table())
                             if not (OUT / f"{n}.tsv").exists()]
    bad = 0
    with ThreadPoolExecutor(review.AT_ONCE) as pool:
        for line in pool.map(one, names):
            print(line, flush=True)
            bad += "no usable" in line
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
