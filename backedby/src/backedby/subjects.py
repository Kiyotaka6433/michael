"""Who is "it"? A model that judges one sentence at a time can't know, and will happily accept "It works with
negative weights", written about Dijkstra's algorithm, because of a quote about Bellman-Ford."""
import re

VERB = (r"(?:is|are|was|were|can|could|may|will|must|has|have|had|does|uses?|runs?|merges|combines|returns?|computes?|"
        r"finds?|supports?|requires?|needs?|takes?|works?|maintains?|stores?|selects?|builds?|allows?|provides?|"
        r"achieves?|introduces?|introduced|proposes?|proposed|reduces?|improves?|detects?|solves?|guarantees?|produces?|"
        r"gives?|holds?|states?|defines?|describes?|contains?|keeps?|makes?|shows?|became|began|won|wrote|published|"
        r"discovered|invented|developed|created|founded|released)")
_KIND = r"(?:algorithm|method|data structure|structure|technique|approach|procedure|theorem|function|model|test|system|" \
        r"process|tool|library|language|framework|protocol|paper|study|company|book)s?"
_PRONOUN = re.compile(rf"(?:(it|they|he|she|this|these|those|that)(?=\s+(?:\w+ly\s+|also\s+|then\s+)?{VERB}\b)|"
                      rf"(its|their|his|her)(?=\s)|(?:this|these|the|that|such)\s+{_KIND}\b(?!\s+(?:of|for|that|which|by|in)\b)|"
                      r"(it|they|he|she|both|neither|this|these|those)\b)", re.I)
_VERB_AFTER = re.compile(rf"\b{VERB}\b")


def starts_with_pronoun(sentence: str) -> bool:
    return bool(_PRONOUN.match(sentence.lstrip("\"'“‘(*_ ")))


def subject_of(sentence: str) -> str | None:
    """"In 1956, Dijkstra's algorithm was ..." -> "Dijkstra's algorithm". None if that is not clear."""
    verb = _VERB_AFTER.search(sentence)
    if not verb:
        return None
    subject = sentence[:verb.start()].strip(" ,").rsplit(", ", 1)[-1].strip()
    subject = re.sub(r"\s+(?:\w+ly|also|then|often|never|always)$", "", subject)
    if not 1 <= len(subject.split()) <= 8 or re.match(r"(?:there|here|when|if|while|what|who|how|one|we|you|i)\b", subject, re.I):
        return None
    return None if starts_with_pronoun(sentence) else subject


def resolve(sentence: str, subject: str) -> str:
    """"Its running time is ..." with "Merge sort" -> "Merge sort's running time is ..."."""
    owner = lambda m: f"{subject}'s" if m.group(2) else subject
    return _PRONOUN.sub(owner, sentence, count=1)
