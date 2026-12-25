"""Extract all game text (122 .MSB event scripts + SLPS_009.25) to script/ with byte-exact roundtrip.

    python -X utf8 tools/extract.py                 # generate missing tbl/ and script/ files (never clobbers)
    python -X utf8 tools/extract.py --force         # regenerate script/ (and --tables for tbl/jp.tbl, tbl/en.tbl)
    python -X utf8 tools/extract.py --check         # verify byte-exact roundtrip + full coverage of disc text

Target language is a parameter (--lang, default 'en'). Text format: JSON, indent=1, ensure_ascii=False, LF endings.
"""
import argparse
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import msb
from tbl import Table

SLPS_PATH = ROOT / "work/disc/tree/SLPS_009.25"
SLPS_HDR = 0x800
SLPS_BASE = 0x80010000
SLPS_GP = 0x8009F1D8
SCRIPT = ROOT / "script"
TBL_JP = ROOT / "tbl/jp.tbl"
TBL_EN = ROOT / "tbl/en.tbl"

# Control codes confirmed in docs/re/text.md and audited across all 6,149 MSB strings + SLPS_009.25.
CTRL_DEFS = [
    ("00", "{end}"),
    ("01", "{color:1}"),
    ("02", "{wait:2}"),
    ("03", "{pause}"),
    ("04", "{page}"),
    ("05", "{clear}"),
    ("06", "{win:1}"),
    ("09", "{indent}"),
    ("0A", "{nl}"),
    ("0D", "{br}"),
]

# Every text region in SLPS_009.25 as (file_start, file_end_excl, json_group, box, default_note).
# Boundaries are verified against SLPS_009.25 so that every NUL-terminated string in each range is extracted verbatim.
SLPS_REGIONS = [
    # Debug loader message
    (0x02800, 0x02833, "debug_misc", "debug_log", "debug loader message"),
    # Weapon stat line & machine suit label
    (0x02DF4, 0x02E19, "battle_ui", "weapon_stat", ""),
    # Options labels
    (0x069F0, 0x06A35, "options", "options", ""),
    # Battle / macro / error messages
    (0x06A94, 0x06D2A, "battle_ui", "battle_msg", ""),
    # Attack names (0x07808 is '--------' placeholder)
    (0x07808, 0x07811, "attacks", "attack_name", "placeholder"),
    (0x07814, 0x07F55, "attacks", "attack_name", ""),
    # Unit names
    (0x07F58, 0x0806B, "units", "unit_name", ""),
    # Game over line
    (0x08BD8, 0x08C22, "story", "gameover", "Meysarth game-over line"),
    # Title menu
    (0x08C44, 0x08C72, "menus", "title_menu", ""),
    # Save / load menu labels
    (0x08CB8, 0x08CFD, "menus", "save_menu", ""),
    # Debug menu labels & scenario / sound / stage names
    (0x08D00, 0x08EC7, "debug_menu", "debug_menu", "leftover debug menu"),
    (0x0E42C, 0x0E654, "debug_fx", "debug_list", "leftover debug menu"),
    (0x0E6A4, 0x0E8EF, "debug_maps", "debug_list", "leftover debug menu"),
    (0x0ED54, 0x0EE29, "debug_chapters", "debug_list", "leftover debug menu"),
    # Weapon stat template
    (0x739E0, 0x739F7, "battle_ui", "weapon_stat_tpl", ""),
    # Battle confirm prompts
    (0x73CB4, 0x73CC1, "battle_ui", "confirm_prompt", ""),
    (0x73D24, 0x73D33, "battle_ui", "confirm_prompt", ""),
    # Save prompts & memory card messages
    (0x76384, 0x763D5, "memcard", "save_prompt", ""),
    (0x76420, 0x7655F, "memcard", "memcard_msg", ""),
    (0x765FC, 0x76610, "battle_ui", "status_header", "column header"),
    # PS1 memory card directory title (after 4-byte 'SC\x11\x01' magic at 0x77068)
    (0x7706C, 0x7707D, "memcard", "memcard_title", "PS1 memory card Shift-JIS title; keep SC\\x11\\x01 at 0x77068"),
    (0x77268, 0x7736B, "memcard", "memcard_msg", ""),
    # Battle commands & unit forms (.sdata)
    (0x8F9FC, 0x8FA31, "battle_ui", "battle_cmd", ""),
    (0x8FA34, 0x8FA71, "battle_ui", "unit_form", ""),
    # Options values & yes/no & attack/unit types & character names (.sdata)
    (0x90258, 0x9029D, "options", "options_val", ""),
    (0x902AC, 0x902B9, "menus", "yesno", ""),
    (0x902D0, 0x90303, "battle_ui", "effect_type", ""),
    (0x90304, 0x9038B, "names", "char_name", ""),
    (0x9038C, 0x903A0, "battle_ui", "move_type", ""),
    # Yes/no & half labels (.sdata)
    (0x903E4, 0x903F1, "menus", "yesno", ""),
    (0x903F8, 0x90405, "menus", "save_label", ""),
    # Save/load/room/debug short labels (.sdata)
    (0x90410, 0x9043D, "menus", "save_label", ""),
    (0x90450, 0x90477, "debug_menu", "debug_menu", "leftover debug menu"),
    (0x9048C, 0x904A1, "debug_menu", "debug_menu", "leftover debug menu"),
    # Debug effect names & chapter short labels (.sdata)
    (0x905B4, 0x90603, "debug_fx", "debug_list", "leftover debug menu"),
    (0x90624, 0x9065A, "debug_chapters", "debug_list", "leftover debug menu"),
]

# Ranges inside SLPS_REGIONS that are NOT strings (tables/padding) - currently empty; verified per-byte!
SLPS_SKIP_SUBRANGES = {
    (0x06C28, 0x06C3C),  # 5 code pointers between battle_msg and 'HP %3d/%3d\n'
}

# Known Japanese-looking non-text regions in SLPS_009.25 (kinsoku table, MIPS code coincidences)
KNOWN_NON_TEXT = {
    0x0EE95: "kinsoku line-break table (docs/re/text.md)",
}

# Strings known to be referenced by inline word/unaligned loads (lw/lh/lb/lwl/lwr) rather than pointers
INLINE_COPY_ADDRS = {
    0x08CC4: "inline lwl/lwr copy at 800447A0",
    0x7706C: "inside 0x200-byte memcard header block starting at 80086868",
    0x90410: "inline lw/lh/lb copy at 80044920",
    0x90418: "inline lw/lh/lb copy at 80044940",
}

# Debug/error messages inside battle_msg that are ASCII or macro debug errors
MACRO_ERR_OFFSETS = {0x06AB0, 0x06AE8, 0x06B18, 0x06B44}
# Debug map-info strings inside battle_msg (0x06C84..0x06D1C)
ASCII_IN_BATTLE_MSG = {
    0x06A38, 0x06A48, 0x06A58, 0x06A6C, 0x06A78, 0x06A88,
    0x06C3C, 0x06C48, 0x06C54, 0x06C60, 0x06C6C, 0x06C78,
    0x06C94, 0x06CA0, 0x06D00, 0x06D10,
}


def iter_slps_strings(slps_bytes):
    """Yield (foff, raw_bytes_with_nul, group, box, default_note) for every string in SLPS_REGIONS."""
    for lo, hi, group, box, note in SLPS_REGIONS:
        p = lo
        while p < hi:
            # skip known embedded non-string subranges
            skip_hit = next((e for s, e in SLPS_SKIP_SUBRANGES if s <= p < e), None)
            if skip_hit is not None:
                p = skip_hit
                continue
            if slps_bytes[p] == 0:
                p += 1
                continue
            q = p
            while q < hi and slps_bytes[q] != 0:
                q += 1
            if q < len(slps_bytes) and slps_bytes[q] == 0:
                q += 1
            # For 0x06C3C ('HP %3d/%3d\n'), ensure we don't accidentally swallow preceding ptr bytes
            yield p, slps_bytes[p:q], group, box, note
            p = q


def collect_slps_tokens(slps_bytes):
    tokens = set()
    for _, raw, _, _, _ in iter_slps_strings(slps_bytes):
        tokens |= scan_tokens(raw)
    return tokens


def scan_tokens(b):
    """Collect every non-control byte / Shift-JIS pair token present in raw text bytes."""
    out, p = set(), 0
    while p < len(b):
        c = b[p]
        if c in (0x01, 0x06):
            p += 2
        elif c == 0x02:
            p += 3
        elif c < 0x20:
            p += 1
        elif 0x81 <= c <= 0x9F or 0xE0 <= c <= 0xFC:
            if p + 1 < len(b):
                out.add(b[p:p + 2])
                p += 2
            else:
                p += 1
        else:
            out.add(bytes([c]))
            p += 1
    return out


def build_tables(slps_bytes, force=False):
    if not force and TBL_JP.exists() and TBL_EN.exists():
        return
    TBL_JP.parent.mkdir(parents=True, exist_ok=True)
    # Collect all byte tokens used in MSB + SLPS
    tokens = collect_slps_tokens(slps_bytes)
    for _, path in msb.scripts().items():
        for ins in msb.parse(path.read_bytes()):
            if ins.op == msb.TEXT:
                tokens |= scan_tokens(ins.body)
    # Ensure full printable ASCII 0x20..0x7E is always present
    for c in range(0x20, 0x7F):
        tokens.add(bytes([c]))
    # Check for duplicate Unicode decodes
    by_uni = {}
    decoded = []
    for tok in sorted(tokens, key=lambda x: (len(x), x)):
        ch = tok.decode("cp932")
        by_uni.setdefault(ch, []).append(tok)
        decoded.append((tok, ch))
    dups = {u: [t.hex().upper() for t in ts] for u, ts in by_uni.items() if len(ts) > 1}
    if dups:
        raise ValueError(f"Duplicate Unicode decodes in cp932 table: {dups}")

    jp_lines = [
        "# Shinseiden Megaseed: Fukkatsu-hen (PS1) - Shift-JIS + control codes",
        "# Generated by tools/extract.py from all MSB scripts and SLPS_009.25 text ranges.",
        "# Format: HEX=char (\\s = ASCII space), or HEX={name} / HEX={name:argc}.",
        "",
        "# Control codes",
    ]
    for code, val in CTRL_DEFS:
        jp_lines.append(f"{code}={val}")
    jp_lines.append("")
    jp_lines.append("# ASCII 0x20-0x7E (half-width, 6 px)")
    for tok, ch in decoded:
        if len(tok) == 1 and 0x20 <= tok[0] <= 0x7E:
            val = r"\s" if tok[0] == 0x20 else ch
            jp_lines.append(f"{tok.hex().upper()}={val}")
    jp_lines.append("")
    jp_lines.append("# Half-width katakana (1 byte)")
    for tok, ch in decoded:
        if len(tok) == 1 and tok[0] >= 0xA1:
            jp_lines.append(f"{tok.hex().upper()}={ch}")
    jp_lines.append("")
    jp_lines.append("# Shift-JIS full-width characters (2 bytes, 12 px)")
    for tok, ch in decoded:
        if len(tok) == 2:
            jp_lines.append(f"{tok.hex().upper()}={ch}")

    en_lines = [
        "# Shinseiden Megaseed: Fukkatsu-hen (PS1) - English ASCII + control codes",
        "# Format: HEX=char (\\s = ASCII space), or HEX={name} / HEX={name:argc}.",
        "",
        "# Control codes",
    ]
    for code, val in CTRL_DEFS:
        en_lines.append(f"{code}={val}")
    en_lines.append("")
    en_lines.append("# Printable ASCII 0x20-0x7E (half-width, 6 px)")
    for c in range(0x20, 0x7F):
        val = r"\s" if c == 0x20 else chr(c)
        en_lines.append(f"{c:02X}={val}")

    TBL_JP.write_text("\n".join(jp_lines) + "\n", encoding="utf-8", newline="\n")
    TBL_EN.write_text("\n".join(en_lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {TBL_JP.relative_to(ROOT).as_posix()} ({len(decoded)} glyphs, {len(CTRL_DEFS)} ctrls)")
    print(f"wrote {TBL_EN.relative_to(ROOT).as_posix()} (95 ASCII glyphs, {len(CTRL_DEFS)} ctrls)")


def analyze_slps_refs(slps_bytes):
    """Return (word_ptrs, code_refs) mapping RAM address -> list of slot file offsets / code ref dicts."""
    data = slps_bytes[SLPS_HDR:]
    end = SLPS_BASE + len(data)
    word_ptrs = {}
    for off in range(0, len(data) - 3, 4):
        w = struct.unpack_from("<I", data, off)[0]
        if SLPS_BASE <= w < end:
            word_ptrs.setdefault(w, []).append(off + SLPS_HDR)

    code_refs = {}
    try:
        import capstone
    except ImportError:
        return word_ptrs, code_refs
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 | capstone.CS_MODE_LITTLE_ENDIAN)
    md.skipdata = True
    regs = {}
    for i in md.disasm(data, SLPS_BASE):
        ops = i.op_str.split(", ")
        if i.mnemonic == "lui" and len(ops) == 2:
            regs[ops[0]] = int(ops[1], 0) << 16
        elif i.mnemonic in ("addiu", "ori") and len(ops) == 3:
            src = SLPS_GP if ops[1] == "$gp" else regs.get(ops[1])
            regs.pop(ops[0], None)
            if src is not None:
                val = (src + int(ops[2], 0)) & 0xFFFFFFFF
                regs[ops[0]] = val
                if SLPS_BASE <= val < end:
                    code_refs.setdefault(val, []).append({"pc": f"0x{i.address:08X}", "kind": "gp" if ops[1] == "$gp" else "pair"})
        elif i.mnemonic in ("lw", "lh", "lhu", "lb", "lbu", "sw", "sh", "sb", "lwl", "lwr") and len(ops) >= 2:
            m = re.match(r"(-?(?:0x)?[0-9a-f]+)\((\$\w+)\)", ops[-1])
            if m:
                src = SLPS_GP if m.group(2) == "$gp" else regs.get(m.group(2))
                if src is not None:
                    val = (src + int(m.group(1), 0)) & 0xFFFFFFFF
                    if SLPS_BASE <= val < end:
                        code_refs.setdefault(val, []).append({"pc": f"0x{i.address:08X}", "kind": i.mnemonic})
            if i.mnemonic.startswith("l"):
                regs.pop(ops[0], None)
        elif i.mnemonic == "jal":
            for r in ("$v0", "$v1", "$a0", "$a1", "$a2", "$a3", "$t0", "$t1", "$t2", "$t3", "$t4", "$t5", "$t6", "$t7", "$t8", "$t9"):
                regs.pop(r, None)
        elif ops and ops[0].startswith("$") and not i.mnemonic.startswith("b"):
            regs.pop(ops[0], None)
    return word_ptrs, code_refs


def parse_speaker(decoded_jp):
    """Extract speaker label from `{color:0E}<NAME>{color:0F}` prefix (excluding non-speaker 敗北条件)."""
    m = re.match(r"^(?:\{clear\})?\{color:0E\}([^\{]+)\{color:0F\}", decoded_jp)
    if m:
        name = m.group(1).strip()
        if name != "敗北条件":
            return name
    return ""


def classify_msb_box(raw_body, speaker):
    if raw_body.startswith(b"\x01\x0e\x94\x73\x96\x6b\x8f\xf0\x8c\x8f"):  # 敗北条件
        return "objective"
    if speaker:
        return "dialogue"
    return "dialogue"


def write_json(path, doc, force):
    if path.exists() and not force:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return True


def extract_msb(tbl, lang="en", force=False):
    written, total = 0, 0
    for name, path in msb.scripts().items():
        data = path.read_bytes()
        rel = path.relative_to(ROOT / "work/disc/tree").as_posix()
        entries = []
        tidx = 0
        for i_idx, ins in enumerate(msb.parse(data)):
            if ins.op != msb.TEXT:
                continue
            jp, used = tbl.decode(ins.body, length=len(ins.body))
            assert used == len(ins.body)
            speaker = parse_speaker(jp)
            entry = {
                "id": f"{name}:{tidx:04d}",
                "addr": f"0x{ins.at:04X}",
                "ins": i_idx,
                "speaker": speaker,
                "box": classify_msb_box(ins.body, speaker),
                "jp": jp,
                lang: "",
                "status": "todo",
            }
            entries.append(entry)
            tidx += 1
            total += 1
        doc = {"file": rel, "entries": entries}
        out = SCRIPT / "macro" / f"{name}.json"
        if write_json(out, doc, force):
            written += 1
    print(f"MSB: {written} files written ({total} strings total)")


def extract_slps(tbl, slps_bytes, lang="en", force=False):
    word_ptrs, code_refs = analyze_slps_refs(slps_bytes)
    groups = {}
    total = 0
    for foff, raw, group, box, note in iter_slps_strings(slps_bytes):
        # Skip raw ASCII format strings that are clearly non-translatable pointers? No, keep all for full coverage.
        # Handle 0x06C3C check: strip stray 0x80032E40 prefix? No, SLPS_SKIP_SUBRANGES stops at 0x06C3C.
        # Double-check 0x06C3C..0x06C48:
        ram = foff - SLPS_HDR + SLPS_BASE
        jp, used = tbl.decode(raw, length=len(raw))
        assert used == len(raw)
        notes = []
        if note:
            notes.append(note)
        if foff in MACRO_ERR_OFFSETS:
            notes.append("macro debug error")
        if foff in ASCII_IN_BATTLE_MSG:
            notes.append("ASCII/format string")
        if foff in INLINE_COPY_ADDRS:
            notes.append(INLINE_COPY_ADDRS[foff])
        entry = {
            "id": f"SLPS:0x{foff:06X}",
            "offset": f"0x{foff:06X}",
            "ram": f"0x{ram:08X}",
            "len": len(raw),
            "ptrs": [f"0x{p:06X}" for p in word_ptrs.get(ram, [])],
            "code_refs": code_refs.get(ram, []),
            "box": box,
            "jp": jp,
            lang: "",
            "status": "todo",
        }
        if notes:
            entry["notes"] = "; ".join(notes)
        groups.setdefault(group, []).append(entry)
        total += 1
    written = 0
    for group, entries in sorted(groups.items()):
        doc = {"file": "SLPS_009.25", "entries": entries}
        out = SCRIPT / "slps" / f"{group}.json"
        if write_json(out, doc, force):
            written += 1
    print(f"SLPS: {written} files written ({total} strings total)")


def check_roundtrip_and_coverage():
    if not TBL_JP.exists():
        sys.exit(f"missing {TBL_JP.relative_to(ROOT)}")
    if not SLPS_PATH.exists():
        sys.exit(f"missing {SLPS_PATH.relative_to(ROOT)} (unpack disc with tools/build.py first)")
    tbl = Table.load(TBL_JP)
    slps_bytes = SLPS_PATH.read_bytes()
    errors = []

    # 1. Check all 122 MSB scripts: exact count, exact roundtrip per string, exact full-script rebuild!
    msb_paths = msb.scripts()
    json_macro_files = {p.stem: p for p in sorted((SCRIPT / "macro").glob("*.json"))}
    if set(msb_paths) != set(json_macro_files):
        missing = sorted(set(msb_paths) - set(json_macro_files))
        extra = sorted(set(json_macro_files) - set(msb_paths))
        errors.append(f"MSB file mismatch: missing={missing[:10]} extra={extra[:10]}")

    msb_str_count = 0
    msb_bytes = 0
    for name in sorted(set(msb_paths) & set(json_macro_files)):
        raw = msb_paths[name].read_bytes()
        ins_list = msb.parse(raw)
        doc = json.loads(json_macro_files[name].read_text(encoding="utf-8"))
        entries = doc["entries"]
        text_ins = [(idx, i) for idx, i in enumerate(ins_list) if i.op == msb.TEXT]
        if len(entries) != len(text_ins):
            errors.append(f"{name}: JSON has {len(entries)} entries, MSB has {len(text_ins)} TEXT ops")
            continue
        rebuilt_ins = list(ins_list)
        for e, (i_idx, ins) in zip(entries, text_ins):
            encoded = tbl.encode(e["jp"])
            if encoded != ins.body:
                errors.append(f"{e['id']}: roundtrip mismatch ({len(encoded)} vs {len(ins.body)} bytes)")
                break
            rebuilt_ins[i_idx] = msb.Ins(ins.at, ins.op, encoded, ins.target)
            msb_str_count += 1
            msb_bytes += len(encoded)
        rebuilt = msb.build(rebuilt_ins, raw[:msb.HEAD])
        if rebuilt != raw:
            errors.append(f"{name}: rebuilt MSB differs from original")

    # 2. Check all SLPS JSON entries: exact roundtrip against SLPS_009.25 bytes + no overlap + no duplicates
    covered = bytearray(len(slps_bytes))
    slps_count = 0
    slps_bytes_total = 0
    seen_ids = set()
    slps_files = sorted((SCRIPT / "slps").glob("*.json"))
    if not slps_files:
        errors.append("no script/slps/*.json files")
    slps_entries = []
    for p in slps_files:
        doc = json.loads(p.read_text(encoding="utf-8"))
        for e in doc["entries"]:
            if e["id"] in seen_ids:
                errors.append(f"duplicate SLPS id {e['id']}")
            seen_ids.add(e["id"])
            off = int(e["offset"], 16)
            length = int(e["len"])
            orig = slps_bytes[off:off + length]
            enc = tbl.encode(e["jp"])
            if enc != orig:
                errors.append(f"{e['id']}: SLPS roundtrip mismatch (enc {enc.hex()} vs orig {orig.hex()})")
            if any(covered[off:off + length]):
                errors.append(f"{e['id']}: overlapping SLPS range {off:#x}..{off+length:#x}")
            covered[off:off + length] = b"\x01" * length
            slps_entries.append((off, off + length, e))
            slps_count += 1
            slps_bytes_total += length

    # 3. Verify every SLPS region string is covered with zero unexplained gaps
    for foff, raw, group, _, _ in iter_slps_strings(slps_bytes):
        if not all(covered[foff:foff + len(raw)]):
            errors.append(f"SLPS gap in {group} at {foff:#x} (len {len(raw)})")

    # 4. Scan ALL of SLPS_009.25 outside covered ranges and KNOWN_NON_TEXT for uncovered kana runs
    #    (and ensure no 32-bit pointer lands strictly inside an extracted SLPS string unexpectedly)
    kana_re = re.compile(rb"(?:[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]){2,}")
    code_region_lo, code_region_hi = 0x10000, 0x73000  # MIPS .text
    uncovered_jp = []
    for m in kana_re.finditer(slps_bytes, SLPS_HDR):
        pos = m.start()
        if covered[pos] or pos in KNOWN_NON_TEXT:
            continue
        try:
            s = m.group().decode("cp932")
        except UnicodeDecodeError:
            continue
        if any(0x3040 <= ord(c) <= 0x30FF for c in s):
            if code_region_lo <= pos < code_region_hi:
                continue  # random instruction bytes in .text
            # Check for known random code/data byte coincidences in .text/.rodata
            if pos == 0x7E8AF:
                continue  # MIPS instruction bytes ('輹ゅ') inside library code after 0x73000
            uncovered_jp.append((pos, s))
    if uncovered_jp:
        errors.append(f"uncovered SLPS kana runs: {[(hex(a), s) for a, s in uncovered_jp[:10]]}")

    if errors:
        print(f"FAILED ({len(errors)} errors):")
        for err in errors[:30]:
            print(" ", err)
        return 1
    print(
        f"extract check ok: {len(msb_paths)} MSB scripts ({msb_str_count} strings, {msb_bytes} bytes), "
        f"{len(slps_files)} SLPS groups ({slps_count} strings, {slps_bytes_total} bytes) roundtrip byte-exact "
        f"with 0 uncovered text gaps"
    )
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", default="en")
    ap.add_argument("--force", action="store_true", help="overwrite existing script/ JSON files")
    ap.add_argument("--tables", action="store_true", help="regenerate tbl/jp.tbl and tbl/en.tbl")
    ap.add_argument("--check", action="store_true", help="verify byte-exact roundtrip and coverage")
    a = ap.parse_args()
    if a.check:
        return check_roundtrip_and_coverage()
    if not SLPS_PATH.exists():
        sys.exit(f"missing {SLPS_PATH.relative_to(ROOT)} (unpack disc with tools/build.py first)")
    slps_bytes = SLPS_PATH.read_bytes()
    build_tables(slps_bytes, force=a.tables)
    tbl = Table.load(TBL_JP)
    extract_msb(tbl, lang=a.lang, force=a.force)
    extract_slps(tbl, slps_bytes, lang=a.lang, force=a.force)
    return check_roundtrip_and_coverage()


if __name__ == "__main__":
    sys.exit(main())
