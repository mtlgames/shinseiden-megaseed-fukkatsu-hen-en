"""The game's LZSS blocks (decoder at 80059ED4). Format notes: docs/re/graphics.md.

    python -X utf8 tools/lzss.py --check    # every block on the disc decodes to its stated size and survives re-encoding

Block: "LZSS", u32 packed size, u32 unpacked size, u32 mode (0 = stored, else packed), then the data.
Flag bits come from the top of each byte: 1 = one plain byte; 0 = a word, low 4 bits n, high 12 bits distance.
Distance > 0: copy n+3 bytes (n = 15: next byte + 18). Distance 0: n+16 plain bytes follow (n = 15: next byte + 31).
"""
import os
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "work/disc/tree/DATA"
MAGIC = b"LZSS"
MAX_COPY = 255 + 18
MAX_DIST = 0xFFF


def decode(block):
    """The unpacked bytes and how many bytes of block they used."""
    if block[:4] != MAGIC:
        raise ValueError("no LZSS magic")
    size, mode = struct.unpack_from("<II", block, 8)
    p, out = 16, bytearray()
    if mode & 7 == 0:
        return bytes(block[p:p + size]), p + size
    flags = bit = 0
    while len(out) < size:
        bit >>= 1
        if not bit:
            bit, flags = 0x80, block[p]
            p += 1
        if flags & bit:
            out.append(block[p])
            p += 1
            continue
        word = block[p] | block[p + 1] << 8
        p += 2
        n, dist = word & 15, word >> 4
        if dist:
            count = n + 3
            if n == 15:
                count = block[p] + 18
                p += 1
            if dist > len(out):
                raise ValueError("copy from before the start")
            piece = out[-dist:][:count]
            out += (piece * (count // dist + 1))[:count] if dist < count else piece
        else:
            count = n + 16
            if n == 15:
                count = block[p] + 31
                p += 1
            out += block[p:p + count]
            p += count
    if len(out) != size:
        raise ValueError("unpacked %d bytes, header says %d" % (len(out), size))
    return bytes(out), p


def encode(data, mode=3):
    """A block that decodes to data. Greedy: the bytes need not equal the original packer's."""
    items, p, seen = [], 0, {}
    while p < len(data):
        best, dist = 0, 0
        for q in reversed(seen.get(data[p:p + 3], ())):
            if p - q > MAX_DIST or p + best >= len(data):
                break
            if data[q + best] != data[p + best]:
                continue    # can't be longer than the best so far
            n = 3
            while n < MAX_COPY and p + n < len(data) and data[q + n] == data[p + n]:
                n += 1
            if n > best:
                best, dist = n, p - q
                if n == MAX_COPY:
                    break
        step = 1
        if best >= 3:
            step = best
            items.append((0, struct.pack("<H", dist << 4 | best - 3) if best < 18
                          else struct.pack("<HB", dist << 4 | 15, best - 18)))
        else:
            items.append((1, data[p:p + 1]))
        for k in range(p, p + step):
            seen.setdefault(data[k:k + 3], []).append(k)
            if len(seen[data[k:k + 3]]) > 64:
                del seen[data[k:k + 3]][0]
        p += step
    body = bytearray()
    for k in range(0, len(items), 8):
        group = items[k:k + 8]
        body.append(sum(f << (7 - j) for j, (f, _) in enumerate(group)))
        for _, raw in group:
            body += raw
    return MAGIC + struct.pack("<III", len(body), len(data), mode) + bytes(body)


def blocks(data):
    """(offset, unpacked bytes, bytes used) for every block in a file."""
    p = data.find(MAGIC)
    while p >= 0:
        raw, used = decode(data[p:])
        yield p, raw, used
        p = data.find(MAGIC, p + used)


def check_part(job):
    """Counts for every `of`-th block of one file, from block `part` on: blocks, odd size fields, blocks we pack larger,
    bytes used, bytes we would use."""
    path, part, of = job
    count = odd = grown = theirs = ours = 0
    data = path.read_bytes()
    for n, (at, raw, used) in enumerate(blocks(data)):
        if n % of != part:
            continue
        count += 1
        odd += struct.unpack_from("<I", data, at + 4)[0] not in (used - 16, used)
        new = encode(raw)
        grown += len(new) > used
        theirs += used
        ours += len(new)
        if decode(new)[0] != raw:
            raise ValueError("%s +%x: re-encoded block differs" % (path.name, at))
    return count, odd, grown, theirs, ours


def check():
    files = [p for p in DATA.rglob("*") if p.suffix in (".CHR", ".ANI", ".ENE", ".MAP")]
    files.sort(key=lambda p: -p.stat().st_size)
    # big files are shared out by block, or the largest one alone sets the time
    jobs = [(p, part, of) for p in files for of in [1 + p.stat().st_size // 100_000] for part in range(of)]
    with ProcessPoolExecutor(max(1, min(12, (os.cpu_count() or 2) - 4))) as pool:
        total = [sum(c) for c in zip(*pool.map(check_part, jobs))]
    if not total or not total[0]:
        sys.exit("no blocks found under " + str(DATA))
    print("%d blocks decode and survive re-encoding; packed size field unlike the bytes used in %d; "
          "our packing is larger in %d (%d bytes in all, the disc has %d)" % (*total[:3], total[4], total[3]))


if __name__ == "__main__":
    if sys.argv[1:] != ["--check"]:
        sys.exit(__doc__)
    check()
