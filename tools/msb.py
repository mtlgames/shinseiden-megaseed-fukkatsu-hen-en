"""Event scripts (DATA/MACRO/**/*.MSB): parse, list and reassemble. Format notes: docs/re/scripts.md.

    python -X utf8 tools/msb.py --check            # every script parses to its end and reassembles byte for byte
    python -X utf8 tools/msb.py MEGA01_1           # listing of one script

parse(data) gives a list of Ins; build(ins) lays them out again and recomputes the relative jumps, so a string may
change length.
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MACRO = ROOT / "work/disc/tree/DATA/MACRO"
HEAD = 0x40
DECL, TEXT, EXPR = 1, 2, 3
JUMPS = {0x1F: "ifnot", 0x20: "jump", 0x21: "call", 0x24: "onskip"}
LAST_OP = 0x6F
BINARY = {0x0C: "+", 0x0D: "-", 0x0E: "*", 0x0F: "/", 0x10: "%", 0x11: "&", 0x12: "|", 0x13: "^", 0x14: "&&",
          0x15: "||", 0x16: "<<", 0x17: ">>", 0x18: "==", 0x19: "!=", 0x1A: "<", 0x1B: "<=", 0x1C: ">", 0x1D: ">="}
UNARY = {0x08: "-", 0x09: "~", 0x0A: "!"}


class Ins:
    """op, its raw payload (without the length word) and, for a jump, the index of the instruction it lands on."""

    def __init__(self, at, op, body=b"", target=None):
        self.at, self.op, self.body, self.target = at, op, body, target

    def size(self):
        if self.op in (DECL, TEXT, EXPR):
            return 3 + len(self.body)
        return 3 if self.op in JUMPS else 1


def parse(data):
    if data[:4] != b"MSB\0":
        raise ValueError("no MSB magic")
    pos, out, index = HEAD, [], {}
    while pos < len(data):
        op, at = data[pos], pos
        index[at] = len(out)
        if op in (DECL, TEXT, EXPR):
            n = struct.unpack_from("<H", data, pos + 1)[0]
            pos += 3 + n
            if pos > len(data):
                raise ValueError("%04x: op %02x runs past the end" % (at, op))
            out.append(Ins(at, op, data[at + 3:pos]))
        elif op in JUMPS:
            rel = struct.unpack_from("<h", data, pos + 1)[0]
            pos += 3
            out.append(Ins(at, op, target=pos + rel))
        elif 0x1E <= op <= LAST_OP:
            pos += 1
            out.append(Ins(at, op))
        else:
            raise ValueError("%04x: unknown op %02x" % (at, op))
    index[len(data)] = len(out)
    for i in out:
        if i.target is not None:
            if i.target not in index:
                raise ValueError("%04x: jump to %04x, inside an instruction" % (i.at, i.target))
            i.target = index[i.target]
    return out


def build(ins, head):
    pos, starts = HEAD, []
    for i in ins:
        starts.append(pos)
        pos += i.size()
    starts.append(pos)
    out = bytearray(head)
    for i, at in zip(ins, starts):
        out.append(i.op)
        if i.op in (DECL, TEXT, EXPR):
            out += struct.pack("<H", len(i.body)) + i.body
        elif i.op in JUMPS:
            out += struct.pack("<h", starts[i.target] - at - 3)
    return bytes(out)


def expr(body):
    """The expression as readable text; falls back to hex if the stack does not come out as one value."""
    stack, p = [], 0
    try:
        while p < len(body):
            c = body[p]
            p += 1
            if c in (4, 5, 6):
                v = struct.unpack_from("<h", body, p)[0]
                p += 2
                stack.append({4: "%d", 5: "v%d", 6: "f%d"}[c] % v)
            elif c in UNARY:
                stack.append(UNARY[c] + stack.pop())
            elif c == 0x0B:
                sub, var = stack.pop(), stack.pop()
                stack.append("v%s[%s]" % (var, sub))
            elif c in BINARY:
                b, a = stack.pop(), stack.pop()
                stack.append("(%s %s %s)" % (a, BINARY[c], b))
            else:
                break
    except IndexError:
        stack = []
    return stack[0] if len(stack) == 1 and p == len(body) else "{" + body.hex() + "}"


def scripts():
    return {p.stem: p for p in sorted(MACRO.rglob("*.MSB"))}


def listing(data):
    ins, lines = parse(data), []
    for i in ins:
        if i.op == EXPR and lines and not lines[-1].rstrip().endswith('"'):
            lines[-1] += " " + expr(i.body)
        elif i.op == TEXT:
            lines.append('%04x text "%s"' % (i.at, show(i.body)))
        elif i.op == EXPR:
            lines.append("%04x eval %s" % (i.at, expr(i.body)))
        elif i.op == DECL:
            lines.append("%04x decl %s" % (i.at, i.body.hex()))
        elif i.op in JUMPS:
            to = ins[i.target].at if i.target < len(ins) else len(data)
            lines.append("%04x %s %04x" % (i.at, JUMPS[i.op], to))
        else:
            lines.append("%04x op%02x" % (i.at, i.op))
    return "\n".join(lines)


def show(body):
    out, p = "", 0
    while p < len(body):
        c = body[p]
        if 0x81 <= c <= 0x9F or 0xE0 <= c <= 0xFC:
            out += body[p:p + 2].decode("cp932", "replace")
            p += 2
        else:
            out += chr(c) if 0x20 <= c < 0x7F else "<%02x>" % c
            p += 1
    return out


def check():
    texts = 0
    for name, path in scripts().items():
        data = path.read_bytes()
        try:
            ins = parse(data)
        except ValueError as e:
            sys.exit("%s: %s" % (name, e))
        if build(ins, data[:HEAD]) != data:
            sys.exit(name + ": reassembled script differs")
        texts += sum(i.op == TEXT for i in ins)
    print("%d scripts, %d strings: all reassemble byte for byte" % (len(scripts()), texts))


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
    elif len(sys.argv) == 2 and sys.argv[1].upper() in scripts():
        print(listing(scripts()[sys.argv[1].upper()].read_bytes()))
    else:
        sys.exit(__doc__)
