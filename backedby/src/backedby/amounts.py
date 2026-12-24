"""Sentences that compare an amount: "more than 78 reviews", when the source says "80 reviews".

A language model is unsure about 80 > 78, so the work is split. Arithmetic checks the number, and the model only has to
judge the sentence with the number of the source in it: "80 reviews". Both have to hold.

This is only right for a sentence that states one measured amount. "Temperatures above 30 degrees kill the virus" is a
rule, and a source about 35 degrees does not prove it. Such sentences are left alone, and so is everything unclear: a
missed sentence costs less than a wrong one.
"""
import math
import re
from dataclasses import dataclass, replace
from itertools import islice, product

_COMPARISONS = {
    ">": r"more than|greater than|higher than|over|above|exceeding|upwards of",
    "<": r"less than|fewer than|lower than|under|below",
    ">=": r"at least|no less than|no fewer than|a minimum of",
    "<=": r"at most|no more than|a maximum of",
}
_PROVES = {">": {">", ">="}, "<": {"<", "<="}, ">=": {">="}, "<=": {"<="}}
_SCALES = {"thousand": 1e3, "k": 1e3, "lakh": 1e5, "million": 1e6, "m": 1e6, "mn": 1e6, "crore": 1e7, "billion": 1e9,
           "bn": 1e9, "trillion": 1e12}
_ANY = "|".join(_COMPARISONS.values())
_MONEY = r"(?:US)?[$£€₹¥]\s*|Rs\.?\s*"
_NUMBER = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_SCALE = r"(?:\s*(?:thousand|lakh|million|crore|billion|trillion)s?\b|\s?(?:mn|bn|[MKk])\b)"
_AMOUNT = re.compile(rf"(?P<compared>\b(?:{_ANY})\s+)?(?P<money>{_MONEY})?(?<![\w.,/^_{{])(?P<number>{_NUMBER})"
                     rf"(?P<scale>{_SCALE})?(?![\w{{])", re.I)
_YEAR = re.compile(r"\b(?P<when>after|before)\s+(?P<year>1\d{3}|20\d{2})\b(?!\s*(?:,\s*\d|[A-Za-z]+s\b|%))", re.I)
_MONTH = r"(?:Jan|Febr?|Mar|Apr|May|June?|July?|Aug|Sept?|Oct|Nov|Dec)[a-z]*\.?"
_BEFORE_YEAR = re.compile(rf"\b(?:in|since|by|from|during|until|of|early|mid|late|spring|summer|autumn|fall|winter|"
                          rf"{_MONTH}(?:\s+\d{{1,2}}\s*,)?)\s+$", re.I)
_UNSURE = re.compile(rf"(?:\b(?:about|around|approximately|approx\.?|roughly|nearly|almost|some|circa|up to|close to|"
                     rf"estimated|between)|~|≈)\s*(?:{_MONEY})?$", re.I)
_DAY = re.compile(rf"\b{_MONTH}\s*$", re.I), re.compile(rf"\s*(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH}\b", re.I)
_SCORE = (re.compile(r"\b(?:score|rating|average)\s+(?:is |was )?(?:of\s+|above\s+|below\s+)?$", re.I),
          re.compile(r"\s*/\s*\d|\s*out of\s+\d+\b(?!\s*[A-Za-z])"))
_DURATION = re.compile(r"\s*(?:\w+\s+)?(?:second|minute|hour|day|night|week|month|year|decade|centur)", re.I)

# Words of a rule, a possibility or a denial. One measured case proves none of them.
_NO_STATEMENT = re.compile(
    r"\b(?:not|no|never|none|nor|neither|without|only|if|when|whenever|unless|any|every|all|each|can|could|may|might|"
    r"must|should|would|will|cannot|per|usually|typically|always)\b|n['’]t\b", re.I)
_DONE = (r"(?:has|have|had|was|were|been|sold|made|won|took|cost|got|gave|held|drew|spent|paid|wrote|rose|grew|fell|ran|"
         r"(?!(?:aged|need|speed|seed|feed|breed|indeed|exceed|hundred|red|bed|shed)\b)[a-z]+ed)")
_STATES = rf"(?:{_DONE}|is|are|holds?|sells|costs|contains?|includes?|weighs?|spans?|gross(?:es)?|earns?|scores?|gets?|gives?)"
_FINITE = re.compile(rf"\b{_STATES}\b", re.I)
_BEFORE = re.compile(
    rf"(?:\b{_STATES}|\bcarried out|\bbased on|\bby|,\s*with|\bincluding|\b(?:sell|earn|gross|receiv|reach)ing|"
    r"\b(?:and|but|while)|\b(?:total|rating|score|average)|"
    r"(?<!\bat )(?<!\bin )(?<!\bfor )\b(?:a|an|the|its|their)\s+(?:[\w-]+\s+){1,4}?of|\ba total of)\s*$", re.I)
_THERE = re.compile(r"\bthere\s+(?:is|are|was|were|has been|have been|had been)\b.*\bwith\s*$", re.I)
_ONE_CASE = re.compile(r"\b(?:at|in|for|among|with)\s+(?:a|an)\s+(?!total\b)(?:[\w-]+\s+){1,3}of\s*$", re.I)
_DONE_LATER = re.compile(rf"\b{_DONE}\b", re.I)
_ANY_ONE = re.compile(r"(?:A|An)\s+[a-z]")                 # "A normal heart rate is ...", but not "A Bad Moms Christmas has ..."
_ALL_OF_THEM = re.compile(                                  # "Laptops cost ...", but not "The Rams have ..."
    rf"(?!(?:the|these|those|his|her|its|their|our|my|your|there|{_ANY})\b|\d)(?:[\w-]+\s+){{1,4}}?(?<!there )"
    r"(?:are|have|cost|earn|weigh|hold|contain|include|get|sell|gross|give|make|take)\b", re.I)
_PAST = re.compile(rf"\b(?!(?:has|have|cost)\b){_DONE}\b", re.I)


@dataclass(frozen=True)
class Amount:
    start: int
    end: int
    value: float
    relation: str                # "=" for a plain number, "~" for "about 80"
    kind: str                    # "%", "money", "year", "score", "count" or "decimal": only the same kind is compared
    shown: str                   # as written, without the comparison
    money: str
    noun: frozenset[str]         # the words after it: "confirmed cases"


@dataclass(frozen=True)
class Exact:
    text: str                    # the sentence with the amounts of the source
    how: str


def exact(claim: str, source: str) -> list[Exact]:
    """The sentence with every comparison replaced by an amount of ``source`` that proves it. Empty if there is none."""
    bounds = _bounds(claim)
    if not bounds:
        return []
    found = _amounts(source)
    options = []
    for b in bounds:
        near = sorted(_same(b, found), key=lambda a: abs(math.log((a.value or .1) / (b.value or .1))))
        if not near or not _proves(near[0], b):              # a number further away that fits is about something else
            return []
        options.append([a for a in near if _proves(a, b)])
    out = {}
    for chosen in islice(product(*(o[:3] for o in options)), 6):
        text = claim
        for b, a in reversed(list(zip(bounds, chosen))):
            text = text[:b.start] + ("in " if b.kind == "year" else "") + _written(a, b.money) + text[b.end:]
        text = text[:1].upper() + text[1:] if claim[:1].isupper() else text
        said = " and ".join(f"{_written(a, a.money.strip())} ({claim[b.start:b.end].lower()})" for b, a in zip(bounds, chosen))
        out.setdefault(text, Exact(text, f"the source says {said}"))
    return list(out.values())


def contradiction(claim: str, source: str) -> str | None:
    """"More than 65", when the source says exactly 65 and nothing that is more."""
    found = _amounts(source)
    for b in _bounds(claim):
        same = _same(b, found)
        if b.relation in "<>" and b.kind != "year" and not any(_proves(a, b) for a in same):
            if equal := next((a for a in same if a.relation == "=" and a.value == b.value), None):
                return f"the source says {equal.shown}, not {claim[b.start:b.end].lower()}"
    return None


def _written(a: Amount, money: str) -> str:
    word = "" if a.relation == "=" else _COMPARISONS[a.relation].split("|")[0] + " "
    return word + money + a.shown


def _proves(a: Amount, b: Amount) -> bool:
    if a.relation == "~":
        return False
    if a.relation != "=":                                   # "more than 10 million" proves "more than 9 million"
        return b.relation in _PROVES[a.relation] and (a.value >= b.value if ">" in a.relation else a.value <= b.value)
    return {">": a.value > b.value, "<": a.value < b.value, ">=": a.value >= b.value, "<=": a.value <= b.value}[b.relation]


def _same(bound: Amount, found: list[Amount]) -> list[Amount]:
    """Amounts of the same kind, and of the same thing if the source uses the same word for it."""
    same = [a for a in found if a.kind == bound.kind]
    return [a for a in same if a.noun & bound.noun] or same


def _bounds(claim: str) -> list[Amount]:
    """The comparisons of a sentence that states measured amounts. Empty if one of them may be something else."""
    if _NO_STATEMENT.search(re.sub(r"\bno (?:more|less|fewer) than\b", "", claim, flags=re.I)):
        return []
    out = [_amount(claim, m) for m in _AMOUNT.finditer(claim) if m["compared"]]
    for m in _YEAR.finditer(claim):
        out.append(Amount(m.start(), m.end(), float(m["year"]), ">" if m["when"].lower() == "after" else "<", "year",
                          m["year"], "", frozenset()))
    out.sort(key=lambda b: b.start)
    return out if all(_measured(claim, b) for b in out) else []


def _measured(claim: str, b: Amount) -> bool:
    before, after = claim[:b.start], claim[b.end:]
    if (_ANY_ONE.match(claim) or _ALL_OF_THEM.match(claim)) and not _PAST.search(claim):
        return False
    if b.kind == "year":
        return bool(_DONE_LATER.search(before)) and not re.search(r"\b(?:years?|decades?|period|time)\s*$", before, re.I)
    if b.kind == "count" and claim[b.start:].lower().startswith("over") and _DURATION.match(after):
        return False
    if not before.strip() or before.rstrip().endswith(","):                    # "More than 12,000 patients were ..."
        return bool(_DONE_LATER.search(after) or _DONE_LATER.search(before))
    if _THERE.search(before):
        return True
    if not _BEFORE.search(before) or _ONE_CASE.search(before):
        return False
    return bool(_FINITE.search(before) or re.search(r"\b(?:and|but|while)\s*$", before, re.I))


def _amounts(source: str) -> list[Amount]:
    out = []
    for m in _AMOUNT.finditer(source):
        before, after = source[:m.start()], source[m.end():]
        unsure = _UNSURE.search(before)
        if (re.search(r"\d\s*(?:[-–—]|to|and)\s*$", before) and _UNSURE.search(before[:-1])
                or re.search(r"[\d%]\s*[-–—]\s*$", before) or re.match(rf"\s*%?\s*[-–—]\s*(?:{_MONEY})?[\d\w]", after)
                or re.search(r"/\s*$|\bout of\s*$", before)
                or not m["scale"] and (_DAY[0].search(before) or _DAY[1].match(after))):
            continue                                        # 80–90, the 100 of 72/100, and 15 April
        amount = _amount(source, m)
        out.append(replace(amount, relation="~") if unsure else amount)
    return out


def _amount(text: str, m: re.Match) -> Amount:
    word = " ".join((m["compared"] or "").lower().split())
    relation = next((r for r, words in _COMPARISONS.items() if word in words.split("|")), "=") if word else "="
    scale = (m["scale"] or "").strip().lower()
    value = float(m["number"].replace(",", "")) * _SCALES.get(scale, _SCALES.get(scale.rstrip("s"), 1.0))
    after = text[m.end():]
    if re.match(r"\s*(?:%|per ?cent\b)", after):
        kind = "%"
    elif m["money"] or re.match(r"\s*(?:dollars|euros|pounds|rupees)\b", after, re.I):
        kind = "money"
    elif not word and not scale and re.fullmatch(r"1\d{3}|20\d{2}", m["number"]) and _BEFORE_YEAR.search(text[:m.start()]):
        kind = "year"
    elif not scale and (_SCORE[0].search(text[:m.start()]) or _SCORE[1].match(after)):
        kind = "score"
    else:
        kind = "count" if scale or "." not in m["number"] else "decimal"
    noun = re.findall(r"[a-z]{3,}", re.split(r"[.,;:()]", after.lower().lstrip(" %"))[0])[:3]
    return Amount(m.start(), m.end(), value, relation, kind, m["number"] + (m["scale"] or ""), m["money"] or "",
                  frozenset(w.rstrip("s") for w in noun) - {"and", "the", "with", "for", "from", "has", "have", "was", "were"})
