import pytest

from backedby.checker import claims_of
from backedby.subjects import resolve, starts_with_pronoun, subject_of


@pytest.mark.parametrize("sentence, subject", [
    ("Dijkstra's algorithm was published in 1959.", "Dijkstra's algorithm"),
    ("In 1945, merge sort was invented.", "merge sort"),
    ("It runs in linear time.", None),
    ("There are three cases to consider.", None),
    ("The proxy, the simulator and all raw results are online.", None),
    ("Sentences that fail are removed.", None),
    ("On the full trace (1 % cache) the learned model is level.", None),
    ("An earlier single run is kept.", "An earlier single run"),
    ("The first benchmark runs, before this rule, fetched more.", None),
    ("Existing tools detect the problem, and each is different.", None),
])
def test_subject(sentence, subject):
    assert subject_of(sentence) == subject


@pytest.mark.parametrize("sentence, expected", [
    ("It also runs fast.", "Merge sort also runs fast."),
    ("Its running time is linear.", "Merge sort's running time is linear."),
    ("The algorithm is stable.", "Merge sort is stable."),
])
def test_resolve(sentence, expected):
    assert starts_with_pronoun(sentence) and resolve(sentence, "Merge sort") == expected


@pytest.mark.parametrize("sentence, subject", [
    ("This is a well-known idea.", "Merge sort"),            # may mean the whole sentence before
    ("They are all stable.", "Merge sort"),
    ("It is stable.", "Merge sorts"),
])
def test_a_pronoun_that_does_not_fit_stays(sentence, subject):
    assert starts_with_pronoun(sentence) and resolve(sentence, subject) is None


@pytest.mark.parametrize("sentence", [
    "It is important to sort the input first.", "Neither the rule nor the model is perfect.", "Both caches start empty.",
    "That work targeted an old version.", '"It" at the start is replaced.'])
def test_not_every_it_refers_to_something(sentence):
    assert not starts_with_pronoun(sentence)


def test_a_section_heading_is_not_a_subject():
    title, section = claims_of("# Merge sort\n\nIt is a stable algorithm.\n\n## Results\n\nIt is faster than bubble sort.")
    assert title.read_as == "Merge sort is a stable algorithm."
    assert section.read_as == "" and section.unclear == "It"


def test_only_a_bare_pronoun_makes_a_sentence_unclear():
    first, second = claims_of("The model is very small and fast. It is also trained online.")
    assert (first.read_as, first.unclear, second.unclear) == ("", "", "It")


def test_an_article_with_its_own_noun_is_not_a_pronoun():
    assert not starts_with_pronoun("The algorithm of Dijkstra is old.")
    assert not starts_with_pronoun("The heap is a tree.")


def test_the_subject_carries_over_and_is_dropped_when_unclear():
    a, b, _, d = claims_of("Merge sort is a stable algorithm. It needs extra memory. There are many other sorts. It is fast in practice.")
    assert (a.read_as, b.read_as) == ("", "Merge sort needs extra memory.")
    assert d.read_as == "" and d.unclear == "It"
