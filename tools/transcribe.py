"""Japanese transcripts with times of the .wav files tools/voices.py wrote (needs faster-whisper; not part of the build).

    PYTHON -X utf8 tools/transcribe.py OUT.tsv [--model large-v3] [--words] FILE.wav ...

Rows: file, start, end, text, how unsure (0-1). --words: one row per word instead, its times and how sure (0-1): the gaps
between words are the speaker's pauses, where a subtitle may be cut. A second --model (large-v3-turbo) is the cross-check
of script/voice.tsv: nobody here can listen, so a line two models hear differently is one to look into.
On Windows: uv run --offline --python 3.12 --with faster-whisper --with nvidia-cublas-cu12 --with nvidia-cudnn-cu12 python ...
"""
import argparse
import os
import sys
import wave
from pathlib import Path

import numpy as np

for folder in sys.path:     # ctranslate2 finds the CUDA libraries of the pip packages only on PATH
    for lib in Path(folder).glob("nvidia/*/bin"):
        os.environ["PATH"] = f"{lib}{os.pathsep}{os.environ['PATH']}"
from faster_whisper import WhisperModel  # noqa: E402

PROMPT = "神聖伝メガシード、バイオファイター、ユウキ、ルマ、ミユ、セイ、ユイ、ゼグ、マリィ、エディ、ジーン、バイドナー、メイザース、アルマ、ブレスオー、リグナ、キカン、ミン"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--model", default="large-v3")
    ap.add_argument("--words", action="store_true")
    a = ap.parse_args()
    model = WhisperModel(a.model, device="cuda", compute_type="int8_float16", local_files_only=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as out:
        for path in a.files:
            with wave.open(str(path)) as f:     # faster-whisper's own reader fails with av 19
                sound = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(np.float32) / 32768
            parts, _ = model.transcribe(sound, language="ja", beam_size=5, vad_filter=False, initial_prompt=PROMPT,
                                        condition_on_previous_text=False, word_timestamps=a.words)
            for p in parts:
                rows = [(w.start, w.end, w.word, w.probability) for w in p.words] if a.words else \
                    [(p.start, p.end, p.text, p.no_speech_prob)]
                for start, end, text, sure in rows:
                    out.write(f"{path.stem}\t{start:.2f}\t{end:.2f}\t{text.strip()}\t{sure:.2f}\n")
            out.flush()


if __name__ == "__main__":
    main()
