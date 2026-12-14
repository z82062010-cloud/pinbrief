"""Rank English identifiers and Chinese text without a model."""
import re
import unicodedata
from itertools import pairwise

TERMS = re.compile(r"[a-z0-9]+(?:[._-][a-z0-9]+)*|[\u3400-\u9fff]+")


def tokens(text):
    result = set()
    for match in TERMS.finditer(unicodedata.normalize("NFKC", text).casefold()):
        term = match.group()
        if term.isascii():
            result.add(term)
            result.update(re.split("[._-]", term))
        else:
            result.update(term)
            result.update(map("".join, pairwise(term)))
    return result
