"""Markdown syntax patterns used by the PDF chunker (no content words).

Tunable numbers (token limits, overlap, page-furniture thresholds) live in app/config.py.
"""
import re

HEADING_MD = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
TABLE_SEP = re.compile(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
LIST_ITEM = re.compile(r"^\s*(?:[-*\u2022]|\d{1,3}[.)])\s+\S")
BOLD_LEAD = re.compile(r"^\*\*(?P<label>[^*]{1,60}?)\*\*")
BOLD_ONLY = re.compile(r"^\*\*[^*]{2,160}\*\*$")
IMAGE_PLACEHOLDER = re.compile(r"^\W*==>.*<==\W*$")
BR = re.compile(r"<br\s*/?>", re.I)
TERMINAL = (".", ":", ";", "!", "?", ")", '"', "\u201d", "\u2019")
