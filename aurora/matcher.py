"""Turn free-form symptom descriptions into matched conditions and articles.

Matching is phrase-based: every keyword in ``data/symptoms.json`` is matched as a
whole-word sequence, a trailing plural ("headaches") still counts, and a keyword
preceded by a negator within three words ("I don't have a fever") is ignored.
The same rules are implemented in ``web/aurora.js`` so the site and the CLI agree.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources
from typing import Optional

NEGATION_WINDOW = 3
CLAUSE_BREAKS = {".", "but", "though", "although", "except"}


@dataclass(frozen=True)
class Article:
    title: str
    url: str


@dataclass(frozen=True)
class ConditionMatch:
    id: str
    name: str
    article: Article
    matched: tuple[str, ...]


@dataclass(frozen=True)
class RedFlag:
    id: str
    message: str
    matched: tuple[str, ...]


@dataclass
class Assessment:
    status: Optional[str]  # "sick", "healthy" or None when unclear
    conditions: list[ConditionMatch] = field(default_factory=list)
    red_flags: list[RedFlag] = field(default_factory=list)

    @property
    def urgent(self) -> bool:
        return bool(self.red_flags)


@lru_cache(maxsize=1)
def load_db() -> dict:
    text = resources.files("aurora").joinpath("data/symptoms.json").read_text(encoding="utf-8")
    return json.loads(text)


def tokenize(text: str) -> list[str]:
    text = text.lower().replace("’", "'")
    text = re.sub(r"[.!?;,\n]+", " . ", text)  # sentence/clause breaks become "."
    text = re.sub(r"[^a-z0-9'. ]+", " ", text)
    return text.split()


def _token_matches(token: str, word: str, last: bool) -> bool:
    if token == word:
        return True
    return last and token in (word + "s", word + "es")


def find_phrase(tokens: list[str], phrase: str, negators: set[str]) -> tuple[bool, bool]:
    """Return (found_affirmed, found_negated) for ``phrase`` in ``tokens``."""
    words = tokenize(phrase)
    n = len(words)
    affirmed = negated = False
    for i in range(len(tokens) - n + 1):
        if all(_token_matches(tokens[i + j], words[j], j == n - 1) for j in range(n)):
            window = tokens[max(0, i - NEGATION_WINDOW):i]
            for k in range(len(window) - 1, -1, -1):  # stop at a clause break
                if window[k] in CLAUSE_BREAKS:
                    window = window[k + 1:]
                    break
            if any(w in negators for w in window):
                negated = True
            else:
                affirmed = True
    return affirmed, negated


def _hits(tokens: list[str], keywords: list[str], negators: set[str]) -> tuple[list[str], list[str]]:
    pos, neg = [], []
    for kw in keywords:
        a, n = find_phrase(tokens, kw, negators)
        if a:
            pos.append(kw)
        if n:
            neg.append(kw)
    return pos, neg


def _drop_contained(hits: list[str]) -> list[str]:
    """Drop keywords that are part of a longer matched keyword ("throat" in "sore throat")."""
    return [h for h in hits if not any(h != o and re.search(rf"\b{re.escape(h)}\b", o) for o in hits)]


def detect_status(text: str, db: Optional[dict] = None) -> Optional[str]:
    db = db or load_db()
    tokens = tokenize(text)
    negators = set(db["negators"])
    sick_pos, sick_neg = _hits(tokens, db["status"]["sick"], negators)
    healthy_pos, healthy_neg = _hits(tokens, db["status"]["healthy"], negators)
    sick_score = len(_drop_contained(sick_pos)) + len(healthy_neg)
    healthy_score = len(healthy_pos) + len(sick_neg)
    if sick_score > healthy_score:
        return "sick"
    if healthy_score > sick_score:
        return "healthy"
    return None


def assess(text: str, db: Optional[dict] = None) -> Assessment:
    db = db or load_db()
    tokens = tokenize(text)
    negators = set(db["negators"])

    red_flags = []
    for flag in db["red_flags"]:
        pos, _ = _hits(tokens, flag["keywords"], negators)
        if pos:
            red_flags.append(RedFlag(flag["id"], flag["message"], tuple(pos)))

    scored = []
    for order, cond in enumerate(db["conditions"]):
        pos, _ = _hits(tokens, cond["keywords"], negators)
        pos = _drop_contained(pos)
        if pos:
            art = Article(cond["article"]["title"], cond["article"]["url"])
            scored.append((-len(pos), order, ConditionMatch(cond["id"], cond["name"], art, tuple(pos))))
    conditions = [m for *_, m in sorted(scored, key=lambda s: (s[0], s[1]))]

    status = "sick" if (conditions or red_flags) else detect_status(text, db)
    return Assessment(status=status, conditions=conditions, red_flags=red_flags)
