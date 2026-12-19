import pytest

from backedby import Checker, check, load

NOTES = {"notes.md": "# Heaps\n\nA heap is a tree that keeps its smallest key at the root. It was introduced by Williams in 1964.\n\n"
                     "Inserting a key into a heap takes logarithmic time. Finding the minimum takes constant time.\n"}


def run(judge, table, text, sources=NOTES, **options):
    fake = judge(table)
    return Checker(judge=fake, **options).check(text, sources), fake


def test_supported_with_the_shortest_quote_and_its_line(judge):
    claim = "Inserting into a heap takes logarithmic time."
    report, _ = run(judge, {("Inserting a key", claim): (0.97, 0.0)}, claim)
    s = report.sentences[0]
    assert (s.verdict, s.score) == ("supported", 0.97)
    assert s.quotes == [{"quote": "Inserting a key into a heap takes logarithmic time.", "where": "notes.md:5"}]
    assert report.ok


def test_below_the_threshold_is_partial_and_shows_the_closest(judge):
    claim = "Inserting into a heap takes logarithmic time."
    report, _ = run(judge, {("Inserting a key", claim): (0.7, 0.0)}, claim)
    assert report.sentences[0].verdict == "partial" and "Inserting a key" in report.sentences[0].quotes[0]["quote"]
    assert not report.ok
    assert run(judge, {("Inserting a key", claim): (0.7, 0.0)}, claim, threshold=0.6)[0].ok


def test_a_wrong_number_is_never_supported(judge):
    claim = "The heap was introduced by Williams in 1965."
    report, _ = run(judge, {("", claim): (0.99, 0.0)}, claim)
    assert report.sentences[0].verdict == "unsupported" and report.sentences[0].note == "1965 is not in the source"


def test_the_quote_that_says_the_opposite(judge):
    claim = "Finding the minimum takes linear time."
    report, _ = run(judge, {("constant time", claim): (0.0, 0.99)}, claim)
    s = report.sentences[0]
    assert s.verdict == "unsupported" and s.contradicted_by["quote"] == "Finding the minimum takes constant time."


def test_a_vague_quote_is_never_tried_alone(judge):
    claim = "Heapsort was introduced by Williams in 1964."
    _, fake = run(judge, {}, claim)
    assert fake.asked and not any(premise.startswith("It was") for premise, _ in fake.asked)


def test_two_facts_from_two_places(judge):
    claim = "A heap keeps its smallest key at the root and supports finding the minimum in constant time."
    first, second = "A heap keeps its smallest key at the root.", "A heap supports finding the minimum in constant time."
    report, _ = run(judge, {("smallest key", first): (0.95, 0.0), ("Finding the minimum", second): (0.92, 0.0)}, claim)
    s = report.sentences[0]
    assert s.verdict == "supported" and s.score == 0.92 and len(s.quotes) == 2


def test_one_unproven_half_fails_the_sentence(judge):
    claim = "A heap keeps its smallest key at the root and supports finding the minimum in constant time."
    report, _ = run(judge, {("smallest key", "A heap keeps its smallest key at the root."): (0.95, 0.0)}, claim)
    assert report.sentences[0].verdict != "supported"


def test_an_unknown_it_is_at_most_partial(judge):
    claim = "It keeps the smallest key at the root."
    report, _ = run(judge, {("smallest key", claim): (0.99, 0.0)}, claim)
    assert report.sentences[0].verdict == "partial" and "“It”" in report.sentences[0].note


def test_nothing_shares_its_words(judge):
    report, fake = run(judge, {}, "Bananas grow best near equatorial regions.")
    assert report.sentences[0].verdict == "unsupported" and not fake.asked


def test_files_folders_and_the_text_itself(judge, tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / ".hidden").mkdir()
    answer = tmp_path / "answer.md"
    answer.write_text("A heap is a kind of tree.", encoding="utf-8")
    (tmp_path / "sub" / "a.txt").write_text("A heap is a tree.", encoding="utf-8")
    (tmp_path / "sub" / "b.png").write_bytes(b"x")
    (tmp_path / ".hidden" / "c.md").write_text("A heap is a tree.", encoding="utf-8")
    assert load(tmp_path).files == 2
    assert load(tmp_path, exclude=answer).files == 1
    with pytest.raises(FileNotFoundError):
        load(tmp_path / "missing")


def test_options(judge):
    with pytest.raises(ValueError):
        Checker(threshold=0.2, judge=judge())
    assert check("A heap is a tree.", NOTES, judge=judge()).to_dict()["summary"] == {
        "supported": 0, "partial": 0, "unsupported": 1, "sentences": 1, "files": 1, "passages": 1}


def test_empty_text_and_empty_sources(judge):
    assert run(judge, {}, "")[0].sentences == []
    assert run(judge, {}, "A heap is a tree.", sources={})[0].sentences[0].verdict == "unsupported"
