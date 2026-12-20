"""The model that judges whether a quote proves a sentence, with its scores kept on disk."""
import hashlib
import os
import sqlite3
import sys
import warnings
from pathlib import Path

MODELS = {
    "large": "MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli",
    "small": "tasksource/deberta-small-long-nli",
}
Pair = tuple[str, str]                     # (quote, sentence)
Score = tuple[float, float]                # (entailment, contradiction), each 0..1


def load_judge(model: str = "large", cache: bool = True):
    if model == "fast":
        return Screened(NLI("small", cache), NLI("large", cache))
    return NLI(model, cache)


class NLI:
    """A natural language inference model from Hugging Face, loaded on first use."""

    def __init__(self, model: str = "large", cache: bool = True):
        self.model = MODELS.get(model, model)
        self._cache = Cache() if cache else None
        self._loaded = None

    def scores(self, pairs: list[Pair]) -> list[Score]:
        keys = [hashlib.sha256(f"{self.model}|{p}|{h}".encode()).hexdigest() for p, h in pairs]
        known = self._cache.get(keys) if self._cache else {}
        todo = {k: pair for k, pair in zip(keys, pairs) if k not in known}
        if todo:
            fresh = dict(zip(todo, self._run(list(todo.values()))))
            if self._cache:
                self._cache.put(fresh)
            known |= fresh
        return [known[k] for k in keys]

    def _load(self):
        if self._loaded is None:
            import torch
            import transformers
            transformers.utils.logging.set_verbosity_error()
            transformers.utils.logging.disable_progress_bar()          # of loading; the download still shows its own
            warnings.filterwarnings("ignore", category=FutureWarning, module="torch")
            print(f"backedby: loading {self.model} (downloaded on first use)", file=sys.stderr)
            tokenizer = transformers.AutoTokenizer.from_pretrained(self.model)
            # float32: some models are stored as float16, which runs several times slower on a CPU
            model = transformers.AutoModelForSequenceClassification.from_pretrained(self.model, dtype=torch.float32)
            device = "cuda" if torch.cuda.is_available() else "cpu"
            labels = {name.lower(): i for i, name in model.config.id2label.items()}
            if not {"entailment", "contradiction"} <= labels.keys():
                raise ValueError(f"{self.model} is not an NLI model: its labels are {sorted(labels)}")
            self._loaded = tokenizer, model.eval().to(device), device, labels["entailment"], labels["contradiction"]
        return self._loaded

    def _run(self, pairs: list[Pair]) -> list[Score]:
        import torch
        tokenizer, model, device, yes, no = self._load()
        order = sorted(range(len(pairs)), key=lambda i: sum(map(len, pairs[i])))       # similar lengths: less padding
        out: list = [None] * len(pairs)
        for at in range(0, len(order), 16):
            batch = order[at:at + 16]
            encoded = tokenizer([pairs[i][0] for i in batch], [pairs[i][1] for i in batch], truncation="only_first",
                                max_length=512, padding=True, return_tensors="pt").to(device)
            with torch.inference_mode():
                probabilities = model(**encoded).logits.float().softmax(-1).cpu()
            for i, p in zip(batch, probabilities):
                out[i] = (float(p[yes]), float(p[no]))
        return out


class Screened:
    """The small model drops quotes that are clearly beside the point, and the large one judges the rest.

    Nothing is proven, or contradicted, without the large model. What can go wrong is that the small one drops a good
    quote. ``SCREEN`` was chosen on the sentences of ``measure.py drafts`` (it keeps 167 of the 169 quotes that the large
    model accepts there), not on the SciFact claims that the README reports.
    """
    SCREEN = 0.1

    def __init__(self, small, large):
        self.small, self.large = small, large

    def scores(self, pairs: list[Pair]) -> list[Score]:
        first = self.small.scores(pairs)
        kept = [i for i, (entailment, _) in enumerate(first) if entailment >= self.SCREEN]
        judged = dict(zip(kept, self.large.scores([pairs[i] for i in kept]) if kept else ()))
        return [judged.get(i, (entailment, 0.0)) for i, (entailment, _) in enumerate(first)]


class Cache:
    """Scores by (model, quote, sentence), so that a second check of the same text takes no model time."""

    def __init__(self, path: Path | None = None):
        base = os.getenv("BACKEDBY_CACHE") or os.getenv("XDG_CACHE_HOME") or os.getenv("LOCALAPPDATA") or Path.home() / ".cache"
        self.path = path or Path(base) / "backedby" / "scores.db"

    def _open(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=10)
        db.execute("create table if not exists score (key text primary key, entailment real, contradiction real)")
        return db

    def get(self, keys: list[str]) -> dict[str, Score]:
        out: dict[str, Score] = {}
        try:
            db = self._open()
            try:
                for at in range(0, len(keys), 500):
                    part = keys[at:at + 500]
                    rows = db.execute(f"select * from score where key in ({','.join('?' * len(part))})", part)
                    out.update((k, (e, c)) for k, e, c in rows)
            finally:
                db.close()
        except (sqlite3.Error, OSError):
            pass                                # a cache that can't be read only costs time
        return out

    def put(self, scores: dict[str, Score]) -> None:
        try:
            db = self._open()
            try:
                with db:
                    db.executemany("insert or replace into score values (?, ?, ?)",
                                   [(k, e, c) for k, (e, c) in scores.items()])
            finally:
                db.close()
        except (sqlite3.Error, OSError):
            pass
