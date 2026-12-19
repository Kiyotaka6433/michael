from backedby.checker import claims_of
from backedby.sources import passages_of
from backedby.text import blocks, mask, sentences

DOC = """---
title: not a claim at all
---
# Merge sort

Merge sort, by von
Neumann et al. in 1945, is **stable**. Does it use much memory? It needs O(n) [extra](http://x) space.[1]

- The first item says something
  that wraps here. Fig. 3 shows the second step.
1. A numbered item is also there.
> A quoted line goes on
> across two lines.

```
this code is not a claim.
```
| a table | is not either |
"""


def test_sentences_with_line_numbers():
    found = [(c.text, c.line) for c in claims_of(DOC)]
    assert found == [
        ("Merge sort, by von Neumann et al. in 1945, is stable.", 6),
        ("It needs O(n) extra space.", 7),
        ("The first item says something that wraps here.", 9),
        ("Fig. 3 shows the second step.", 10),
        ("A numbered item is also there.", 11),
        ("A quoted line goes on across two lines.", 12),
    ]


def test_masking_keeps_every_offset():
    masked = mask(DOC)
    assert len(masked) == len(DOC) and masked.count("\n") == DOC.count("\n")
    assert "this code" not in masked and "not a claim at all" not in masked


def test_windows_line_endings():
    assert [c.line for c in claims_of(DOC.replace("\n", "\r\n"))] == [c.line for c in claims_of(DOC)]


def test_sentences_are_exact_slices():
    for block in blocks(DOC):
        for start, end in sentences(DOC, block):
            assert DOC[start:end] == DOC[start:end].strip()


def test_passages_know_their_line_and_heading():
    text = "# Graphs\n\nFirst paragraph here.\n\n## Trees\n\nA tree has no cycles.\nIt is connected.\n"
    first, second = passages_of("g.md", text)
    assert (first.title, first.heading, first.where(0)) == ("Graphs", "", "g.md:3")
    assert (second.heading, second.where(second.text.index("It is"))) == ("Trees", "g.md:8")


def test_a_long_paragraph_is_cut_at_sentences_with_one_shared():
    text = " ".join(f"Sentence number {i} has some words in it." for i in range(200))
    passages = passages_of("long.txt", text)
    assert len(passages) > 3
    assert all(p.text.startswith("Sentence") and p.text.endswith("it.") for p in passages)
    assert passages[1].text.split(".")[0] in passages[0].text
