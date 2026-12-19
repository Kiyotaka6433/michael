"""Who is "it"? A model that judges one sentence at a time can't know, and will happily accept "It works with
negative weights", written about Dijkstra's algorithm, because of a quote about Bellman-Ford.

A pronoun is replaced only if the sentence before it has one plain subject. In every other case it stays, and the checker
reports the sentence as unclear: a wrong guess would be worse than none.
"""
import re

# Verbs after which two halves of a sentence can be told apart (see verify.split_claim)
VERB = (r"(?:is|are|was|were|can|could|may|will|must|has|have|had|does|uses?|runs?|merges|combines|returns?|computes?|"
        r"finds?|supports?|requires?|needs?|takes?|works?|maintains?|stores?|selects?|builds?|allows?|provides?|"
        r"achieves?|introduces?|introduced|proposes?|proposed|reduces?|improves?|detects?|solves?|guarantees?|produces?|"
        r"gives?|holds?|states?|defines?|describes?|contains?|keeps?|makes?|shows?|became|began|won|wrote|published|"
        r"discovered|invented|developed|created|founded|released)")
# The ones that are hardly ever nouns: "the first benchmark runs" has no verb in it
_SURE_VERB = (r"(?:is|are|was|were|can|could|may|will|must|has|have|had|does|do|uses|runs(?=\s+(?:in|on|at|with)\b)|"
              r"combines|returns|computes|finds|requires|needs|takes|works|maintains|stores|selects|builds|allows|provides|"
              r"achieves|introduced|proposed|reduces|improves|detects|solves|guarantees|produces|gives|holds|defines|"
              r"describes|contains|keeps|makes|became|began|won|wrote|discovered|invented|developed|founded)")
_KIND = (r"(?:algorithm|method|data structure|structure|technique|approach|procedure|theorem|function|model|test|system|"
         r"process|tool|library|language|framework|protocol|paper|study|company|book)s?")
_NOT_REFERRING = re.compile(r"it\s+(?:is|was|seems)\s+(?:\w+ly\s+)?(?!\w*ed\b|able\b|due\b|up\b)\w+\s+(?:that|to|whether)\b", re.I)
_PRONOUN = re.compile(
    rf"(?:(?P<name>it|they|he|she)\b(?![\"”])|(?P<owner>its|their|his|her)(?=\s)|"
    rf"(?P<loose>this|these|those|that|both|neither)(?=\s+(?:\w+ly\s+|also\s+|then\s+)?{_SURE_VERB}\b)|"
    rf"(?P<kind>(?:this|these|the|that|such)\s+{_KIND})\b(?!\s+(?:of|for|that|which|by|in|with|from)\b))", re.I)
_SUBJECT = re.compile(
    r"(?:(?:in|on|at|by|for|after|since|during|from|today|originally|unlike)\b[^,;:()]{0,40}, )?"       # "In 1956, "
    rf"(?P<subject>[^,;:()|–—]{{2,80}}?)\s+(?:\w+ly\s+|also\s+|often\s+|never\s+|always\s+)*{_SURE_VERB}\b", re.I)
_NOT_PLAIN = re.compile(
    r"\b(?:and|or|but|nor|so|that|which|who|whose|what|when|where|while|if|because|although|how|why|not|no|only|than|there|"
    r"here|nothing|everything|anything|one|you|we|i|each|every|some|many|most|few|all|it|they|this|these|those)\b", re.I)


def _pronoun(sentence: str) -> re.Match | None:
    sentence = sentence.lstrip("\"'“‘(*_ ")
    return None if _NOT_REFERRING.match(sentence) else _PRONOUN.match(sentence)


def starts_with_pronoun(sentence: str) -> bool:
    return bool(_pronoun(sentence))


def names_its_kind(sentence: str) -> bool:
    """"The algorithm is ...": not clear by itself, but often clear from the text as a whole."""
    m = _pronoun(sentence)
    return bool(m and m["kind"])


def subject_of(sentence: str) -> str | None:
    """"In 1956, Dijkstra's algorithm was ..." -> "Dijkstra's algorithm". None if that is not clear."""
    found = None if starts_with_pronoun(sentence) else _SUBJECT.match(sentence)
    if not found:
        return None
    subject = found["subject"].strip()
    return None if _NOT_PLAIN.search(subject) or len(subject.split()) > 6 else subject


def resolve(sentence: str, subject: str) -> str | None:
    """"Its running time is ..." with "Merge sort" -> "Merge sort's running time is ...". None if they don't fit."""
    m = _pronoun(sentence)
    if not m or m["loose"]:                              # "This is ..." may mean the whole sentence before
        return None
    word = m.group().lower()
    last = subject.split()[-1]
    plural = last.endswith("s") and not last.endswith(("ss", "'s", "’s"))
    if not (plural and last[0].isupper()):               # names such as Redis and Williams can be either
        if plural and (word in ("it", "its") or m["kind"] and not word.endswith("s")):
            return None
        if not plural and (word in ("they", "their") or m["kind"] and word.endswith("s")):
            return None
    start = sentence.index(m.group())
    owner = "'" if plural else "'s"
    return sentence[:start] + subject + (owner if m["owner"] else "") + sentence[start + len(m.group()):]
