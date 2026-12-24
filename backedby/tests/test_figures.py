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
    # a dollar sign is money here, not the start of a formula
    ("The film earned $50 million.", "The film earned $70 million.", "mismatch"),
    ("The film earned $70 million.", "The film earned $70 million.", "match"),
    ("The laptop costs $500.", "The laptop costs $700.", "mismatch"),
    ("It costs $500 or $600.", "It costs $700 or $600.", "mismatch"),
    ("It costs $500 or $600.", "It costs $500 or $600.", "match"),
    ("It costs $500–$600.", "It costs $700–$600.", "mismatch"),
    ("It made $ 50 million at home and $ 20 million abroad.", "It made $ 70 million at home and $ 20 million abroad.", "mismatch"),
    ("It costs $5, and $n^2$ steps are needed.", "It costs $7, and $n^2$ steps are needed.", "mismatch"),
    ("The sum is $5 + x$.", "The sum is $5 + x$.", "match"),                      # and this is a formula
    ("The sum is $5 + x$.", "The sum is $x + 5$.", "match"),
    ("The sum of $x$ 5 times is $5x$.", "The sum of $x$ 5 times is $x * 5$.", "match"),
])
def test_numbers_and_formulas(claim, source, status):
    assert figures.check(claim, source).status == status


def test_problems_say_what_is_wrong():
    assert figures.check("It was published in 1962.", "Published in 1956.").problems == ["1962 is not in the source"]
