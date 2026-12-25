"""The batch tool on this game's text: codes cut off and put back, the rules, a batch from split to merge."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import batches
import insert
import story

NAME = "{color:0E}ミン{color:0F}{nl} {indent}"


def entry(n, jp, speaker="", box="dialogue", **more):
    return {"id": f"MEGA01_1:{n:04d}", "speaker": speaker, "box": box, "jp": jp, "en": "", "status": "todo", **more}


LINES = [
    entry(0, NAME + "ミンが来た{br}{end}", "ミン"),
    entry(1, "もう大丈夫だと思うからね{pause}行こう{page}{end}"),
    entry(2, "・・・！？{page}{end}"),
    entry(3, "もう大丈夫だと思うからね{pause}行こう{page}{end}"),
    entry(4, "{clear}{end}"),
]


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setattr(batches, "ROOT", tmp_path)
    monkeypatch.setattr(batches, "TL", tmp_path / "work/tl")
    monkeypatch.setattr(batches, "SCRIPT", tmp_path / "script")
    monkeypatch.setattr(batches, "GLOSSARY", tmp_path / "glossary.md")
    monkeypatch.setattr(batches, "_lines", {})
    monkeypatch.setattr(insert, "TREE", tmp_path)   # no unpacked disc: the box checks have their own test below
    monkeypatch.setattr(story, "speakers", lambda: {"ミン": "Min"})
    (tmp_path / "script/macro").mkdir(parents=True)
    (tmp_path / "glossary.md").write_text(
        "| JP | EN | max | notes | Avoid |\n|---|---|---|---|---|\n| ミン | Min | | | Minn |\n", encoding="utf-8")
    (tmp_path / "script/macro/MEGA01_1.json").write_text(json.dumps({"file": "x", "entries": LINES}), encoding="utf-8")
    return tmp_path


def english(repo):
    doc = json.loads((repo / "script/macro/MEGA01_1.json").read_text(encoding="utf-8"))
    return [e["en"] for e in doc["entries"]]


def test_codes_go_and_come_back():
    for e in LINES:
        head, body, tail = story.cut(e)
        assert head + body + tail == e["jp"]
    e = {**LINES[0], "speaker": "ミユ", "jp": LINES[0]["jp"].replace("ミン{color", "ミユ{color")}
    head, body, tail = story.cut(e)
    assert (body, tail) == ("ミンが来た", "{br}{end}")
    assert story.unwrap(LINES[1], "Fine{pause}go{page}{end}") == "Fine{pause}go"


def test_batch_from_split_to_merge(repo):
    batches.split(3500)
    rows = batches.read_tsv(repo / "work/tl/b001.tsv")
    assert [(r[0][-4:], r[4]) for r in rows] == [("0000", "ミンが来た"), ("0001", "もう大丈夫だと思うからね{pause}行こう")]
    assert english(repo)[2] == "...!?{page}{end}"   # marks only: no translator needed
    out = repo / "work/tl/b001.out.tsv"

    def check(first, second, cmd="check", *more):
        out.write_text(f"MEGA01_1:0000\t{first}\nMEGA01_1:0001\t{second}\n", encoding="utf-8")
        return batches.main([cmd, "b001", *more])

    good = "It should be fine now.{pause}Let's go."
    assert check("He came.", good) == 1             # glossary name missing
    assert check("Minn, no, Min came.", good) == 1  # Avoid spelling
    assert check("Min came.", "Let's go.") == 1     # {pause} lost
    assert check("Min came.", good, "merge") == 0
    done = "{color:0E}Min{color:0F}{nl} {indent}Min came.{br}{end}"
    assert english(repo) == [done, good + "{page}{end}", "...!?{page}{end}", good + "{page}{end}", ""]  # 3 is 1's twin
    with pytest.raises(SystemExit):
        check("Min arrived.", good, "merge")        # won't replace English unasked
    assert batches.main(["pairs", "b001", "--out", "work/review/b001.txt"]) == 0
    fix = repo / "fix_b001.tsv"
    fix.write_text("MEGA01_1:0001\tAll right.{pause}Come on.\n", encoding="utf-8")
    assert batches.main(["fix", "fix_b001.tsv"]) == 0
    assert english(repo)[3] == english(repo)[1] == "All right.{pause}Come on.{page}{end}"
    fix.write_text("MEGA01_1:0001\tSomething else.{pause}Come on.\n", encoding="utf-8")
    batches.main(["fix", "fix_b001.tsv"])           # edited since the review: held back
    assert english(repo)[1].startswith("All right.")
    assert batches.main(["lint"]) == 0


def test_program_text_is_held_to_its_box():
    def bad(box, jp, en, **more):
        return batches.problems(entry(0, jp + "{end}", box=box, **more), en, [])
    assert not bad("battle_cmd", "攻撃", "Attack")
    assert "the box holds" in bad("battle_cmd", "攻撃", "Launch an attack")[0]
    assert "the program has 7" in " ".join(bad("save_label", "セーブ", "Saving", offset="0x90410"))
    assert bad("hud", "HP %3d/%3d{nl}", "HP %3d{nl}")


@pytest.mark.skipif(not (insert.TREE / "DATA").is_dir(), reason="needs the unpacked disc")
def test_a_box_that_is_too_long_is_reported():
    script = json.loads((ROOT / "script/macro/MEGA05_2.json").read_text(encoding="utf-8"))["entries"]
    keys = [e["id"] for e in script[30:33]]         # three strings, one box
    words = "This is a rather long line for such a small box, isn't it, "
    long = {k: story.wrap({**e, "speaker": ""}, words * 2) if not e["speaker"] else
            "{color:0E}Yui{color:0F}{nl} {indent}" + words * 2 + "{br}{end}" for k, e in zip(keys, script[30:33])}
    assert batches.page_problems(keys, long)
    short = {k: v.replace(words * 2, "Look here") for k, v in long.items()}
    assert not batches.page_problems(keys, short)


def test_strings_that_share_a_line_need_a_space():
    glued = batches.entext.glued
    assert glued(["But", "this is it.{br}{end}"]) == [0]
    assert glued(["But{end}", " this is it.{br}{end}"]) == []
    assert glued(["But {end}", "this is it.{br}{end}"]) == []
    assert glued(["But{br}{end}", "this is it.{br}{end}"]) == []
    assert glued(["Wait{end}", "...{br}{end}"]) == []
    assert glued(["Wait{pause}{end}", "...what?{br}{end}"]) == [0]


def test_every_script_has_a_place_in_the_story():
    names = {p.stem for p in (ROOT / "script/macro").glob("*.json")}
    assert set(story.places()) == names
