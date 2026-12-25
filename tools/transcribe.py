"""Japanese transcripts with times of the .wav files tools/voices.py wrote (needs faster-whisper; not part of the build).

    PYTHON -X utf8 tools/transcribe.py OUT.tsv FILE.wav ...    # rows: file, start, end, text, how unsure (0-1)
"""
import sys
import wave
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

PROMPT = "神聖伝メガシード、バイオファイター、ユウキ、ルマ、ミユ、セイ、ユイ、ゼグ、マリィ、エディ、ジーン、バイドナー、メイザース、アルマ、ブレスオー、リグナ、キカン、ミン"


def main():
    model = WhisperModel("large-v3", device="cuda", compute_type="int8_float16", local_files_only=True)
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as out:
        for path in map(Path, sys.argv[2:]):
            with wave.open(str(path)) as f:     # faster-whisper's own reader fails with av 19
                sound = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(np.float32) / 32768
            parts, _ = model.transcribe(sound, language="ja", beam_size=5, vad_filter=False, initial_prompt=PROMPT,
                                        condition_on_previous_text=False)
            for p in parts:
                out.write(f"{path.stem}\t{p.start:.2f}\t{p.end:.2f}\t{p.text.strip()}\t{p.no_speech_prob:.2f}\n")
            out.flush()


if __name__ == "__main__":
    main()
