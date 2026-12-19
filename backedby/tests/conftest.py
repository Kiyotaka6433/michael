import pytest


class FakeJudge:
    """Scores from a table: ``{(part of the quote, sentence): (entailment, contradiction)}``; anything else is (0, 0)."""

    def __init__(self, table=None):
        self.table = table or {}
        self.asked = []

    def scores(self, pairs):
        self.asked += pairs
        return [next((score for (quote, sentence), score in self.table.items() if quote in p and sentence == h), (0.0, 0.0))
                for p, h in pairs]


@pytest.fixture
def judge():
    return FakeJudge
