"""Annotated disassembly of the game program, for reading and grepping.

    python -X utf8 tools/re_dis.py            # writes work/re/slps.dis
    python -X utf8 tools/re_dis.py 80057BEC   # prints the function that holds this address

Function starts come from jal targets and code pointers. lui + addiu/load/store pairs and gp-relative accesses are
resolved to an address, with the string there if it is text. A guess at each function's callers goes in its header.
"""
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path

import capstone

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "work/disc/tree/SLPS_009.25"
OUT = ROOT / "work/re/slps.dis"
BASE = 0x80010000
HEADER = 0x800
MEM = {"lw", "lh", "lhu", "lb", "lbu", "sw", "sh", "sb", "lwl", "lwr", "swl", "swr"}
TEXT = re.compile(rb"(?:[\x01-\x0f\x20-\x7e]|[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]){3,60}")


def load():
    data = EXE.read_bytes()[HEADER:]
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 | capstone.CS_MODE_LITTLE_ENDIAN)
    md.skipdata = True
    return data, list(md.disasm(data, BASE))


def string_at(data, addr):
    off = addr - BASE
    if not 0 <= off < len(data):
        return ""
    m = TEXT.match(data, off)
    if not m:
        return ""
    try:
        return repr(m.group().decode("cp932"))
    except UnicodeDecodeError:
        return ""


def find_gp(ins):
    for a, b in zip(ins, ins[1:]):
        if a.mnemonic == "lui" and a.op_str.startswith("$gp") and b.mnemonic == "addiu" and b.op_str.startswith("$gp"):
            hi = int(a.op_str.split(", ")[1], 0) << 16
            return (hi + int(b.op_str.split(", ")[2], 0)) & 0xFFFFFFFF
    return None


def main():
    data, ins = load()
    end = BASE + len(data)
    gp = find_gp(ins)
    calls = defaultdict(set)
    for i in ins:
        if i.mnemonic == "jal":
            calls[int(i.op_str, 0)].add(i.address)
    entry = struct.unpack_from("<I", EXE.read_bytes(), 0x10)[0]
    starts = {a for a in calls if BASE <= a < end} | {entry}
    code_lo = min(starts)
    for off in range(0, len(data) - 3, 4):
        w = struct.unpack_from("<I", data, off)[0]
        if code_lo <= w < end and w % 4 == 0:
            head = struct.unpack_from("<I", data, w - BASE)[0]
            if head >> 16 == 0x27BD and head & 0x8000:  # addiu $sp, $sp, -n
                starts.add(w)
    order = sorted(starts)

    def owner(addr):
        import bisect
        k = bisect.bisect_right(order, addr) - 1
        return order[k] if k >= 0 else 0

    lines, where = [], {}
    regs = {}
    for i in ins:
        if i.address in starts:
            regs = {}
            who = sorted({"%08X" % owner(c) for c in calls.get(i.address, ())})
            where[i.address] = len(lines)
            lines.append("")
            lines.append("== FUN_%08X  called by %s" % (i.address, " ".join(who[:12]) + (" .." if len(who) > 12 else "")))
        note = ""
        ops = i.op_str.split(", ")
        if i.mnemonic == "lui":
            regs[ops[0]] = int(ops[1], 0) << 16
        elif i.mnemonic in ("addiu", "ori") and len(ops) == 3:
            src = regs.get(ops[1])
            if ops[1] == "$gp" and gp:
                src = gp
            regs.pop(ops[0], None)
            if src is not None:
                val = (src + int(ops[2], 0)) & 0xFFFFFFFF
                regs[ops[0]] = val
                note = "%08X %s" % (val, string_at(data, val))
        elif i.mnemonic in MEM:
            m = re.match(r"(-?(?:0x)?[0-9a-f]+)\((\$\w+)\)", ops[-1])
            if m:
                src = gp if m.group(2) == "$gp" else regs.get(m.group(2))
                if src is not None:
                    note = "[%08X]" % ((src + int(m.group(1), 0)) & 0xFFFFFFFF)
            if i.mnemonic.startswith("l"):
                regs.pop(ops[0], None)
        elif ops and ops[0].startswith("$") and not i.mnemonic.startswith("b"):
            regs.pop(ops[0], None)
        lines.append("%08X  %-7s %-28s %s" % (i.address, i.mnemonic, i.op_str, "; " + note if note else ""))
    if len(sys.argv) > 1:
        start = owner(int(sys.argv[1], 16))
        k = where[start]
        after = [v for v in where.values() if v > k]
        print("\n".join(lines[k:min(after) if after else len(lines)]))
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(line.rstrip() for line in lines), encoding="utf-8")
    print("gp %s, %d functions -> %s" % (hex(gp) if gp else None, len(where), OUT.relative_to(ROOT)))


if __name__ == "__main__":
    main()
