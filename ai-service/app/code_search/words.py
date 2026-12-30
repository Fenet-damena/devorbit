"""Turn code and questions into comparable words: "pageCount" and "page counts" both match."""

import re

_WORD = re.compile(r"[^\W_]+(?:_+[^\W_]+)*")
_PART = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+|[^\W\d_A-Za-z]+")

# Too common in questions or in Python to say what the code is about.
_COMMON = frozenset(
    """a an and are as at be because but by can cannot do does even for from get gives has have i if
    in instead into is it its my no not of on or so still that the then this to too was when which
    while why with without def self return none true false class import""".split()
)


def words(text: str) -> list[str]:
    found: list[str] = []
    for match in _WORD.findall(text):
        parts = _PART.findall(match)
        if len(parts) > 1:
            found.append(match.lower())  # The exact name, so searching for it works best.
        found.extend(_singular(part.lower()) for part in parts)
    return [word for word in found if word not in _COMMON]


def _singular(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word
