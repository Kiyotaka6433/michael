"""The public interface: check a text against sources."""
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .nli import load_judge
from .sources import Index, load
from .subjects import names_its_kind, resolve, starts_with_pronoun, subject_of
from .text import blocks, headings, mask, plain, sentences
from .verify import PARTIAL, Judge, verify

SUPPORTED, PARTLY, UNSUPPORTED = "supported", "partial", "unsupported"


@dataclass
class Sentence:
    text: str
    line: int
    verdict: str                                  # "supported", "partial" or "unsupported"
    score: float                                  # how sure the model is that the quote proves the sentence
    quotes: list[dict] = field(default_factory=list)          # [{"quote", "where"}]; the closest one if not supported
    note: str = ""
    read_as: str = ""                             # the sentence that was checked, if "It ..." had to be resolved
    contradicted_by: dict | None = None           # {"quote", "where"} that says the opposite


@dataclass
class Report:
    sentences: list[Sentence]
    files: int = 0
    passages: int = 0

    def count(self, verdict: str) -> int:
        return sum(s.verdict == verdict for s in self.sentences)

    @property
    def ok(self) -> bool:
        """Every sentence is supported."""
        return all(s.verdict == SUPPORTED for s in self.sentences)

    def to_dict(self) -> dict:
        return {"summary": {v: self.count(v) for v in (SUPPORTED, PARTLY, UNSUPPORTED)}
                | {"sentences": len(self.sentences), "files": self.files, "passages": self.passages},
                "sentences": [asdict(s) for s in self.sentences]}


class Checker:
    """Keeps the model loaded between checks.

    ``model``: "large" (default), "fast" (the small model picks the quotes that the large one judges), "small" (about 6
    times faster, misses more), or the name of any NLI model on Hugging Face. ``threshold``: how sure the model must be, 0 to 1, before a sentence counts as supported.
    """

    def __init__(self, model: str = "large", threshold: float = 0.9, cache: bool = True, judge: Judge | None = None):
        if not PARTIAL < threshold <= 1:
            raise ValueError(f"threshold must be above {PARTIAL} and at most 1")
        self.threshold = threshold
        self.judge = judge or load_judge(model, cache)

    def check(self, text: str, sources, exclude: Path | None = None) -> Report:
        """``sources``: a file or folder, a list of them, ``{name: text}``, or an ``Index`` from ``load()``."""
        index = sources if isinstance(sources, Index) else load(sources, exclude)
        found = claims_of(text)
        outcomes = verify([c.read_as or c.text for c in found], index, self.judge, self.threshold)
        return Report([_sentence(c, o) for c, o in zip(found, outcomes)], index.files, len(index.passages))


def check(text: str, sources, **options) -> Report:
    """Checks one text. Use ``Checker`` for several, so that the model is loaded only once."""
    return Checker(**options).check(text, sources)


@dataclass
class Claim:
    text: str
    line: int
    read_as: str = ""
    unclear: str = ""                             # the pronoun nobody could resolve


def claims_of(text: str) -> list[Claim]:
    """The sentences that state something. Questions and fragments are left out."""
    masked, out = mask(text), []
    titles = headings(masked)
    subject = None
    for number, block in enumerate(blocks(masked)):
        while titles and titles[0][0] < block[0]:
            title = titles.pop(0)[1]
            # "# Merge sort", then "It is ...". A later heading ("Results") is a topic, not a subject.
            subject = title if number == 0 and len(title.split()) <= 4 else None
        for start, end in sentences(masked, block):
            sentence = plain(masked[start:end])
            if len(sentence.split()) < 4 or sentence.endswith(("?", ":")):
                continue
            claim = Claim(sentence, masked.count("\n", 0, start) + 1)
            if not starts_with_pronoun(sentence):
                subject = subject_of(sentence)
            elif read_as := subject and resolve(sentence, subject):
                claim.read_as = read_as
            else:
                claim.unclear, subject = "" if names_its_kind(sentence) else sentence.split()[0], None
            out.append(claim)
    return out


def _sentence(claim: Claim, outcome) -> Sentence:
    cite = lambda e: {"quote": e.quote, "where": e.where}
    s = Sentence(claim.text, claim.line, UNSUPPORTED, 0.0, read_as=claim.read_as)
    if outcome.proof:
        s.verdict, s.score = SUPPORTED, round(min(e.entailment for e in outcome.proof), 3)
        s.quotes = list({(q["quote"], q["where"]): q for q in map(cite, outcome.proof)}.values())
        s.note = "; ".join(e.how for e in outcome.proof if e.read_as) or outcome.proof[0].how
        if claim.unclear:
            s.verdict, s.note = PARTLY, f"the text does not say what “{claim.unclear}” is"
        return s
    best = outcome.closest
    if best is None:
        s.note = "nothing in the sources shares its words"
        return s
    s.score, s.quotes, s.note = round(best.entailment, 3), [cite(best)], best.problem
    if best.entailment >= PARTIAL and not best.problem:
        s.verdict = PARTLY
    elif outcome.against:
        s.contradicted_by = cite(outcome.against)
    return s
