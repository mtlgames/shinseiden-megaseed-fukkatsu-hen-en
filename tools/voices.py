"""Sound of the movies (STR/*.STR) and voice files (XA/*.IXA) as .wav, one per channel, for transcription.

    python -X utf8 tools/voices.py STR/OPF.STR XA/MEGA_Y00.IXA ...    # writes work/voice/<file>_<channel>.wav

The files hold 2336-byte sectors (subheader + data); ffmpeg wants them whole, so each gets its 16-byte header back.
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TREE = ROOT / "work/disc/tree"
OUT = ROOT / "work/voice"
RAW = 2336
SYNC = b"\0" + b"\xff" * 10 + b"\0"


def channels(data):
    """Numbers of the channels that carry sound, in order of appearance."""
    seen = {}
    for at in range(0, len(data), RAW):
        if data[at + 2] & 4:
            seen.setdefault(data[at + 1], data[at + 3])
    return seen


def one(job):
    path, data, channel = job
    out = OUT / f"{Path(path).stem}_{channel:02d}.wav"
    whole = bytearray()
    for n, at in enumerate(range(0, len(data), RAW)):
        if data[at + 2] & 4 and data[at + 1] == channel:
            # file number and channel are the same in both copies of the subheader; ffmpeg makes a stream per channel
            whole += SYNC + bytes((n // 4500 % 100, n // 75 % 60, n % 75, 2)) + data[at:at + RAW]
    head = b"RIFF" + (len(whole) + 36).to_bytes(4, "little") + b"CDXAfmt " + (16).to_bytes(4, "little") + bytes(16)
    head += b"data" + len(whole).to_bytes(4, "little")
    run = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "psxstr", "-i", "pipe:0", "-ac", "1", "-ar", "16000",
                          str(out)], input=head + bytes(whole), capture_output=True)
    return out.name if run.returncode == 0 else f"{out.name}: {run.stderr.decode(errors='replace')[:200]}"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = []
    for path in sys.argv[1:]:
        data = (TREE / path).read_bytes()
        found = channels(data)
        print(path, len(data) // RAW, "sectors, channels", {c: hex(k) for c, k in sorted(found.items())})
        jobs += [(path, data, c) for c in sorted(found)]
    with ThreadPoolExecutor(6) as pool:
        for line in pool.map(one, jobs):
            print(line)


if __name__ == "__main__":
    sys.exit(main())
