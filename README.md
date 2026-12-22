# Michael

[![ci](https://github.com/Kiyotaka6433/backedby/actions/workflows/ci.yml/badge.svg)](https://github.com/Kiyotaka6433/backedby/actions/workflows/ci.yml)

> **Looking for `pip install backedby`?** The checker, its command line, MCP server and GitHub Action are in
> [backedby/](backedby/). This page is about Michael, the research assistant it was made for.

**A research assistant that has to show its evidence.** Ask a question and Michael writes a short note in which every
sentence points to an exact quote from a source. A second model, separate from the one that writes, checks each
sentence against its quote. Sentences that fail are rewritten or removed.

It runs entirely on your own computer, with no GPU, no API key and no cost per question.

![Searching for why Dijkstra fails with negative edges, then the claims with their quotes and scores](docs/screenshots/demo.gif)

*Michael's own dashboard, recorded with my library of 499 notes. Waiting time is cut.*

## Results

| | |
|---|---|
| **98.9% precision** at 41% recall | The checker on 450 labelled pairs from SciFact, a public benchmark: 88 of the 89 claims it accepted were right |
| **86% precision** on data it was not chosen on | 134 of 156 accepted claims were right, across health, climate and deliberately misleading claims |
| **29 min → 8.5 min** | Time to write key points for one paper on a laptop CPU |
| **3% → 60%** | Flipped signs caught in formulas (`=` to `≠`, `≤` to `≥`) after fixing a wrong formula I found in a real note |

It is strict on purpose. A wrong sentence is worse than a missing one, so it also rejects many true sentences.
[All results, with their limits](docs/results.md).

## How it works

```mermaid
flowchart LR
    Q[Question] --> S[Gather sources<br/>web, papers, your notes]
    S --> R[Hybrid search<br/>BM25 + embeddings]
    R --> K[Rerank<br/>keep the best passages]
    K --> W[Writer<br/>qwen2.5, cites passages]
    W --> V{Checker<br/>DeBERTa NLI + SymPy}
    V -->|supported| N[Note with quotes<br/>and scores]
    V -->|not supported| F[Repair or remove]
    F --> V
```

1. **Gather.** Wikipedia, arXiv, OpenAlex, Stack Exchange, your own notes, or any URL or PDF.
2. **Find.** Keyword and embedding search together, then a cross-encoder picks the best passages.
3. **Write.** A local language model drafts sentences that cite those passages.
4. **Check.** An NLI model decides whether the quote supports the sentence. SymPy compares the formulas, because a
   language model sees `≤` and `≥` as almost the same text.
5. **Repair or remove.** At most two rounds, then the note is saved with a score for every sentence.

## Use it from

| | |
|---|---|
| **Obsidian** | Research a question, save an article, or fact-check your own notes |
| **Web dashboard** | Search, review every sentence, quiz yourself, explore the note graph |
| **Chrome and Edge** | File the page you are reading, or fact-check selected text |
| **MCP clients** | Let another assistant check its answers against your library |

![Facts that are already verified come back in about 0.1 s](docs/screenshots/search.png)

**Only want the checker?** [backedby](backedby) is the citation check as a small package of its own: one command, no
database and no Ollama. `pip install backedby`, then `backedby answer.md notes/` checks any text against any folder of
files. It is [on PyPI](https://pypi.org/project/backedby/).

## Run it

Windows, CPU only. The script asks before installing anything, and is safe to run again.

```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1
```

Ask a question from the terminal:

```powershell
.venv\Scripts\michael ask "How does Dijkstra's algorithm work?"
```

Or use the dashboard. Start the API in one terminal and the web app in another, then open http://localhost:3000:

```powershell
.venv\Scripts\michael serve
```

```powershell
cd dashboard; npm install; npm run dev
```

The first run downloads about 2 GB of checking and search models, plus the writing model through Ollama.
Step-by-step setup, every feature and all settings are in the [guide](docs/guide.md).

## Tests

```powershell
.venv\Scripts\python -m pytest -q
```

92 tests run offline without downloading a model. CI also builds the dashboard and the Obsidian plugin.

## Limits

- It checks that a quote supports a sentence, **not that the source is right**.
- Conclusions that combine several passages often come out as "partial" or are removed.
- A note takes minutes on a laptop CPU.
- The labels on Michael's own notes come from a single pass and have not been independently checked, so I use them to
  compare versions, not as proof of accuracy.
- Formulas in PDFs are not reliable. arXiv papers use the author's LaTeX instead.

## Find your way around

| Path | |
|---|---|
| [`backend/michael/host/`](backend/michael/host) | The pipeline, one module per stage. Michael is an archangel, so [each is named after an angel](docs/guide.md#pipeline-modules) |
| [`dashboard/`](dashboard), [`obsidian-michael/`](obsidian-michael), [`browser-extension/`](browser-extension) | The front ends |
| [`eval/`](eval) | Benchmarks and [saved results](eval/results) |
| [`docs/decisions.md`](docs/decisions.md) | Why it works this way, and what went wrong on the way |

## Author

Built by Aryan Mori ([@Kiyotaka6433](https://github.com/Kiyotaka6433)).

## Licence

[MIT](LICENSE). One dependency, PyMuPDF (used to read PDFs), is AGPL-licensed, which matters if you distribute or host
a product built on this. Text quoted in `eval/` belongs to its original authors.
