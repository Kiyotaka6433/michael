"""Reads source files into passages and finds the passages closest to a sentence."""
import math
import os
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from .text import Span, blocks, headings, mask, sentences

TEXT_SUFFIXES = {".md", ".markdown", ".txt", ".rst", ".text"}
PASSAGE_CHARS = 900
_STOP = frozenset("a an and are as at be by for from has have in is it its of on or that the this to was were which with".split())


@dataclass(frozen=True, eq=False)
class Passage:
    """A few whole paragraphs, or part of a long one. ``blocks`` and ``sentences`` are offsets into ``text``."""
    source: str
    title: str
    text: str
    blocks: list[list[Span]]           # the sentences of each paragraph
    heading: str = ""
    first_line: int = 1
    page: int = 0

    def where(self, position: int) -> str:
        if self.page:
            return f"{self.source} p. {self.page}"
        return f"{self.source}:{self.first_line + self.text.count(chr(10), 0, position)}"


@dataclass
class Index:
    """BM25 over all passages. Plain Python: the model takes seconds per sentence, the search milliseconds."""
    passages: list[Passage]
    files: int = 0
    _postings: dict[str, list[tuple[int, int]]] = field(default_factory=dict, repr=False)
    _lengths: list[int] = field(default_factory=list, repr=False)

    def __post_init__(self):
        for i, p in enumerate(self.passages):
            words = words_of(f"{p.title} {p.heading} {p.text}")
            self._lengths.append(len(words))
            for w, n in Counter(words).items():
                self._postings.setdefault(w, []).append((i, n))

    def search(self, query: str, k: int) -> list[Passage]:
        scores: Counter = Counter()
        mean = sum(self._lengths) / max(1, len(self._lengths)) or 1
        for w in set(words_of(query)):
            found = self._postings.get(w, ())
            idf = math.log(1 + (len(self.passages) - len(found) + 0.5) / (len(found) + 0.5))
            for i, n in found:
                scores[i] += idf * n * 2.5 / (n + 1.5 * (0.25 + 0.75 * self._lengths[i] / mean))
        return [self.passages[i] for i, _ in scores.most_common(k)]


def words_of(text: str) -> list[str]:
    words = re.findall(r"[^\W_]+", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words if w not in _STOP]


def passages_of(source: str, raw: str, title: str = "", page: int = 0) -> list[Passage]:
    text = mask(raw)
    titles = headings(text)
    title = title or (titles[0][1] if titles else re.sub(r"[-_]+", " ", Path(source).stem))
    out: list[Passage] = []
    group: list[list[Span]] = []

    def close():
        if not group:
            return
        start, end = group[0][0][0], group[-1][-1][1]
        above = [h for at, h in titles if at <= start]
        out.append(Passage(source, title, text[start:end], [[(s - start, e - start) for s, e in b] for b in group],
                           above[-1] if above and above[-1] != title else "", text.count("\n", 0, start) + 1, page))
        group.clear()

    last_heading = None
    for block in blocks(text):
        heading = max((at for at, _ in titles if at <= block[0]), default=None)
        pieces = _pieces(sentences(text, block))
        if group and (heading != last_heading or pieces[0][-1][1] - group[0][0][0] > PASSAGE_CHARS):
            close()
        last_heading = heading
        for piece in pieces[:-1]:
            group.append(piece)
            close()
        group.append(pieces[-1])
    close()
    return out


def _pieces(spans: list[Span]) -> list[list[Span]]:
    """A very long paragraph in pieces that overlap by one sentence."""
    out, i = [], 0
    while True:
        j = i + 1
        while j < len(spans) and spans[j][1] - spans[i][0] <= 2 * PASSAGE_CHARS:
            j += 1
        out.append(spans[i:j])
        if j >= len(spans):
            return out
        i = j - 1 if j - 1 > i else j


def load(sources, exclude: Path | None = None) -> Index:
    """``sources``: a path, several paths (files or folders), or ``{name: text}``."""
    if isinstance(sources, Mapping):
        return Index([p for name, text in sources.items() for p in passages_of(name, text)], len(sources))
    if isinstance(sources, (str, os.PathLike)):
        sources = [sources]
    passages, files = [], 0
    for path in _files(sources):
        if exclude is not None and path.resolve() == exclude.resolve():
            continue                                                   # a text can't back itself
        files += 1
        passages += _pdf(path) if path.suffix.lower() == ".pdf" else passages_of(
            path.as_posix(), path.read_text(encoding="utf-8-sig", errors="replace"))
    return Index(passages, files)


def _files(sources: Iterable) -> list[Path]:
    found: dict[Path, None] = {}
    for source in map(Path, sources):
        if source.is_dir():
            for root, folders, names in os.walk(source):
                folders[:] = sorted(f for f in folders if not f.startswith(".") and f not in ("node_modules", "__pycache__"))
                found.update((Path(root, n), None) for n in sorted(names)
                             if Path(n).suffix.lower() in TEXT_SUFFIXES | {".pdf"})
        elif source.is_file():
            found[source] = None
        else:
            raise FileNotFoundError(f"no such file or folder: {source}")
    return list(found)


def _pdf(path: Path) -> list[Passage]:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise RuntimeError(f"{path} is a PDF. To read PDFs: pip install \"backedby[pdf]\"") from None
    out = []
    for number, page in enumerate(PdfReader(path).pages, 1):
        # lines are broken by the page, not by the author: undo hyphenation, keep blank lines as paragraph breaks
        text = re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", page.extract_text() or "")
        out += passages_of(path.as_posix(), text, title=path.stem, page=number)
    return out
