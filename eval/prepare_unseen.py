"""Download three public claim datasets the verifier was not chosen on, and take 300 random pairs from each.

    python eval/prepare_unseen.py
    python eval/compare_verifiers.py --data eval/datasets/unseen_healthver.jsonl \\
        --models MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli

  healthver      health claims against sentences from research papers (test split)
  vitaminc       claims against Wikipedia sentences where one edit made the claim true or false (test split, real edits)
  climate_fever  claims about the climate against single Wikipedia sentences
The label is "supported" only where the dataset says so; "refuted" and "not enough information" are "unsupported".
"""
import csv
import io
import json
import random
import zipfile
from collections import Counter
from pathlib import Path

import httpx

OUT = Path(__file__).parent / "datasets"
HEALTHVER = "https://raw.githubusercontent.com/sarrouti/HealthVer/master/data/healthver_test.csv"
VITAMINC = "https://github.com/TalSchuster/talschuster.github.io/raw/master/static/vitaminc.zip"
CLIMATE = "https://raw.githubusercontent.com/tdiggelm/climate-fever-dataset/main/dataset/climate-fever.jsonl"


def get(url):
    r = httpx.get(url, timeout=120, follow_redirects=True)
    r.raise_for_status()
    return r.content


def save(name, pairs, n=300):
    rows = [{"premise": p, "hypothesis": c, "label": "supported" if gold.lower().startswith("support") else "unsupported",
             "gold": gold} for p, c, gold in pairs]
    random.Random(20261221).shuffle(rows)
    rows = rows[:n]
    (OUT / f"unseen_{name}.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf8")
    print(name, dict(Counter(r["gold"] for r in rows)))


def main():
    rows = csv.DictReader(io.StringIO(get(HEALTHVER).decode("utf8"), newline=""))
    save("healthver", [(r["evidence"], r["claim"], r["label"]) for r in rows])
    with zipfile.ZipFile(io.BytesIO(get(VITAMINC))) as z:
        rows = [json.loads(line) for line in z.read("vitaminc/test.jsonl").decode("utf8").splitlines()]
    save("vitaminc", [(r["evidence"], r["claim"], r["label"]) for r in rows if r["revision_type"] == "real"])
    claims = [json.loads(line) for line in get(CLIMATE).decode("utf8").splitlines()]
    save("climate_fever", [(e["evidence"], c["claim"], e["evidence_label"]) for c in claims for e in c["evidences"]])


if __name__ == "__main__":
    main()
