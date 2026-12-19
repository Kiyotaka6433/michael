"""How often is a "supported" right, and how many supported sentences are missed?

    python eval/measure.py scifact --data ../eval/datasets/scifact_dev.jsonl --model large
    python eval/measure.py drafts

scifact  public labels. Every claim is checked against ALL quotes of the set at once, so the right one has to be found
         first. "Right" means that SciFact says the claim is supported by some quote of the set. Build the file with
         ../eval/prepare_scifact.py.
drafts   198 sentences that two local language models wrote for Michael's notes, against the passages of each note. The
         labels are from a single pass by the project's author: good for comparing versions, weak as a claim.
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE.parents[1] / "eval")]

from backedby import Checker, load  # noqa: E402
from backedby.verify import verify  # noqa: E402


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()]


def scifact(path: Path, limit: int):
    rows = read(path)
    quotes = {p: f"abstract-{i}" for i, p in enumerate(dict.fromkeys(r["premise"] for r in rows))}
    supported = {r["hypothesis"] for r in rows if r["label"] == "supported"}
    claims = sorted({r["hypothesis"] for r in rows})
    random.Random(7).shuffle(claims)
    return [("scifact", load({name: text for text, name in quotes.items()}),
             [(c, "correct" if c in supported else "wrong") for c in claims[:limit]])]


def drafts():
    from gate import EVIDENCE_CACHE, baseline_rows
    pools = json.loads(EVIDENCE_CACHE.read_text(encoding="utf8"))
    groups: dict[str, list] = {}
    for row in baseline_rows():
        groups.setdefault(row["note"], []).append((row["sentence"], row["label"]))
    for note, sentences in groups.items():
        texts: dict[str, str] = {}
        for c in pools.get(note, []):
            name = f"{c['title']} - {c['heading']}" if c.get("heading") else c["title"]
            texts[name] = f"{texts[name]}\n\n{c['text']}" if name in texts else c["text"]
        yield note, load(texts), sentences


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("set", choices=["scifact", "drafts"])
    parser.add_argument("--data", type=Path, default=HERE.parents[1] / "eval/datasets/scifact_dev.jsonl")
    parser.add_argument("--model", default="large")
    parser.add_argument("--limit", type=int, default=10_000)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    checker = Checker(args.model)
    started, results = time.time(), []
    for _, index, sentences in scifact(args.data, args.limit) if args.set == "scifact" else drafts():
        for at in range(0, len(sentences), 10):
            part = sentences[at:at + 10]
            for (claim, label), o in zip(part, verify([c for c, _ in part], index, checker.judge, checker.threshold)):
                best = o.proof[0] if o.proof else o.closest
                results.append({"claim": claim, "label": label, "accepted": bool(o.proof),
                                "score": round(best.entailment, 3) if best else 0, "how": best.how if best else "",
                                "quote": " | ".join(e.quote for e in o.proof) if o.proof else "",
                                "contradicted": bool(o.against) and not o.proof})
            print(f"{len(results)} done, {time.time() - started:.0f} s", file=sys.stderr, flush=True)
    accepted = [r for r in results if r["accepted"]]
    correct = [r for r in results if r["label"] == "correct"]
    summary = {"set": args.set, "model": args.model, "threshold": checker.threshold, "sentences": len(results),
               "accepted": len(accepted), "accepted_and_right": sum(r["label"] == "correct" for r in accepted),
               "accepted_but_wrong": sum(r["label"] == "wrong" for r in accepted),
               "supported_in_set": len(correct), "found": sum(r["accepted"] for r in correct),
               "seconds": round(time.time() - started)}
    print(json.dumps(summary, indent=1))
    if args.out:
        args.out.write_text(json.dumps({"summary": summary, "results": results}, indent=1, ensure_ascii=False) + "\n",
                            encoding="utf8")


if __name__ == "__main__":
    main()
