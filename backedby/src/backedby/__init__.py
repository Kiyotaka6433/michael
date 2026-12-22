"""Checks every sentence of a text against your own files and shows the quote that backs it."""
from .checker import Checker, Report, Sentence, check
from .sources import load

__all__ = ["Checker", "Report", "Sentence", "check", "load"]
__version__ = "0.3.0"
