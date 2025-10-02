"""msgparse - Email Message Parser

A Python utility for parsing and analyzing email files in MSG and EML formats.
"""

__version__ = "1.0.0"
__author__ = "surprisequiona"

from .msgparse import Message, extract_links, main

__all__ = ["Message", "extract_links", "main"]
