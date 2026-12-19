import pytest

from backedby import figures

pytest.importorskip("sympy")
pytest.importorskip("antlr4")


@pytest.mark.parametrize("claim, source, status", [
    ("Merge sort runs in O(n log n).", "It takes O(n log n) time.", "match"),
    ("Quicksort takes O(n log n).", "The worst case is O(n²).", "mismatch"),
    ("It costs $O(n^2)$.", "It costs O(n * n).", "match"),
    (r"For all x, $a \le b$ holds.", r"For all x, $a \ge b$ holds.", "mismatch"),
    ("It takes O(E log V) time.", "It runs in `O(E log V)`.", "match"),
    ("It was published in 1962.", "It was published in 1956.", "mismatch"),
    ("It has 11 tasks.", "It has eleven tasks.", "match"),
    ("It had 1,200 users.", "It had 1200 users.", "match"),
    ("Nothing to compare in this one.", "It had 1200 users.", "unchecked"),
])
def test_numbers_and_formulas(claim, source, status):
    assert figures.check(claim, source).status == status


def test_problems_say_what_is_wrong():
    assert figures.check("It was published in 1962.", "Published in 1956.").problems == ["1962 is not in the source"]
