"""Compares the numbers and formulas of a sentence with those of its source.

A language model reads ``$O(n^2)$`` and ``$O(n \\log n)$``, or ``\\le`` and ``\\ge``, as almost the same text. Here
formulas are parsed with SymPy and compared by value, orders of growth by how fast they grow, and every number in
the sentence has to appear in the source.

A formula with nothing comparable in the source is "unchecked", never a mismatch. Without SymPy installed only
numbers and formulas written exactly alike are compared.
"""
import math
import random
import re
import warnings
from dataclasses import dataclass, field
from functools import lru_cache

# LaTeX relation -> its meaning. Longer spellings first: they are tried in this order.
RELATIONS = [(r"\\equiv", "="), (r"\\leqslant|\\leq?|<=", "<="), (r"\\geqslant|\\geq?|>=", ">="), (r"\\neq?|!=", "!="),
             (r"\\thickapprox|\\approx|\\simeq|\\sim|\\cong", "~"), (r"=", "="), (r"<|\\lt", "<"), (r">|\\gt", ">")]
NEGATED = {"=": "!=", "!=": "=", "<": ">=", ">=": "<", ">": "<=", "<=": ">", "~": "!~"}
SWAPPED = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}
# evidence relation -> (claims it proves, claims it contradicts); anything else is left to the NLI model. "=" against
# "<" is left too: "initially d = 0" and "afterwards d < 0" are both true in many algorithms
IMPLIES = {
    "=": ({"=", "<=", ">=", "~"}, {"!=", "!~"}),
    "!=": ({"!="}, {"="}),
    "<": ({"<", "<=", "!="}, {">", ">="}),
    ">": ({">", ">=", "!="}, {"<", "<="}),
    "<=": ({"<="}, {">", ">="}),
    ">=": ({">="}, {"<", "<="}),
    "~": ({"~"}, {"!~"}),
    "!~": ({"!~", "!="}, {"~", "="}),
}
MODULUS = re.compile(r"\\pmod\s*(\{[^{}]*\}|\w+)|\(\s*\\bmod\s*([^)]*)\)|\(\s*\\?mod\b[^()]*\)")
SYMBOL = re.compile(r"\\?[A-Za-z]+(_(\w|\{\w+\}))?|\d+(\.\d+)?")
ORDER = re.compile(r"^(?:\\mathcal\{O\}|O|Θ|Ω|\\Theta|\\Omega|\\operatorname\{O\})\s*(?:\\left)?\s*[(\[]")
NUMBER = re.compile(r"(?<![\w.$\\^_{])(\d+(?:[.,]\d+)?)(?:\s*%)?(?![\w}])")


# "$50 million" is money, "$5 + x$" is a formula. It is money if no dollar sign follows that could close a formula: there
# is none, a digit comes after it, or it opens something itself.
_MONEY = re.compile(r"(?<![\\$])\$(?=(?:\d| \d[\d.,]*\s*(?:thousand|million|billion|trillion|lakh|crore)s?\b)"
                    r"[^$\n]*(?:\n|\Z|\$\d|(?<=\s)\$(?:\S| \d)))")
_FORMULA = re.compile(r"\$\$(.+?)\$\$|(?<![\\$])\$(?!\$)([^\n$]+?)(?<![\\$])\$(?!\$)", re.S)


_PLAIN_ORDER = re.compile(r"(?<![\w\\])([OΘΩ])\(((?:[^()\n]|\([^()\n]*\)){1,40})\)")


@dataclass
class Figures:
    status: str = "unchecked"                 # match | mismatch | unchecked
    problems: list[str] = field(default_factory=list)


def formulas_in(text: str) -> list[str]:
    """The LaTeX between dollar signs, and orders of growth written as plain text or code: O(n log n)."""
    found = [display or inline for display, inline in _FORMULA.findall(re.sub(r"`[^`\n]+`", " ", text))]
    rest = _FORMULA.sub(" ", text).replace("²", "^2").replace("³", "^3")
    for symbol, argument in _PLAIN_ORDER.findall(rest):
        argument = re.sub(r"(?<![\\a-z])(log|sqrt|ln)\b", r"\\\1", argument)
        argument = re.sub(r"\\sqrt\s*\(([^()]*)\)", r"\\sqrt{\1}", argument).replace("\\sqrt n", "\\sqrt{n}")
        found.append(f"{symbol}({argument})")
    return found


# ------------------------------------------------------------------ LaTeX -> SymPy
def _clean(tex: str) -> str:
    tex = re.sub(r"\\(displaystyle|textstyle|left|right|big|Big|bigg|Bigg|,|;|!|quad|qquad)(?![a-zA-Z])", " ", tex)
    tex = re.sub(r"\\(mathrm|text|operatorname|mathit|mathbf|boldsymbol|mathbb)\{([^{}]*)\}", r"\2", tex)
    tex = tex.replace("\\cdot", "*").replace("\\times", "*").replace("\\lvert", "|").replace("\\rvert", "|")
    tex = re.sub(r"\\(?:bmod|mod)\b", r" \\bmod ", tex)
    return " ".join(tex.split()).strip(" .,;")


@lru_cache(maxsize=4096)
def to_sympy(tex: str):
    """A SymPy expression, or None when the LaTeX can't be parsed reliably."""
    tex = _clean(tex)
    if not tex or len(tex) > 160 or "\\begin" in tex or "\\sum" in tex or "\\prod" in tex or "\\int" in tex:
        return None
    try:
        from sympy import Expr
        from sympy.parsing.latex import parse_latex
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            e = parse_latex(tex)
        return e if isinstance(e, Expr) else None          # equations / relations inside a side: not comparable
    except Exception:
        return None


def _split_relation(tex: str):
    """'a^{p-1} \\equiv 1 \\pmod{p}' -> ('=', 'a^{p-1}', '1'); single expressions -> (None, tex, None)."""
    tex = MODULUS.sub("", re.sub(r"\\text\{([^{}]*)\}", r"\1", tex))               # modulus checked as text elsewhere
    tex = tex.replace("\\phi", "phi").replace("\\varphi", "phi")
    depth, i = 0, 0
    while i < len(tex):
        ch = tex[i]
        depth += ch in "{(["
        depth -= ch in "})]"
        if depth == 0:
            for rel, meaning in RELATIONS:
                m = re.match(rf"(\\not\s*)?(?:{rel})(?![a-zA-Z])" if "\\" in rel else rf"(\\not\s*)?(?:{rel})", tex[i:])
                if m:
                    return NEGATED[meaning] if m.group(1) else meaning, tex[:i].strip(), tex[i + m.end():].strip()
        i += 1
    return None, tex.strip(), None


def _order_arg(tex: str):
    m = ORDER.match(tex.strip())
    if not m:
        return None
    rest = tex.strip()[m.end():]
    depth, out = 1, []
    for ch in rest:
        depth += ch in "(["
        depth -= ch in ")]"
        if depth == 0:
            break
        out.append(ch)
    return "".join(out)


# ------------------------------------------------------------------ comparisons
def _values(expr, symbols, point):
    try:
        v = complex(expr.subs({s: point[s] for s in symbols}).evalf())
        return v if math.isfinite(v.real) and math.isfinite(v.imag) else None
    except Exception:
        return None


def equivalent(a, b, trials: int = 6) -> bool | None:
    """True / False when both evaluate at random points over the same symbols; None when not comparable."""
    sa, sb = a.free_symbols, b.free_symbols
    if sa != sb:
        return None
    if not sa:                       # constants: only plain arithmetic is comparable ("2^{10} = 1024"), never an
        from sympy import Function  # unknown function like \varphi(10) against some other number in the text
        if a.atoms(Function) or b.atoms(Function) or not (a.is_number and b.is_number):
            return None
    rng = random.Random(7)
    agree = tested = 0
    for _ in range(trials):
        point = {s: rng.choice([2, 3, 5, 7, 11]) + rng.random() for s in sa}
        va, vb = _values(a, sa, point), _values(b, sb, point)
        if va is None or vb is None:
            continue
        tested += 1
        agree += abs(va - vb) <= 1e-6 * max(1.0, abs(va), abs(vb))
    if tested < 2:
        return None
    return agree == tested


def same_order(a, b) -> bool | None:
    """Big-O comparison in one variable: the ratio a/b must stay bounded (no growth) between n = 1e3 and 1e9."""
    syms = a.free_symbols | b.free_symbols
    if len(syms) != 1:
        return None
    (n,) = syms
    try:
        r1 = abs(complex((a / b).subs(n, 1e3).evalf()))
        r2 = abs(complex((a / b).subs(n, 1e9).evalf()))
    except Exception:
        return None
    if not (r1 > 0 and r2 > 0 and math.isfinite(r1) and math.isfinite(r2)):
        return None
    return abs(math.log(r2 / r1)) < math.log(1.6)          # log n vs log log n etc. moves by more than this


def is_symbol(tex: str) -> bool:
    """A lone symbol or number ($n$, $d_k$, $7$): finding it in the evidence proves nothing about the claim."""
    return bool(SYMBOL.fullmatch(_clean(tex)))


def _relation_verdict(claim: str, evidence: str, swapped: bool) -> bool | None:
    """Both formulas have the same sides: does the evidence's relation prove or contradict the claim's?"""
    proves, contradicts = IMPLIES[SWAPPED.get(evidence, evidence) if swapped else evidence]
    return True if claim in proves else False if claim in contradicts else None


def _sides(tex: str):
    """Parsed (relation, lhs, rhs) of a formula, plus its big-O argument if it is one."""
    rel, lhs, rhs = _split_relation(tex)
    order = _order_arg(rhs) if rhs is not None else _order_arg(lhs)
    if order is not None:
        return ("order", to_sympy(order) if rel != "!=" else None, None)
    return (rel, to_sympy(lhs), to_sympy(rhs) if rhs is not None else None)


def compare_formula(claim_tex: str, evidence_tex: str) -> bool | None:
    """True (equivalent), False (contradicts), None (not comparable). Never raises: anything SymPy can't handle
    is simply 'not comparable', so the math check can only ever remove errors, not break verification."""
    try:
        return _compare(claim_tex, evidence_tex)
    except Exception:
        return None


def _compare(claim_tex: str, evidence_tex: str) -> bool | None:
    rel_c, l_c, r_c = _sides(claim_tex)
    rel_e, l_e, r_e = _sides(evidence_tex)
    if rel_c == "order" or rel_e == "order":
        if rel_c == rel_e == "order" and l_c is not None and l_e is not None:
            return same_order(l_c, l_e)
        return None
    if l_c is None:
        return None
    candidates = [x for x in (l_e, r_e) if x is not None]
    if r_c is None:                                   # a bare expression: compare with either side of the evidence
        results = [equivalent(l_c, x) for x in candidates]
    elif rel_c and rel_e and r_e is not None:        # two relations: compare lhs - rhs (sign-insensitive)
        d_c, d_e = l_c - r_c, l_e - r_e
        same, swapped = equivalent(d_c, d_e), equivalent(d_c, -d_e)
        if same or (equivalent(l_c, l_e) and equivalent(r_c, r_e)):
            return _relation_verdict(rel_c, rel_e, swapped=False)
        if swapped:
            return _relation_verdict(rel_c, rel_e, swapped=True)
        results = [same, swapped]
    elif is_symbol(evidence_tex) or rel_c != "=":     # "$a$" in the evidence says nothing about "x^k = a"
        return None
    else:
        results = [equivalent(r_c, x) for x in candidates] + [equivalent(l_c, x) for x in candidates]
    if any(r is True for r in results):
        return True
    if any(r is False for r in results):
        return False
    return None


WORDS = {w: str(i) for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())}
WORDS.update({"thirty": "30", "forty": "40", "fifty": "50", "hundred": "100", "thousand": "1000",
              "twice": "2", "half": "0.5", "double": "2", "triple": "3"})


def _norm(n: str) -> str:
    n = n.replace(",", "")
    return n.rstrip("0").rstrip(".") if "." in n else n


def _numbers(text: str, words: bool = False) -> set[str]:
    prose = re.sub(r"\$\$.*?\$\$|\$[^$]*\$|`[^`]*`|\[\^?\d+\]|\[\[.*?\]\]", " ", _PLAIN_ORDER.sub(" ", text), flags=re.S)
    found = {_norm(n) for n in NUMBER.findall(prose)}
    if words:                                    # evidence may spell numbers out ("eleven tasks", "twice")
        found |= {WORDS[w] for w in re.findall(r"[a-z]+", prose.lower()) if w in WORDS}
    return found


def check(claim: str, evidence: str) -> Figures:
    """Do the numbers and formulas of ``claim`` agree with ``evidence``?"""
    result = Figures()
    claim, evidence = _MONEY.sub(" ", claim), _MONEY.sub(" ", evidence)
    evidence_formulas = formulas_in(evidence)
    quoted = {_clean(f) for f in evidence_formulas}
    proven = []
    for formula in formulas_in(claim):
        outcome = True if _clean(formula) in quoted else None
        for other in [] if outcome else evidence_formulas:
            same = compare_formula(formula, other)
            outcome = same if same is not None else outcome
            if same:
                break
        if outcome is False:
            result.problems.append(f"the source has a different formula than {formula.strip()}")
        if not is_symbol(formula):
            proven.append(outcome)
    in_formulas = {_norm(n) for f in evidence_formulas for n in re.findall(r"\d+(?:\.\d+)?", f)}
    known = _numbers(evidence, words=True) | in_formulas
    for number in sorted(_numbers(claim)):
        if len(number) == 1 and not known:
            continue
        proven.append(number in known)
        if number not in known:
            result.problems.append(f"{number} is not in the source")
    if result.problems:
        result.status = "mismatch"
    elif proven and all(proven):
        result.status = "match"
    return result
