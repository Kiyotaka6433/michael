"""An MCP server, so that an assistant can check its own answers against your files before it shows them.

    backedby mcp notes/ papers/
"""
import argparse
import threading

from .checker import UNSUPPORTED, Checker, claims_of
from .sources import load

LIMIT = 60                     # sentences per call: more would run into the time limits of MCP clients


def build(sources: list[str], model: str = "large", threshold: float = 0.9, checker: Checker | None = None):
    try:
        from mcp.server.mcpserver import MCPServer
    except ImportError:                                   # mcp 1.x
        from mcp.server.fastmcp import FastMCP as MCPServer
    server = MCPServer(name="backedby", instructions=(
        "Checks text against the user's own files, sentence by sentence. Call check_text on an answer before you present it "
        "as fact. Cite the quote and place it returns. Say clearly which sentences are not supported."))
    checker = checker or Checker(model, threshold)
    one_at_a_time = threading.Lock()                      # the model already uses every core

    @server.tool()
    def check_text(text: str, evidence: str | None = None) -> dict:
        """Check a text of up to 60 sentences against the user's files, or against `evidence` if it is given.

        Every sentence gets a verdict: "supported" (the quote proves it), "partial" (related, not proven) or
        "unsupported" (nothing in the sources proves it, which does not mean that it is false), with the quote and
        its file and line. Takes a few seconds per sentence."""
        if (count := len(claims_of(text))) > LIMIT:
            raise ValueError(f"{count} sentences; send at most {LIMIT} at a time")
        with one_at_a_time:
            # read again on every call: the files may have changed
            index = load({"evidence": evidence} if evidence else sources)
            report = checker.check(text, index).to_dict()
        for s in report["sentences"]:
            if s["verdict"] == UNSUPPORTED:
                s["quotes"] = []                          # the closest passage would look like a citation
        return report

    return server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="backedby mcp", description=__doc__.split("\n")[0])
    parser.add_argument("sources", nargs="+", help="files or folders to check against")
    parser.add_argument("--model", default="large")
    parser.add_argument("--threshold", type=float, default=0.9)
    args = parser.parse_args(argv)
    try:
        load(args.sources)                                # a wrong path should fail now, not on the first call
    except (OSError, RuntimeError) as e:
        parser.exit(2, f"backedby: {e}\n")
    build(args.sources, args.model, args.threshold).run("stdio")
    return 0
