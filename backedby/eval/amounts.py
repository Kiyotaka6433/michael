"""Does checking "more than 78" by arithmetic find more true claims, without letting wrong ones in?

    python eval/amounts.py --data vitaminc.zip              the 600 pairs of eval/results/amounts-vitaminc.json again
    python eval/amounts.py                                  only adds up the results that are saved there

The data: https://github.com/TalSchuster/talschuster.github.io/raw/master/static/vitaminc.zip (VitaminC, claims against
Wikipedia sentences where one edit made the claim true or false). Each claim goes through all of backedby, with one source: the
sentence of the pair under the name of its page. The rule was written with other pairs, from other pages.
"""
import argparse
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
RESULTS = HERE / "results" / "amounts-vitaminc.json"


def summary(name: str, pairs: list[dict], key: str) -> None:
    accepted = [p for p in pairs if p[key]]
    true = [p for p in pairs if p["label"] == "SUPPORTS"]
    right = sum(p["label"] == "SUPPORTS" for p in accepted)
    print(f"{name}: {right} of {len(accepted)} accepted are right ({right / max(1, len(accepted)):.1%}), "
          f"{right} of {len(true)} true claims found ({right / max(1, len(true)):.1%})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path)
    parser.add_argument("--limit", type=int, default=600)
    args = parser.parse_args()
    pairs = json.loads(RESULTS.read_text(encoding="utf8"))["pairs"]
    if not args.data:
        summary("before", pairs, "before")
        summary("after ", pairs, "after")
        return

    from backedby import Checker, load
    from backedby.text import plain
    from backedby.verify import verify
    with zipfile.ZipFile(args.data) as z:
        rows = {r["unique_id"]: r for r in map(json.loads, z.read("vitaminc/test.jsonl").decode("utf8").splitlines())}
    checker, pairs, different = Checker(), pairs[:args.limit], 0
    for p in pairs:
        row = rows[p["id"]]
        source = load({"source.md": f"# {row['page']}\n\n{row['evidence']}\n"})
        p["now"] = bool(verify([plain(row["claim"])], source, checker.judge, checker.threshold)[0].proof)
        different += p["now"] != p["after"]
    summary("now", pairs, "now")
    print(f"{different} of {len(pairs)} verdicts differ from the saved ones")


if __name__ == "__main__":
    main()
