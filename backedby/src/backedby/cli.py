"""backedby answer.md notes/ papers/    or, as a server for AI assistants:    backedby mcp notes/    or, to see it work:    backedby demo"""
import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__
from .checker import PARTLY, SUPPORTED, UNSUPPORTED, Checker, Report

MARKS = {SUPPORTED: ("✓", "32"), PARTLY: ("~", "33"), UNSUPPORTED: ("✗", "31")}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["mcp"]:
        from .mcp_server import main as serve
        return serve(argv[1:])
    if argv[:1] == ["demo"]:
        return demo(argv[1:])
    parser = argparse.ArgumentParser(
        prog="backedby", description="Checks every sentence of a text against your own files and shows the quote that backs it.",
        epilog="Exit code: 0 all good, 1 some sentence failed (see --fail-on), 2 wrong usage. "
               "\"backedby mcp SOURCES\" starts an MCP server instead, and \"backedby demo\" runs it on a built-in example.")
    parser.add_argument("text", help="the file to check, or - to read standard input")
    parser.add_argument("sources", nargs="+", help="files or folders to check against (.md, .txt, .rst, .pdf)")
    parser.add_argument("--model", default="large", help="large (default), fast (small picks what large judges), small (fastest, misses more), "
                        "or a Hugging Face NLI model")
    parser.add_argument("--threshold", type=float, default=0.9, help="how sure the model must be, 0 to 1 (default 0.9)")
    parser.add_argument("--fail-on", choices=["unsupported", "partial", "never"], default="unsupported",
                        help="the mildest verdict that gives exit code 1 (default unsupported)")
    parser.add_argument("--all", action="store_true", help="list the supported sentences too")
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    parser.add_argument("--no-cache", action="store_true", help="don't keep scores on disk")
    parser.add_argument("--version", action="version", version=f"backedby {__version__}")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        path = None if args.text == "-" else Path(args.text)
        text = sys.stdin.read() if path is None else path.read_text(encoding="utf-8-sig", errors="replace")
        report = Checker(args.model, args.threshold, not args.no_cache).check(text, args.sources, exclude=path)
    except (OSError, ValueError, RuntimeError) as e:
        print(f"backedby: {e}", file=sys.stderr)
        return 2
    if not report.passages:
        print("backedby: the sources contain no text", file=sys.stderr)
        return 2
    print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2) if args.json else render(report, args.text, args.all))
    failing = {"unsupported": {UNSUPPORTED}, "partial": {UNSUPPORTED, PARTLY}, "never": set()}[args.fail_on]
    return int(any(s.verdict in failing for s in report.sentences))


def demo(argv: list[str]) -> int:
    """Checks a short answer that comes with backedby against two notes that come with it, so nothing needs preparing."""
    parser = argparse.ArgumentParser(prog="backedby demo", description="Runs backedby on a built-in example.")
    parser.add_argument("--model", default="large", help="as for a normal check")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    folder = Path(__file__).parent / "demo"
    answer = (folder / "answer.md").read_text(encoding="utf-8")
    notes = {f"notes/{p.name}": p.read_text(encoding="utf-8") for p in sorted((folder / "notes").iterdir())}
    print("The answer to check, as a chatbot might write it:\n")
    print("\n".join("    " + line if line else "" for line in answer.strip().splitlines()))
    print(f"\nThe sources: {', '.join(notes)}. The first run downloads the model, then it works offline.\n")
    try:
        report = Checker(args.model).check(answer, notes)
    except (OSError, ValueError, RuntimeError) as e:
        print(f"backedby: {e}", file=sys.stderr)
        return 2
    print(render(report, "answer.md", everything=True))
    print("\nOn your own files: backedby your-answer.md your-notes/")
    return 0


def console_has_colors() -> bool:
    """Older Windows consoles print color codes as text until a program asks them not to."""
    if os.name != "nt":
        return True
    import ctypes
    kernel, mode = ctypes.windll.kernel32, ctypes.c_ulong()
    kernel.GetStdHandle.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(kernel.GetStdHandle(-11))
    return bool(kernel.GetConsoleMode(handle, ctypes.byref(mode)) and kernel.SetConsoleMode(handle, mode.value | 4))


def render(report: Report, name: str, everything: bool = False, color: bool | None = None) -> str:
    if color is None:
        color = sys.stdout.isatty() and "NO_COLOR" not in os.environ and console_has_colors()
    paint = lambda s, code: f"\033[{code}m{s}\033[0m" if color else s
    out = []
    for s in report.sentences:
        if s.verdict == SUPPORTED and not everything:
            continue
        mark, code = MARKS[s.verdict]
        out.append(f"{paint(mark, code)} line {s.line}: {s.text}")
        if s.read_as:
            out.append(f"    read as: {s.read_as}")
        if s.note:
            out.append(f"    {s.note}")
        if s.contradicted_by:
            out.append(f"    the source says otherwise: “{s.contradicted_by['quote']}” ({s.contradicted_by['where']})")
        elif s.verdict != UNSUPPORTED:
            lead = "" if s.verdict == SUPPORTED else "closest: "
            out += [f"    {lead}“{q['quote']}” ({q['where']})" for q in s.quotes]
        out.append("")
    total = len(report.sentences)
    out.append(f"{name}: {report.count(SUPPORTED)} of {total} sentence{'s' * (total != 1)} supported, "
               f"{report.count(PARTLY)} partly, {report.count(UNSUPPORTED)} not "
               f"({report.files} source file{'s' * (report.files != 1)})")
    return "\n".join(out)
