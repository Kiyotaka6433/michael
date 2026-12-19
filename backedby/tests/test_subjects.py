import pytest

from backedby.checker import claims_of
from backedby.subjects import resolve, starts_with_pronoun, subject_of


@pytest.mark.parametrize("sentence, subject", [
    ("Dijkstra's algorithm was published in 1959.", "Dijkstra's algorithm"),
    ("In 1945, merge sort was invented.", "merge sort"),
    ("It runs in linear time.", None),
    ("There are three cases to consider.", None),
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


def test_an_article_with_its_own_noun_is_not_a_pronoun():
    assert not starts_with_pronoun("The algorithm of Dijkstra is old.")
    assert not starts_with_pronoun("The heap is a tree.")


def test_the_subject_carries_over_and_is_dropped_when_unclear():
    a, b, _, d = claims_of("Merge sort is a stable algorithm. It needs extra memory. There are many other sorts. It is fast in practice.")
    assert (a.read_as, b.read_as) == ("", "Merge sort needs extra memory.")
    assert d.read_as == "" and d.unclear == "It"
