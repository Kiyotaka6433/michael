"""Decides, for each sentence, whether some quote in the sources proves it.

The steps run from cheap to expensive, and only sentences that still have no proof go on to the next one:

1. the closest quote (one to three sentences in a row)
2. other close quotes, and the whole paragraph around the best ones
3. close quotes again with the document title in front, which tells the model who "it" is
4. two separate quotes from one passage, joined
5. "more than 78 reviews" with the number of the source, "80 reviews", if arithmetic says that one proves the other
6. a sentence with two facts split in two, each half proven on its own

A quote that starts with "It ..." is only tried with something that says what "it" is: the sentence before, or the
title. Once a quote of several sentences proves something, its parts are tried too, to show the shortest one.

A quote counts only if the model is at least ``threshold`` sure that the sentence follows from it, and only if the
numbers and formulas in the sentence agree with the paragraph the quote comes from.
"""
import re
from dataclasses import dataclass
from typing import Protocol

from rapidfuzz import fuzz

from . import amounts, figures
from .sources import Index, Passage
from .subjects import VERB, starts_with_pronoun
from .text import Span, flat

PARTIAL = 0.40                 # below this nothing in the sources is even close
CONTEXT = 0.90                 # more surrounding text lets vaguer sentences through, so it needs a higher score
CONTRADICTED = 0.95
TITLED_OVERLAP = 70            # the title only says who "it" is: the wording has to be in the quote itself
SAME_WORDS = 60                # enough shared words to say "the source has another number"
PARAGRAPH_CHARS = 1500


class Judge(Protocol):
    def scores(self, pairs: list[tuple[str, str]]) -> list[tuple[float, float]]: ...


@dataclass
class Evidence:
    passage: Passage
    spans: list[Span]
    entailment: float = 0.0
    contradiction: float = 0.0
    how: str = ""
    problem: str = ""              # a number or formula that disagrees with the source
    read_as: str = ""              # the sentence that was judged, if not the one of the text

    @property
    def quote(self) -> str:
        return " … ".join(flat(self.passage.text[s:e]) for s, e in self.spans)

    @property
    def where(self) -> str:
        return self.passage.where(self.spans[0][0])


@dataclass
class Outcome:
    proof: list[Evidence]                      # several for a sentence that was proven in parts
    closest: Evidence | None = None            # the best quote that was not enough
    against: Evidence | None = None            # a quote that says the opposite


def verify(claims: list[str], index: Index, judge: Judge, threshold: float, parts: bool = True) -> list[Outcome]:
    outcomes = [Outcome([]) for _ in claims]
    nearby = [_windows(c, index) for c in claims]
    passages = [list(dict.fromkeys(p for p, _ in n)) for n in nearby]

    def attempt(propose, bar=threshold):
        """Scores what ``propose(i)`` returns, (premise, evidence) pairs, for every sentence without a proof yet."""
        jobs = [(i, premise, e) for i, o in enumerate(outcomes) if not o.proof for premise, e in propose(i)]
        for (i, _, e), (yes, no) in zip(jobs, judge.scores([(p, e.read_as or claims[i]) for i, p, e in jobs]) if jobs else ()):
            e.entailment, e.contradiction = yes, no
            _record(outcomes[i], claims[i], e, bar)

    clear = [[w for w in n if not _vague(*w)] for n in nearby]
    attempt(lambda i: [_plain(w) for w in clear[i][:1]])
    attempt(lambda i: [_plain(w) for w in clear[i][1:8]])
    attempt(lambda i: _in_paragraph(nearby[i]), max(threshold, CONTEXT))
    attempt(lambda i: _titled(claims[i], nearby[i]))
    attempt(lambda i: _joined(claims[i], passages[i][:2]), max(threshold, CONTEXT))
    attempt(lambda i: _with_amounts(claims[i], nearby[i]))
    _shorten(outcomes, claims, judge, threshold)
    if parts:
        split = {i: pieces for i, o in enumerate(outcomes) if not o.proof and (pieces := split_claim(claims[i]))}
        flat_parts = [p for pieces in split.values() for p in pieces]
        results = iter(verify(flat_parts, index, judge, threshold, parts=False) if flat_parts else ())
        for i, pieces in split.items():
            found = [next(results) for _ in pieces]
            if all(f.proof for f in found):
                outcomes[i].proof = [e for f in found for e in f.proof]
                for e in outcomes[i].proof:
                    e.how = e.how if e.read_as else "one quote for each part of the sentence"
            elif failed := next((f.closest for f in found if not f.proof and f.closest and f.closest.problem), None):
                outcomes[i].closest = failed
    for claim, outcome, windows in zip(claims, outcomes, nearby):
        _explain(claim, outcome, windows)
    return outcomes


def _shorten(outcomes: list[Outcome], claims: list[str], judge: Judge, threshold: float) -> None:
    """Replaces a proof of two or three sentences in a row by a part of it that is proof enough."""
    jobs = []
    for i, o in enumerate(outcomes):
        if o.proof and len(o.proof[0].spans) == 1 and not o.proof[0].how:
            p, (start, end) = o.proof[0].passage, o.proof[0].spans[0]
            jobs += [(i, Evidence(p, [w])) for w in _quotes(p)
                     if start <= w[0] and w[1] <= end and w != (start, end) and not _vague(p, w)]
    for (i, e), (yes, no) in zip(jobs, judge.scores([(e.quote, claims[i]) for i, e in jobs]) if jobs else ()):
        e.entailment, e.contradiction = yes, no
        _record(outcomes[i], claims[i], e, threshold)


def _explain(claim: str, outcome: Outcome, windows) -> None:
    """A sentence that fails although a quote has almost the same words often has another number or formula."""
    e = outcome.closest
    if outcome.proof or not windows or (e and (e.problem or e.entailment >= PARTIAL)):
        return
    if _overlap(claim, *windows[0]) >= SAME_WORDS:
        near = Evidence(windows[0][0], [windows[0][1]])
        if problems := figures.check(claim, _paragraphs(near)).problems:
            near.problem, near.entailment = "; ".join(problems), e.entailment if e else 0.0
            outcome.closest = near


def _record(outcome: Outcome, claim: str, e: Evidence, bar: float) -> None:
    if e.entailment >= min(bar, PARTIAL):
        source = _paragraphs(e)
        problems = figures.check(e.read_as or claim, source).problems
        if not e.read_as and (wrong := amounts.contradiction(claim, source)):
            problems = [wrong]
        e.problem = "; ".join(problems)
    if e.entailment >= bar and not e.problem:
        best = outcome.proof[0] if outcome.proof else None
        if best is None or (_size(e), -e.entailment) < (_size(best), -best.entailment):     # the shortest quote
            outcome.proof = [e]
    elif outcome.closest is None or e.entailment > outcome.closest.entailment:
        outcome.closest = e
    if not e.how and e.contradiction >= CONTRADICTED and (outcome.against is None or _size(e) < _size(outcome.against)):
        outcome.against = e


def _size(e: Evidence) -> int:
    return sum(end - start for start, end in e.spans)


# ---------------------------------------------------------------- quotes to try
def _windows(claim: str, index: Index, top: int = 3) -> list[tuple[Passage, Span]]:
    """The closest quotes by shared words, at most ``top`` from each of the best passages."""
    found = []
    for p in index.search(claim, 5):
        ranked = sorted(((_overlap(claim, p, w), w[0] - w[1], w) for w in _quotes(p)), reverse=True)
        ranked = ranked[:top] + [r for r in ranked[top:] if not _vague(p, r[2])][:1]
        found += [(score, size, p, w) for score, size, w in ranked]
    found.sort(key=lambda f: (-f[0], -f[1]))
    return [(p, w) for _, _, p, w in found]


def _quotes(p: Passage, longest: int = 3) -> list[Span]:
    return [(b[i][0], b[j][1]) for b in p.blocks for i in range(len(b)) for j in range(i, min(i + longest, len(b)))]


def _vague(p: Passage, span: Span) -> bool:
    return starts_with_pronoun(p.text[span[0]:span[1]])


def _head(p: Passage) -> str:
    return f"{p.title} - {p.heading}: " if p.heading else f"{p.title}: "


def _overlap(claim: str, p: Passage, span: Span) -> float:
    return fuzz.token_set_ratio(claim.lower(), flat(p.text[span[0]:span[1]]).lower())


def _plain(window) -> tuple[str, Evidence]:
    e = Evidence(window[0], [window[1]])
    return e.quote, e


def _in_paragraph(windows) -> list[tuple[str, Evidence]]:
    out = {}
    for p, span in windows[:2]:
        around = _paragraph(p, span)
        if around != span:
            e = Evidence(p, [around], how="read together with its paragraph")
            out[id(p), around] = ((_head(p) if _vague(p, around) else "") + e.quote, e)
    return list(out.values())


def _titled(claim: str, windows) -> list[tuple[str, Evidence]]:
    out = []
    for p, span in windows[:5]:
        if _overlap(claim, p, span) >= TITLED_OVERLAP:
            e = Evidence(p, [span], how="read with the title of its source")
            out.append((_head(p) + e.quote, e))
    return out


def _with_amounts(claim: str, windows) -> list[tuple[str, Evidence]]:
    out = []
    for p, span in windows[:5]:
        quote = flat(p.text[span[0]:span[1]])
        for e in amounts.exact(claim, quote):
            if not _vague(p, span):
                out.append((quote, Evidence(p, [span], how=e.how, read_as=e.text)))
            if _overlap(e.text, p, span) >= TITLED_OVERLAP:
                out.append((_head(p) + quote, Evidence(p, [span], how=e.how, read_as=e.text)))
    return out


def _joined(claim: str, passages: list[Passage]) -> list[tuple[str, Evidence]]:
    out = []
    for p in passages:
        ranked = sorted(_quotes(p), key=lambda w: (-_overlap(claim, p, w), w[1] - w[0]))
        first = ranked[0]
        second = next((w for w in ranked[1:] if w[1] <= first[0] or w[0] >= first[1]), None)
        if second and not _vague(p, min(first, second)):
            e = Evidence(p, sorted([first, second]), how="two quotes together")
            out.append((e.quote, e))
    return out


def _paragraph(p: Passage, span: Span) -> Span:
    for b in p.blocks:
        start, end = b[0][0], b[-1][1]
        if start <= span[0] and span[1] <= end:
            if end - start <= PARAGRAPH_CHARS:
                return start, end
            near = [s for s in b if s[0] >= span[0] - PARAGRAPH_CHARS // 2 and s[1] <= span[1] + PARAGRAPH_CHARS // 2]
            return min(span[0], near[0][0]) if near else span[0], max(span[1], near[-1][1]) if near else span[1]
    return span


def _paragraphs(e: Evidence) -> str:
    """Where the numbers of a sentence may come from. "Find all x for which:" goes on in the next paragraph."""
    out = []
    for span in e.spans:
        start, end = _paragraph(e.passage, span)
        if e.passage.text[start:end].rstrip().endswith(":"):
            end = next((b[-1][1] for b in e.passage.blocks if b[0][0] >= end), end)
        out.append(e.passage.text[start:end])
    return "\n\n".join(out)


# ---------------------------------------------------------------- sentences with two facts
_JOIN = re.compile(rf",?\s+and\s+(?=(?:it\s+|its\s+|they\s+|their\s+)?{VERB}\b)|,\s+which\s+(?={VERB}\b)|;\s+")


def split_claim(sentence: str) -> list[str] | None:
    """"Merge sort is stable and runs in O(n log n)." -> "Merge sort is stable.", "Merge sort runs in O(n log n)."
    None unless the sentence has a short subject that clearly belongs to both halves."""
    body = sentence.rstrip(" .")
    verb = re.search(rf"\b{VERB}\b", body)
    subject = body[:verb.start()].strip().rstrip(",") if verb else ""
    pieces = _JOIN.split(body)
    if not 1 <= len(subject.split()) <= 8 or len(pieces) < 2:
        return None
    parts = [pieces[0].strip()]
    for piece in pieces[1:]:
        piece = re.sub(r"^(it|they)\s+", "", piece.strip(), flags=re.I)
        piece = re.sub(r"^(its|their)\s+", lambda _: f"{subject}'s ", piece, flags=re.I)
        parts.append(piece if piece.lower().startswith(subject.lower()) else f"{subject} {piece}")
    parts = [p.rstrip(" ,.") + "." for p in parts]
    return parts if all(len(p.split()) >= 3 for p in parts) else None
