# Guide: setup, features and configuration

The short version is in the [README](../README.md).

## Setup (Windows, CPU only)

**One command** (installs what's missing after asking, builds the plugin, sets up the vault, runs the tests; safe to re-run):

```bash
powershell -ExecutionPolicy Bypass -File setup.ps1
```

Or step by step:

1. Install Ollama and pull the writing model:

```bash
winget install Ollama.Ollama
```

```bash
ollama pull qwen2.5:7b
```

2. Python environment:

```bash
python -m venv .venv
```

```bash
.venv\Scripts\python -m pip install -e ".[dev]"
```

3. Optional, CLI only: use your Obsidian vault as a source (the plugin sends its own vault automatically):

```powershell
$env:MICHAEL_VAULT = "C:\path\to\your\vault"
```

4. For adding articles with exact LaTeX: pandoc, and the MathJax checker (Node):

```bash
winget install JohnMacFarlane.Pandoc
```

```bash
cd tools/mathcheck && npm install
```

The first run downloads the embedding model (≈130 MB), the reranker (≈1.1 GB) and the NLI verifier (≈740 MB) from Hugging Face; later runs reuse them.

## Use

Retrieval only (works without Ollama; shows what evidence the writer would get):

```bash
.venv\Scripts\michael search "How does LACP differ from PAgP?"
```

Full run from the command line (needs Ollama):

```bash
.venv\Scripts\michael ask "How does LACP differ from PAgP?"
```

Check one sentence against a piece of text:

```bash
.venv\Scripts\michael verify "PAgP is an IEEE standard." "PAgP is a Cisco proprietary protocol."
```

API for the plugin and dashboard:

```bash
.venv\Scripts\michael serve
```

Dashboard (in another terminal):

```bash
cd dashboard && npm run dev
```

### Adding articles (with LaTeX)

```bash
.venv\Scripts\michael add https://arxiv.org/abs/1706.03762 --vault "C:\path\to\vault"
```

Michael saves the article verbatim to `Sources/<title>.md` (no LLM touches it) and, unless `--no-summary`, writes `Michael/<title> - key points.md` where every point cites a quote from the saved article as `[[Title#Section]]` and is checked by the verifier. Saved articles are then a source for later questions.

Each article goes through the most exact route available, and the note records which one was used:

| Input | Route | Math |
|---|---|---|
| arXiv link or id | author's LaTeX source → pandoc (sandboxed) | exact |
| arXiv, no source | arXiv HTML (LaTeXML alt-text) | exact |
| web page | formulas recovered from MathML alt-text / TeX annotations / MathJax scripts | exact where the page has TeX |
| PDF | text layer | not reliable, flagged |

Every formula is then checked with MathJax (Obsidian's math engine, `tools/mathcheck`). A formula that would not render is shown as a flagged `latex` code block instead of broken math, and the count goes into the note's frontmatter (`formulas`, `formulas_rendered`).

### Subject library

`library/manifest.json` is a curated reading list (Number Theory, DSA and Competitive Programming, Machine Learning; about 180 articles from Wikipedia, cp-algorithms, the scikit-learn user guide, d2l.ai and landmark arXiv papers). Build it into the vault:

```bash
.venv\Scripts\python scripts/build_library.py fetch
```

```bash
.venv\Scripts\python scripts/build_library.py hubs
```

```bash
.venv\Scripts\python scripts/build_library.py keypoints
```

```bash
.venv\Scripts\python scripts/build_library.py topics
```

`fetch` saves every article verbatim with exact math (seconds each), `hubs` writes `Home.md` and one hub note per subject (topics → overview → articles → key points) and adds a "Related" section to each article (nearest articles by embedding, across subjects), `topics` writes one verified overview per topic from all of its articles, and `keypoints` writes a verified key-points note per article (minutes each; resumable, progress in `library/state.json`).

Every topic and key-points note also gets a flashcard deck in `<Subject>/Flashcards/` for the Obsidian **Spaced Repetition** plugin (`Question::Answer`, tag `#flashcards/<subject>`). Only sentences the verifier marked SUPPORTED become cards, and the answer is that verified sentence unchanged, with a link to its quote (`zachriel.py`).

The saved articles are a source for every later question; Michael's own notes (answers, key points, topic notes, hubs, flashcards) never are, so it cannot cite itself.

### Search sources

| Source | What it adds | Default |
|---|---|---|
| Wikipedia | encyclopedic background | on |
| arXiv | research papers | on |
| OpenAlex | paper abstracts across all fields | on |
| Stack Exchange | math, cs, stats and Stack Overflow answers (accepted or score ≥ 3 only) | on |
| cp-algorithms | competitive-programming algorithms, searched through the site's own index, fetched with exact math | on |
| Semantic Scholar | highly cited papers (keyless access is rate-limited) | off |
| OEIS | integer sequences: terms, formulas, comments | off |
| your vault | your notes and saved articles | on |

Turn sources on or off in the plugin settings, with `--sources` on the CLI, or in `config.py`.

### Obsidian

```bash
.venv\Scripts\python scripts/setup_obsidian.py
```

This creates `Desktop\Michael Vault` (or pass another vault path), installs and enables the plugin, adds a welcome note and a sample note, and registers the vault with Obsidian. Re-run it after rebuilding the plugin (`cd obsidian-michael && npm run build`).

In Obsidian: the first time, click **Turn on community plugins** when asked. Then click the ribbon icon or run **Michael: Research a question** (`Ctrl+P`). The plugin starts `michael serve` by itself, sends its vault as a source, accepts extra URLs, shows progress in the status bar and opens the finished note from `Michael/`. **Michael: Add an article** (second ribbon icon) does the article flow above inside the vault.

## More ways to use it

### Send any web page to Michael

Run **Michael: Copy the 'Send page to Michael' browser bookmarklet** in Obsidian, create a browser bookmark and paste it as the URL. Clicking it on any page opens `obsidian://michael-add?url=...`, which saves the page (with exact math) and writes verified key points. `obsidian://michael-ask?q=...` starts a research question the same way, so a web page or the companion web app can link straight into Obsidian.

Other commands: **Re-index the vault**, **Check that every citation still matches its source** (writes `Michael/Citation check.md`). The backend also runs these every night at 02:00 (`MICHAEL_NIGHTLY_HOUR`), plus key points for newly added articles.

### MCP server

`michael-mcp` exposes Michael to any client that speaks the Model Context Protocol (stdio). The repo's `.mcp.json` registers it for clients that read that file; it starts the backend by itself if needed, detached, so it keeps serving Obsidian and the extension after the session ends.

| Tool | What it does |
|---|---|
| `check_facts(text, evidence?, subject?)` | Splits any text into sentences and checks each one, against your library's **source** articles or against given evidence. Returns SUPPORTED / PARTIAL / UNSUPPORTED, the exact quote, the source note and its original URL |
| `search_library(query, k, subject?)` | Passages from your saved articles |
| `read_note(path)` | One note's Markdown, frontmatter and backlinks |
| `verified_facts(query?, source?, subject?)` | Facts already verified in Michael's notes, with quotes |
| `quiz(subject?, n)` | Study questions from verified facts (answer and proving quote included) |
| `library_gaps()` | Thin topics, and the saved sources no verified fact cites yet |
| `research_start(question)` / `research_result(run_id)` | A full evidence-locked research note |

When checking against the library, the passages are found by search rather than chosen for each sentence, so the bar for SUPPORTED is **0.90** instead of 0.70. In testing, a worked example (0.88) and an indirect remark ("unlike Dijkstra…", 0.73) were otherwise accepted for general claims.

For other clients, add: `{"command": "<repo>/.venv/Scripts/michael-mcp.exe"}`.

### Fact-check, instant answers, study mode, coverage

| Feature | Where | What it does |
|---|---|---|
| **Fact-check** | Obsidian: command, ribbon, right-click a selection · Chrome: right-click a selection · MCP: `check_facts` | Checks every sentence of *your* text against the library's source articles: ✓ supported (with the exact quote), ◐ partial, ✗ not found. Click a sentence to jump to it |
| **Instant answers** | Web search page ("Already verified") · Obsidian research (shown while the note is written) · Chrome card ("You already have N verified facts on this") · MCP `verified_facts` · `/api/v1/facts` | The verified facts closest in meaning to a question, in about 0.1 s without running the writer: each already passed the verifier |
| **Study mode** | Web app → **Quiz** · Obsidian: "Quiz me on this note" (command, or right-click a note) · MCP `quiz` · `/api/v1/quiz?note=` | Multiple choice from verified facts with no LLM: one key term (formula, name, number, technical word) is blanked out, the distractors are the same kind of term from the same note, and the proving quote is shown after each answer |
| **Coverage map** | Web app → **Coverage** · `/api/v1/coverage` | Per topic: which saved articles back verified facts and which are unused (152 of 339 in my library). The key-points batch does unused articles first |

### Chrome / Edge extension: file what you read

`browser-extension/` suggests the right library topic for the article you are reading and adds its **link** (name + URL) to that topic with one click.

1. Chrome → `chrome://extensions` → turn on **Developer mode** → **Load unpacked** → choose `browser-extension/`.
2. Nothing to paste: the backend writes `browser-extension/local-token.json` (git-ignored) and the extension picks it up. (Fallback: **Michael: Copy extension token** in Obsidian, then paste it in the extension's Settings.)
3. Read an article for ~20 s (or scroll a third of it): a small card asks *"Add this page to Number Theory › Modular arithmetic?"* with **Add / Other topic / Not now / Never on this site**.

**A card is guaranteed** on every page with readable text. At the reading time it appears even if Michael hasn't answered yet ("Matching…"), and at most 5 s later it is final: the topic, or *busy/offline* with **Retry** / **Save for later** (saved pages are filed into the right topic as soon as Michael is back). Pages with no clear topic get an *Inbox* offer. **Right-click any selected text → Fact-check with Michael** checks each sentence against your library and shows the verdicts and quotes in the card.

It never appears on mail, search, social, shopping, banking or video sites. **Alt+Shift+M** asks about any page right away; a green ✓ on the toolbar icon means the page is already in your library. Single-page sites (Medium, docs) are followed as you navigate, and each page is classified once per browser session. A page that is already in the vault says so instead. **Add** writes `<Subject>/Links/<Title>.md` (`michael: link`, never used as evidence) and lists it under the topic's *Reading list* in the hub; links get a lighter shade of their subject colour in the graph.

How it picks the topic (`host/raziel.py`): the page's title and opening text are embedded (bge-small) and compared with each topic's centroid, the mean embedding of its saved articles. Confidence is a softmax over those similarities; below 0.35 the link goes to the subject's *Inbox*. No LLM, about 100 ms. Page text only goes to the local backend (`127.0.0.1`), which requires the token for every request.

## Pipeline modules

Michael is an archangel, so each stage in `backend/michael/host/` is named after the angel whose traditional role matches its job.

| Module | Angel | Role | Stage |
|---|---|---|---|
| `archangel.py` | Michael | commander of the host | orchestrates the whole run |
| `chamuel.py` | Chamuel | the seeker | plans search queries from the question |
| `heralds/` | heralds | bring news | source fetchers: Wikipedia, arXiv, OpenAlex, web, PDF, vault |
| `scrolls.py` | — | scrolls | splits sources into passages with exact offsets |
| `jophiel.py` | Jophiel | wisdom | hybrid BM25 + dense search (RRF) |
| `zadkiel.py` | Zadkiel | discernment | cross-encoder reranker |
| `metatron.py` | Metatron | celestial scribe | LLM writer with `[pN]` citations |
| `uriel.py` | Uriel | light of God | finds the exact supporting quote |
| `raguel.py` | Raguel | justice | independent NLI verifier |
| `raphael.py` | Raphael | the healer | repairs or drops unsupported sentences |
| `gabriel.py` | Gabriel | the messenger | renders the Obsidian note |
| `pravuil.py` | Pravuil | keeper of the heavenly records | adds articles to the vault and writes verified key points and topic notes |
| `ophaniel.py` | Ophaniel | order and precision | maths check: formulas, relation signs, big-O, numbers |
| `raziel.py` | Raziel | keeper of secrets | files a web page under the right library topic |
| `zachriel.py` | Zachriel | angel of memory | flashcards from verified sentences |

## Configuration

All settings live in `backend/michael/config.py` and can be overridden with `MICHAEL_*` environment variables, e.g. `MICHAEL_LLM=qwen2.5:7b`, `MICHAEL_VAULT`, `MICHAEL_OLLAMA_URL`. The default thresholds are entailment ≥ 0.70 for SUPPORTED and ≥ 0.40 for PARTIAL.
