from backedby.nli import NLI, Screened, load_judge


class Model:
    def __init__(self, scores):
        self.known, self.asked = scores, []

    def scores(self, pairs):
        self.asked += pairs
        return [self.known[quote] for quote, _ in pairs]


def test_the_small_model_only_decides_what_the_large_one_reads():
    small = Model({"beside the point": (0.02, 0.99), "good": (0.3, 0.1), "looks good": (0.99, 0.0)})
    large = Model({"good": (0.97, 0.01), "looks good": (0.05, 0.96)})
    fast = Screened(small, large)
    assert fast.scores([(q, "x") for q in ("beside the point", "good", "looks good")]) == [
        (0.02, 0.0), (0.97, 0.01), (0.05, 0.96)]
    assert large.asked == [("good", "x"), ("looks good", "x")]


def test_nothing_left_for_the_large_model():
    large = Model({})
    assert Screened(Model({"a": (0.0, 0.0)}), large).scores([("a", "x")]) == [(0.0, 0.0)]
    assert Screened(Model({}), large).scores([]) == [] and not large.asked


def test_models_by_name():
    fast = load_judge("fast", cache=False)
    assert "small" in fast.small.model and "large" in fast.large.model
    assert isinstance(load_judge("large", cache=False), NLI) and load_judge("some/model", cache=False).model == "some/model"
