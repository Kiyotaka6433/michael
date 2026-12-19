"""Splits Markdown or plain text into paragraphs and sentences, always as offsets into the original text."""
import re

# Structure that states nothing: headings, tables, rules, figures, callout titles, link definitions.
_STRUCTURE = re.compile(r"[ \t]*(#{1,6} |\||-{3,}\s*$|\*{3,}\s*$|={3,}\s*$|!\[|>\s*\[!|\[[^\]]+\]:\s)")
_HEADING = re.compile(r"^#{1,6} +(.+?) *#*$", re.M)
_MARKER = re.compile(r"[ \t]*(?:>[ \t]*)*(?:(?:[-*+]|\d{1,3}[.)])[ \t]+(?:\[[ xX]\][ \t]+)?)?")
_NEW_ITEM = re.compile(r"[ \t]*(?:>[ \t]*)*(?:[-*+]|\d{1,3}[.)])[ \t]+")
_SENTENCE_END = re.compile(r"(?<=[.!?])[\"')\]*_]*\s+(?=[\"'(\[*_]*[A-Z0-9$`])")
# "N." or "Ya." (an initial), "et al." and the like do not end a sentence
_NOT_AN_END = re.compile(r"(?:(?:^|[\s(])[A-Z][a-z]?|\b(?:et al|e\.g|i\.e|vs|cf|Fig|Eq|Sec|Dr|Mr|Mrs|Prof|approx|resp))\.$")
_HIDDEN = re.compile(r"\A---\r?\n.*?\n---[ \t]*(?=\r?\n|\Z)|^[ \t]*(```|~~~).*?^[ \t]*\1[ \t]*(?=\r?$)|<!--.*?-->", re.S | re.M)

Span = tuple[int, int]


def mask(text: str) -> str:
    """Front matter, code blocks and comments as spaces, so that every offset and line number stays right."""
    return _HIDDEN.sub(lambda m: re.sub(r"[^\r\n]", " ", m.group()), text)


def blocks(text: str) -> list[Span]:
    """Paragraphs and list items. Lines wrapped by hand belong to the paragraph or item they continue."""
    out: list[Span] = []
    current: Span | None = None
    quoted = False
    position = 0
    for line in text.splitlines(keepends=True):
        start, end = position, position + len(line.rstrip())
        position += len(line)
        if not line.strip() or _STRUCTURE.match(line):
            if current:
                out.append(current)
            current = None
        elif current and not _NEW_ITEM.match(line) and not (line.lstrip().startswith(">") and not quoted):
            current = (current[0], end)
        else:
            if current:
                out.append(current)
            current = (start + _MARKER.match(line).end(), end)
            quoted = line.lstrip().startswith(">")
    if current:
        out.append(current)
    return [(s, e) for s, e in out if e > s]


def headings(text: str) -> list[tuple[int, str]]:
    return [(m.start(), m.group(1)) for m in _HEADING.finditer(text)]


def sentences(text: str, block: Span) -> list[Span]:
    out: list[Span] = []
    start, end = block
    for m in _SENTENCE_END.finditer(text, start, end):
        if not _NOT_AN_END.search(text[start:m.start()]):
            out.append((start, m.start() + len(m.group().rstrip())))
            start = m.end()
    if start < end:
        out.append((start, end))
    return out


def flat(text: str) -> str:
    """One line: hand-wrapped lines, indentation and quote markers would otherwise end up inside a quote."""
    return " ".join(re.sub(r"\n[ \t]*(?:>[ \t]*)+", "\n", text).split())


def plain(sentence: str) -> str:
    """A sentence as the model should read it: no emphasis marks, footnotes or link targets."""
    s = re.sub(r"\[\^[^\]]+\]|\[\d+(?:,\s*\d+)*\](?!\()", "", flat(sentence))
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"\2", s)
    s = re.sub(r"(?<![\w*])\*(?=\S)([^*]+?)(?<=\S)\*(?![\w*])", r"\1", s)
    return re.sub(r"\s+([.,;:!?])", r"\1", s).strip()
