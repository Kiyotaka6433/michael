# backedby

Checks every sentence of a text against **your own files**, and shows the exact quote that backs it, or tells you that
nothing does. It runs on your computer: no API key, and no text leaves the machine.

![backedby checks an answer about algorithms against two notes and finds four sentences they don't back](https://raw.githubusercontent.com/Kiyotaka6433/backedby/main/backedby/examples/demo.gif)

The same run as text:

```console
$ backedby answer.md notes/
✗ line 1: Dijkstra's algorithm was published in 1956.
    the source says otherwise: “Dijkstra's algorithm finds the shortest paths from one vertex to all others in a weighted graph. It was conceived by computer scientist Edsger W. Dijkstra in 1956 and published three years later.” (notes/dijkstra.md:3)

✗ line 2: It works correctly on graphs with negative edge weights.
    read as: Dijkstra's algorithm works correctly on graphs with negative edge weights.
    the source says otherwise: “With negative edge weights the algorithm can return wrong distances, because a vertex is never revisited once its distance is final.” (notes/dijkstra.md:9)

✗ line 4: Merge sort is stable and runs in O(n^2) in the worst case.
    the source has a different formula than O(n^2)

✗ line 5: Merge sort was invented by John von Neumann.

answer.md: 3 of 7 sentences supported, 0 partly, 4 not (2 source files)
```

That is the real output for [examples/](https://github.com/Kiyotaka6433/backedby/tree/main/backedby/examples). The last sentence is true, but the notes don't say it, and that is
what the tool reports. Use it on an answer from a chatbot, a summary, or your own draft.

## Install

Python 3.10 or newer.

```console
pip install backedby            # .md, .txt and .rst sources
pip install "backedby[all]"     # also reads PDFs and compares LaTeX formulas by value
```

On Linux without a graphics card, install the much smaller CPU build of PyTorch first:
`pip install torch --index-url https://download.pytorch.org/whl/cpu`. The first check downloads the model (about 840 MB,
550 MB for `--model small`, or both for `--model fast`); after that it works offline.

## Use

To see it work before you prepare anything, run it on the example above, which comes with the package:

```console
backedby demo
```


```console
backedby answer.md notes/ papers/heaps.pdf    # sentences without proof
backedby answer.md notes/ --all               # the proven ones too, each with its quote
backedby answer.md notes/ --json              # everything, for a script
some-command | backedby - notes/              # from standard input
```

The exit code is 0 when all is well, 1 when a sentence is unsupported and 2 for wrong usage, so it can guard
documentation in CI. `--fail-on partial` is stricter; `--fail-on never` only reports.

From Python:

```python
from backedby import Checker

checker = Checker()                                   # keep it: loading the model takes a few seconds
report = checker.check("A heap is a tree.", "notes/")      # or a list of paths, or {"name": "text"}
for s in report.sentences:
    print(s.verdict, s.text, s.quotes)
```

In GitHub Actions, to fail a pull request whose documentation says something its sources don't:

```yaml
- uses: actions/checkout@v4
- uses: Kiyotaka6433/backedby/backedby@main
  with:
    text: docs/**/*.md          # what to check
    sources: specs/ notes/      # what it must agree with
```

Each file's result also appears in the run's summary. `model: small` makes the first run quicker, and
`fail-on: never` only reports.

As an MCP server, so that an assistant can check its own answer against your files before you see it:

```json
{
  "mcpServers": {
    "backedby": { "command": "backedby", "args": ["mcp", "C:/Users/me/notes"] }
  }
}
```

## Verdicts

| | Meaning |
|---|---|
| **supported** | The quote proves the sentence, and its numbers and formulas agree with the source. |
| **partial** | The sources come close, or say it about something the text leaves unclear ("It ..."). |
| **unsupported** | Nothing in the sources proves it. That does not mean it is false. |

## How it works

1. The text is split into sentences. "It", "its" or "the algorithm" at the start of a sentence is replaced by the
   subject of the sentence before, if that is clear. A model that sees one sentence at a time can't know who "it" is, and
   accepts a quote about the wrong thing. A sentence that stays unclear is never reported as more than partial.
2. A word search (BM25) finds the closest passages in your files, and the closest one to three sentences in them.
3. A [natural language inference model](https://huggingface.co/MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli)
   says how sure it is that the sentence follows from a quote. Below 0.9 (`--threshold`) it doesn't count. If no single
   quote is enough, it tries the whole paragraph, the title as context, two quotes together, and the two halves of a
   sentence that states two facts.
4. Language models are careless with numbers, so these are compared by rule: every number in the sentence has to be in
   the source, `O(n log n)` is not `O(n²)`, and `$a \le b$` is not `$a \ge b$`. Formulas need `backedby[all]`.
5. "More than 78 reviews" is right if the source says 80. Here the work is split: arithmetic checks that 80 is more than
   78, and the model judges the sentence with "80 reviews" in it. Both have to hold. General rules ("a normal heart rate
   is under 100") are left alone, since one measured case proves no rule.

## How well it works

Measured on 300 claims from [SciFact](https://github.com/allenai/scifact), a public set of scientific claims labelled by
experts. Each claim was checked against all 406 quotes of the set at once, so the right quote had to be found first.

| | Called "supported" | Of these, right | Found, of the 124 claims that have support | Time per claim |
|---|---|---|---|---|
| `large` (default) | 51 | **50** | 50 (40 %) | 7 s |
| `fast` | 50 | **49** | 49 (40 %) | 3 s |
| `small` | 23 | **23** | 23 (19 %) | 1 s |

With `fast`, the small model throws out the quotes that are clearly beside the point and the large one judges the rest, so
nothing is accepted on the small model's word. It lost one of the 51 sentences. It also says "the source says otherwise"
less often (24 times instead of 55), because a quote that contradicts a sentence can look beside the point to the small
model.

So believe a "supported", and look at an "unsupported" yourself: many of those sentences are true. With 51 cases, the real
precision could be anywhere from about 90 % to almost 100 %. The one mistake took "statins reduce hip fractures more than
other lipid-lowering drugs" as proof that statins lower cholesterol. This set is hard, because claim and source rarely
use the same words; notes and answers written from them are closer. How the model was run:
[eval/measure.py](https://github.com/Kiyotaka6433/backedby/blob/main/backedby/eval/measure.py).

**On other kinds of text it is less precise.** The large model at its default bar of 0.9, given claim and quote directly, on
300 random pairs from each of three more public datasets:

| | Called "supported" | Of these, right |
|---|---|---|
| Health claims against research papers (HealthVer) | 16 | 16 |
| Claims changed by one word or number to mislead (VitaminC) | 101 | 92 |
| Climate claims against single Wikipedia sentences (Climate-FEVER) | 5 | 5 |

The check of numbers that runs after the model drops some more, right and wrong alike: 73 of 79 remained right. It is a
sentence checker: instructions and slogans ("ask your doctor") have nothing to check, and it can call one supported.
[All figures](https://github.com/Kiyotaka6433/backedby/blob/main/docs/results.md#on-data-it-was-not-chosen-on).

**What comparing amounts adds** (step 5, not in 0.3.0). 600 more pairs from VitaminC, from Wikipedia pages that were not used
while writing the rule, run once with 0.3.0 and once with the new version:

| | Called "supported" | Of these, right | Found, of the 284 true claims |
|---|---|---|---|
| 0.3.0 | 149 | 135 (90.6 %) | 47.5 % |
| With amounts compared | 175 | 160 (91.4 %) | 56.3 % |

25 of the 26 additional ones are right. Expect less on your own text: VitaminC is full of "more than" and "under", while the
rule applied to 1 of the 300 SciFact claims above. I had also hoped for 93 % right on this set, and it was not reached.
[eval/amounts.py](https://github.com/Kiyotaka6433/backedby/blob/main/backedby/eval/amounts.py) repeats it.

## Limits

- **English only**, and it judges one sentence at a time.
- **It is slow on a CPU**: about 7 seconds per sentence on a 4-core laptop, since a sentence is compared with
  many quotes. `--model fast` took 3.1 seconds instead of 7.5 on SciFact claims. On text that is mostly supported it
  saves less, 8.8 instead of 11.1 seconds on sentences from Michael's notes, because more quotes are worth a real look
  (24 sentences each, default settings). `--model small` is about six times faster and proves about half as many.
  Scores are kept on disk (`--no-cache` turns that off), so a second check of the same text is instant.
- **Starting takes a while**, because the models have to be loaded, and `fast` loads two. On three sentences and a short
  source it saved little: 38 to 47 seconds against 44 to 53 for the whole run.
- PyTorch uses one thread per core. On a processor with two threads per core, setting the environment variable
  `OMP_NUM_THREADS` to the number of threads took about a fifth off the time here, with the same scores.
- **The search goes by words.** A source that says the same in entirely different words may not be found.
- Scanned PDFs have no text to read.

The checker comes out of [Michael](https://github.com/Kiyotaka6433/backedby), a local research assistant that writes notes
in which every sentence carries its quote. MIT licence.

<!-- mcp-name: io.github.Kiyotaka6433/backedby -->
