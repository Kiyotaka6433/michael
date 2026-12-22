import io
import json

import pytest

from backedby import cli
from backedby.checker import Checker
from backedby.nli import Cache


@pytest.fixture
def files(tmp_path, monkeypatch, judge):
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "heap.md").write_text("A heap is a tree with the smallest key on top.\n", encoding="utf-8")
    (tmp_path / "answer.md").write_text("A heap is a kind of tree.\n\nA heap was built in Paris.\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    fake = judge({("A heap is a tree", "A heap is a kind of tree."): (0.98, 0.0)})
    monkeypatch.setattr("backedby.checker.load_judge", lambda *a: fake)
    return tmp_path


def test_report_and_exit_code(files, capsys):
    assert cli.main(["answer.md", "notes"]) == 1
    out = capsys.readouterr().out
    assert "✗ line 3: A heap was built in Paris." in out and "kind of tree" not in out
    assert "answer.md: 1 of 2 sentences supported, 0 partly, 1 not (1 source file)" in out


def test_options(files, capsys):
    assert cli.main(["answer.md", "notes", "--fail-on", "never", "--all"]) == 0
    assert "(notes/heap.md:1)" in capsys.readouterr().out
    cli.main(["answer.md", "notes", "--json"])
    assert json.loads(capsys.readouterr().out)["summary"]["supported"] == 1


def test_standard_input(files, capsys, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO("A heap is a kind of tree."))
    assert cli.main(["-", "notes"]) == 0


@pytest.mark.parametrize("args", [["missing.md", "notes"], ["answer.md", "missing"], ["answer.md", "notes", "--threshold", "3"]])
def test_wrong_usage_is_2(files, args, capsys):
    assert cli.main(args) == 2 and "backedby:" in capsys.readouterr().err


def test_no_text_in_the_sources(files, capsys):
    (files / "empty").mkdir()
    assert cli.main(["answer.md", "empty"]) == 2


def test_cache(tmp_path):
    cache = Cache(tmp_path / "deep" / "scores.db")
    cache.put({str(i): (0.5, 0.25) for i in range(1200)})
    assert len(cache.get([str(i) for i in range(1300)])) == 1200
    broken = tmp_path / "broken.db"
    broken.write_text("this is not a database, " * 50)
    Cache(broken).put({"a": (1, 0)})
    assert Cache(broken).get(["a"]) == {}


def test_color_codes_only_where_the_console_understands_them(files, monkeypatch):
    report = Checker("fake", 0.9, False).check("A heap was built in Paris.", ["notes"])
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True, raising=False)
    monkeypatch.setattr(cli, "console_has_colors", lambda: True)
    assert "\033[31m✗" in cli.render(report, "answer.md")
    monkeypatch.setattr(cli, "console_has_colors", lambda: False)
    assert "\033" not in cli.render(report, "answer.md")


def test_demo_runs_on_the_files_that_come_with_it(monkeypatch, judge, capsys):
    fake = judge({("published three years later", "Dijkstra's algorithm was published in 1956."): (0.0, 0.97)})
    monkeypatch.setattr("backedby.checker.load_judge", lambda *a: fake)
    assert cli.main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "Merge sort was invented by John von Neumann." in out
    assert "the source says otherwise" in out and "(notes/dijkstra.md:3)" in out
    assert "answer.md: " in out and "(2 source files)" in out


def test_the_demo_files_are_the_examples_in_the_readme():
    from pathlib import Path
    root = Path(cli.__file__).parent / "demo"
    examples = Path(__file__).parents[1] / "examples"
    for name in ("answer.md", "notes/dijkstra.md", "notes/merge-sort.txt"):
        assert (root / name).read_bytes() == (examples / name).read_bytes(), name
