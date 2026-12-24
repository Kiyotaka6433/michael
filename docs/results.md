# Results

Everything here was measured on one laptop (Ryzen 5 7520U, 15 GB RAM, no GPU). The figures behind the tables are in
[`eval/results/`](../eval/results), and each section names the script that produced them.

## How far to trust these numbers

- **SciFact** is a public, independently labelled dataset. It is the strongest evidence here. The verifier was also
  *chosen* on these 450 pairs, so its score is optimistic. On three datasets it was not chosen on, precision
  is lower: [see below](#on-data-it-was-not-chosen-on).
- **The labels on Michael's own notes are not independent.** They come from a single pass, marked
  `audited` in the files, with no second opinion. They are good for comparing two versions of the
  code, and weak as a claim about accuracy.
- The sets are small. One sentence moves these percentages by 0.5 to 1.6 points.

## Choosing the verifier

SciFact dev, 450 claim and evidence pairs, 216 of them supported (`eval/compare_verifiers.py`, threshold 0.70).

| Model | ms per pair | Precision | Recall |
|---|---|---|---|
| **DeBERTa-v3-large (mnli-fever-anli-ling-wanli), used** | 1013 | **98.9%** (88 of 89) | **40.7%** |
| MiniCheck-DeBERTa-v3-large | 1174 | 97.8% | 20.4% |
| deberta-v3-base-zeroshot-v2.0 | 337 | 95.6% | 30.1% |
| DeBERTa-v3-base (mnli-fever-anli) | 326 | 95.4% | 28.7% |
| deberta-small-long-nli | 154 | 93.2% | 25.5% |

The low recall is the cost of a strict bar: more than half of the supported claims are not accepted from one quote.

## On data it was not chosen on

The same model and the same threshold of 0.70 on 300 random pairs from each of three other public datasets. Nothing was
changed after seeing the results (`eval/prepare_unseen.py`, then `eval/compare_verifiers.py --data`).

| Dataset | Accepted | Of these, right | Precision (95% interval) | Recall | Accepted though the source refutes it |
|---|---|---|---|---|---|
| SciFact, for comparison | 89 | 88 | 98.9% (94 to 100) | 40.7% | |
| HealthVer: health claims, research papers | 25 | 21 | 84.0% (65 to 94) | 18.4% | 0 |
| VitaminC: one edited word or number decides | 123 | 108 | 87.8% (81 to 92) | 72.0% | 7 |
| Climate-FEVER: climate claims, single Wikipedia sentences | 8 | 5 | 62.5% (31 to 86) | 6.4% | 0 |

- **Expect about 86% on new kinds of text, not 98.9%.** Taken together, 134 of 156 accepted claims were right.
- **Three of the four mistakes on HealthVer are not claims at all** but instructions from web pages, such as "Get this
  checked by your doctor". The model has no answer for a sentence that says nothing true or false.
- **VitaminC is built to fool a checker**: "mostly negative reviews" against "negative reviews". A few of the labels
  counted against it are debatable, and I left them as they are.
- **Climate-FEVER says little about precision**, with 8 accepted claims. It does show how rarely one sentence is enough
  for a broad claim.
- **A higher bar helps.** At 0.90, the default of [backedby](../backedby), the counts become 16 of 16
  (HealthVer), 92 of 101 (VitaminC) and 5 of 5 (Climate-FEVER): 113 of 122. Michael still uses 0.70, because changing it
  after looking at these sets would make them useless as a test.

## "More than 78" against "80"

[backedby](../backedby) compares such amounts by arithmetic and lets the model judge only the words. The pass marks were set
before the test, on 600 VitaminC pairs from pages not used before (`backedby/eval/amounts.py`).

| Pass mark | Result | |
|---|---|---|
| Finds at least 8 points more of the true claims | 47.5% to 56.3% | reached |
| At least 95% of the newly accepted are right | 25 of 26 (96.2%, interval 81 to 99) | reached |
| No additional wrong sentence on SciFact and the drafts | none, but the rule applies to only 1 of those 498 | says little |
| At least 93% of all accepted are right | 160 of 175 (91.4%, interval 86 to 95) | **missed** |

The last mark decided at first whether the change stays. Before the test, after a trial on used pairs, I changed it to decide only what
may be claimed, because the old version already made all of those mistakes in the trial. In the test, 14 of the 15 wrong ones are
from the old version too.

## Does the verifier earn its place?

The same drafts from 14 notes, with and without it (`eval/baseline_drafts.py`, `eval/baseline_controlled.py`).

| Writer | Without: correct / partly / wrong | With: correct / partly / wrong | Correct drafts dropped |
|---|---|---|---|
| qwen2.5:7b, 86 drafts | 90.7% / 9.3% / 0% | 95.2% / 4.8% / 0% | 19 of 78 |
| qwen2.5:3b, 112 drafts | 90.2% / 8.0% / 1.8% | 98.5% / 1.5% / 0% | 36 of 101 |

It removed both wrong sentences the smaller model wrote, and most of the imprecise ones. It also dropped a quarter to
a third of the correct ones, which is why the next table exists.

## Winning back correct sentences

The 198 drafts above, judged again after each change (`eval/gate.py`, also run by `pytest -m eval`). A change stays
only if it accepts no additional wrong sentence.

| Change, added one at a time | Correct drafts lost | Strict precision | Wrong accepted |
|---|---|---|---|
| Start | 33.5% (60 of 179) | 96.7% | 0 |
| Split compound sentences and check each part | 32.4% | 96.8% | 0 |
| Judge a quote together with its source title, if the wording overlaps | 26.3% | 97.1% | 0 |
| Search all sources again for a failing sentence | 17.3% | 95.5% | 0 |
| Six passages per failing sentence instead of three | 16.8% | 95.5% | 0 |
| Join the two closest quotes, at a 0.90 bar | 15.1% | 95.0% | 0 |
| Give split parts the title context too | **14.0%** (25 of 179) | 95.1% | 0 |

The table is from October. Run again on 17 December with the larger library, the same drafts give 12.8% lost, 94.5%
strict precision and 0 wrong accepted, with or without the maths fix described below.

With the writer's repair step included, 16.2% are lost at 94.4% strict precision (`eval/gate_repair.py`).

## Finished notes

247 sentences from generated notes (`eval/gold_report.py`, report in [`eval/gold/report.md`](../eval/gold/report.md)).

| | |
|---|---|
| Verified sentences that are right | 91.9% |
| Right or only imprecise | 99.5% |
| Wrong sentences left in the notes | 1 |
| Removed sentences that were actually true | 41 of 47 |

## Maths

The language model reads formulas as text, so `host/ophaniel.py` parses them with SymPy and compares them by value.

| Test | Language model alone | With the maths check |
|---|---|---|
| **Changed quantity**, 400 pairs (`eval/math_benchmark.py`): true sentences kept | 91.0% | 91.0% |
| wrong sentences accepted | 0.5% (2) | 0.2% (1) |
| **Same formula in another form**, 150 pairs (`eval/math_equivalence_benchmark.py`): true sentences kept | 56.0% | **69.3%** |
| wrong sentences accepted | 2.0% (3) | **0%** |

**Relation signs** (`eval/math_relation_benchmark.py`, maths check alone). One sign is flipped in each of 665 real
sentences, for example `=` to `≠` or `≤` to `≥`.

| | Before 17 December | Now |
|---|---|---|
| Flipped signs caught | 19 of 665 (3%) | **398 of 665 (60%)** |
| True sentences flagged by mistake, out of 4,000 | 1 | 1 |

The rest mostly involve formulas SymPy cannot parse or compare. The story behind this fix is in
[decisions.md](decisions.md#a-wrong-formula-that-was-marked-verified).

## Speed

- Key points for one paper: 29 min, then 8.5 min. The gains came from running the verifier in float32 instead of
  float16 on the CPU (9.3× faster), giving Ollama every CPU thread (1.7×), batching and caching.
- Looking up facts that are already verified takes about 0.1 s, because no writing model runs.
- The writer takes 60–75% of a note's time, the verifier 10–25% and the reranker 10–15% (`eval/profile_note.py`).

## Tried and rejected

| Idea | Result |
|---|---|
| int8 verifier | 1.7× faster, but 492 of 498 accepted sentences flipped to rejected |
| Small model screens, large model judges | The large model still had to judge 90% of pairs |
| Smaller writer (3B) | Drafts 1.6× faster, but no faster per finished note: more repairs |
| Four passages instead of six | 12–18% faster, up to two fewer verified sentences per note |
| Writer restates one source sentence at a time | 18% more correct sentences per note, but 1 wrong one, so it stays off |
| Flag contradictions between sources | All 3 flags were false alarms |
