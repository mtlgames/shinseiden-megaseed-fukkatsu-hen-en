"""Which window each script string is drawn in, and which strings share a page (docs/re/scripts.md).

    python -X utf8 tools/flow.py            # counts per window, and the most lines each window's pages hold
    python -X utf8 tools/flow.py MEGA01_1   # one script: string number, window, page, text

A page is what stands in a window between two clears: "{indent}line 1{br}" and "line 2{page}" are two strings of one
page. The walk follows the code from top to bottom and enters a called routine at the call, so its strings get the
caller's window; a routine nothing calls keeps the window of the code above it.
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import msb

OPEN, CLOSE, NUMBER, SELECT = 0x27, 0x28, 0x26, 0x29
CALL, JUMP, RETURN, END = 0x21, 0x20, 0x22, 0x23


def arg(ins, k):
    """The constant first argument of the op at k, else None (a computed window)."""
    if k + 1 < len(ins) and ins[k + 1].op == msb.EXPR:
        text = msb.expr(ins[k + 1].body)
        return int(text) if text.lstrip("-").isdigit() else None
    return None


def split_codes(body):
    """[(code, text)]: control codes as bytes with their arguments, text runs as (None, bytes). The final 00 is left out."""
    out, p = [], 0
    while p < len(body):
        c = body[p]
        if c == 0 and p == len(body) - 1:
            break
        if c < 0x20:
            n = {1: 2, 2: 3, 6: 2}.get(c, 1)
            out.append((body[p:p + n], None))
            p += n
        else:
            q = p
            while q < len(body) and body[q] >= 0x20:
                q += 2 if 0x81 <= body[q] <= 0x9F or 0xE0 <= body[q] <= 0xFC else 1
            out.append((None, body[p:q]))
            p = q
    return out


def walk(data):
    """{string number: (window, page number)} for one script."""
    ins = msb.parse(data)
    number = {}
    for k, i in enumerate(ins):
        if i.op == msb.TEXT:
            number[k] = len(number)
    found, state = {}, {"win": 0, "page": 0}
    inside = {i.target for i in ins if i.op == CALL}

    def run(k, depth):
        while k < len(ins):
            i = ins[k]
            if i.op == OPEN:
                state["win"], state["page"] = arg(ins, k) if arg(ins, k) is not None else state["win"], state["page"] + 1
            elif i.op == SELECT and arg(ins, k) is not None:
                state["win"] = arg(ins, k)
            elif i.op == CLOSE:
                state["page"] += 1
            elif i.op == CALL and depth < 4:
                run(i.target, depth + 1)
            elif i.op == RETURN and depth:
                return
            elif i.op == msb.TEXT:
                parts = split_codes(i.body)
                for code, _ in parts:
                    if code and code[0] == 6:
                        state["win"] = code[1]
                clears = [n for n, (code, _) in enumerate(parts) if code and code[0] in (4, 5)]
                drawn = next((n for n, (code, _) in enumerate(parts) if code is None), len(parts))
                if any(n < drawn for n in clears) and drawn < len(parts):
                    state["page"] += 1      # it clears the window first: its text shares a page with what follows
                    clears = [n for n in clears if n > drawn]
                found.setdefault(number[k], (state["win"], state["page"]))
                if clears:
                    state["page"] += 1
            k += 1

    run(0, 0)
    return found


def rows(bodies):
    """How many rows the strings of one page take in Japanese (the most rows between two clears)."""
    best = row = 1
    started = False
    for body in bodies:
        for code, _ in split_codes(body):
            if code is None:
                started = True
                best = max(best, row)
            elif code[0] in (10, 13):
                row += 1 if started else 0
            elif code[0] in (4, 5):
                row, started = 1, False
    return best


def main():
    if len(sys.argv) > 1:
        data = msb.scripts()[sys.argv[1]].read_bytes()
        texts = [i.body for i in msb.parse(data) if i.op == msb.TEXT]
        for n, (win, page) in sorted(walk(data).items()):
            print(n, "win", win, "page", page, msb.show(texts[n]))
        return
    count, most, example = Counter(), defaultdict(int), {}
    for name, path in msb.scripts().items():
        data = path.read_bytes()
        texts = [i.body for i in msb.parse(data) if i.op == msb.TEXT]
        pages = defaultdict(list)
        for n, (win, page) in sorted(walk(data).items()):
            count[win] += 1
            pages[win, page].append(n)
        for (win, page), ns in pages.items():
            r = rows([texts[n] for n in ns])
            if r > most[win]:
                most[win], example[win] = r, f"{name}:{ns[0]}-{ns[-1]}"
    for win, n in sorted(count.items()):
        print(f"window {win}: {n} strings, up to {most[win]} rows ({example[win]})")


if __name__ == "__main__":
    main()
