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


def copy_word(length, dist):
    if length < 18:
        return struct.pack("<H", dist << 4 | length - 3)
    return struct.pack("<HB", dist << 4 | 15, length - 18)


def items_of(block):
    """(place in the unpacked bytes, length, flag, packed bytes, distance) for every item of a packed block."""
    size = struct.unpack_from("<I", block, 8)[0]
    p, at, flags, bit = 16, 0, 0, 0
    while at < size:
        bit >>= 1
        if not bit:
            bit, flags = 0x80, block[p]
            p += 1
        start, dist = p, 0
        if flags & bit:
            length, p = 1, p + 1
        else:
            word = block[p] | block[p + 1] << 8
            p += 2
            n, dist = word & 15, word >> 4
            length = n + (3 if dist else 16)
            if n == 15:
                length = block[p] + (18 if dist else 31)
                p += 1
            if not dist:
                p += length
        yield at, length, 1 if flags & bit else 0, bytes(block[start:p]), dist
        at += length


def still_true(data, at, length, flag, raw, dist):
    """Whether an item of another block still gives data's bytes at its place."""
    if flag:
        return data[at:at + 1] == raw
    if not dist:
        return data[at:at + length] == raw[-length:]
    return dist <= at and all(data[k] == data[k - dist] for k in range(at, at + length))


def split_to(span, data, extra):
    """Add up to `extra` items to span [(flag, raw, place, length, dist)] by taking literals off its copies."""
    k = 0
    while extra > 0 and k < len(span):
        flag, _, at, length, dist = span[k]
        if not flag and length >= 4:
            span[k:k + 1] = [(1, data[at:at + 1], at, 1, 0),
                             (0, copy_word(length - 1, dist), at + 1, length - 1, dist)]
            extra -= 1
        elif not flag and length == 3 and extra >= 2:
            span[k:k + 1] = [(1, data[i:i + 1], i, 1, 0) for i in range(at, at + 3)]
            extra -= 2
        k += 1


def encode(data, mode=3, like=None):
    """A block that decodes to data. Greedy: the bytes need not equal the original packer's.

    like: the block data was edited from (same unpacked length). Its items are kept wherever they still hold, in the
    same place among the groups of eight, so a release patch copies them from the player's disc instead of carrying
    the original art packed anew."""
    kept, order = {}, {}
    if like is not None and struct.unpack_from("<I", like, 8)[0] == len(data) and struct.unpack_from("<I", like, 12)[0] & 7:
        mode = struct.unpack_from("<I", like, 12)[0]
        for n, (at, length, flag, raw, dist) in enumerate(items_of(like)):
            if still_true(data, at, length, flag, raw, dist):
                kept[at], order[at] = (flag, raw, length), n
    starts = sorted(kept)
    items, span, p, seen, after = [], [], 0, {}, 0

    def see(lo, hi):
        for k in range(lo, hi):
            seen.setdefault(data[k:k + 3], []).append(k)
            if len(seen[data[k:k + 3]]) > 64:
                del seen[data[k:k + 3]][0]

    while p < len(data):
        if p in kept:
            if span:
                split_to(span, data, (order[p] - len(items) - len(span)) % 8)
                items += [(f, raw) for f, raw, *_ in span]
                span = []
            flag, raw, length = kept[p]
            items.append((flag, raw))
            see(p, p + length)
            p += length
            continue
        while after < len(starts) and starts[after] <= p:
            after += 1
        end = starts[after] if after < len(starts) else len(data)
        best, dist = 0, 0
        for q in reversed(seen.get(data[p:p + 3], ())):
            if p - q > MAX_DIST or p + best >= end:
                break
            if data[q + best] != data[p + best]:
                continue    # can't be longer than the best so far
            n = 3
            while n < MAX_COPY and p + n < end and data[q + n] == data[p + n]:
                n += 1
            if n > best and p + n <= end:
                best, dist = n, p - q
                if n == MAX_COPY:
                    break
        step = 1
        if best >= 3:
            step = best
            span.append((0, copy_word(best, dist), p, best, dist))
        else:
            span.append((1, data[p:p + 1], p, 1, 0))
        see(p, p + step)
        p += step
    items += [(f, raw) for f, raw, *_ in span]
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
