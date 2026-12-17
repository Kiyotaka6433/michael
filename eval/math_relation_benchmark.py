"""Does the maths check notice a flipped relation sign? (no NLI model, about a minute)

Takes real sentences with a formula from the library, flips the first relation in one formula (= to \\neq, \\leq to
\\geq, < to >, ...) and counts how often the maths check alone reports a mismatch against the sentence's own paragraph.
The unchanged sentences are checked too: a mismatch there is a false alarm.

    python eval/math_relation_benchmark.py [--n 4000]   ->  eval/reports/math_relation.json (+ printed)
"""
import argparse
import json
import re

from math_benchmark import ROOT, make_pairs
from michael.host import ophaniel
from michael.host.heralds.mathcheck import find_math

FLIPS = [(r"\\equiv", r"\\not\\equiv"), (r"\\leq?(?![a-zA-Z])", r"\\geq"), (r"\\geq?(?![a-zA-Z])", r"\\leq"),
         (r"(?<![<>!])=", r"\\neq "), (r"<", ">")]


def flip(sentence: str) -> str | None:
    """The sentence with the relation of its first flippable formula reversed, or None."""
    for _, _, tex, _ in find_math(sentence):
        for pattern, new in FLIPS:
            if "\\begin" not in tex and re.search(pattern, tex):
                flipped = sentence.replace(f"${tex}$", f"${re.sub(pattern, new, tex, count=1)}$", 1)
                return flipped if flipped != sentence else None
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=4000)
    pairs = make_pairs(ap.parse_args().n)
    mismatch = lambda claim, p: ophaniel.check(claim, p["evidence"]).status == "mismatch"
    flipped = [(flip(p["true"]), p) for p in pairs]
    flipped = [(s, p) for s, p in flipped if s]
    report = {"sentences": len(pairs), "false_alarms": sum(mismatch(p["true"], p) for p in pairs),
              "flipped": len(flipped), "flipped_caught": sum(mismatch(s, p) for s, p in flipped)}
    out = ROOT / "eval" / "reports" / "math_relation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
