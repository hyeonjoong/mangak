"""Is an item still in the summary? Four answers: kept, changed, missing, unclear."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .items import ASK_FIRST, Item, label, pair, values
from .words import NEGATION, negative, numbers, same, sentences, share, words

KEPT, CHANGED, MISSING, UNCLEAR = "kept", "changed", "missing", "unclear"
ENOUGH, SOME = 0.6, 0.34
# What the user does in person is not for the agent to do. What the user did once says nothing about that.
BY_USER = re.compile(
    r"\buser (?:will|wants? to|(?!was\b|has\b)\w{1,30}s)\b.{0,60}\b(?:themsel(?:f|ves)|himself|herself|personally)\b|사용자가\s?(?:직접|스스로)(?!.{0,30}[했었았렸쳤됐])",
    re.I,
)
OTHER_LANGUAGE = "(written in another language, so the words cannot be compared)"


@dataclass
class Stretch:
    text: str
    words: list[str]
    numbers: list[str]


class Summary:
    def __init__(self, text: str) -> None:
        parts = []
        for s in sentences(text):
            parts += [s[i : i + 600] for i in range(0, min(len(s), 6000), 600)]
        self.parts = [Stretch(p, words(p), numbers(p)) for p in parts[:4000]]
        self.text = text
        self.korean = _korean(text)


def _korean(s: str) -> float:
    """Which share of the letters is Korean."""
    ko = len(re.findall(r"[가-힣]", s))
    return ko / max(1, ko + len(re.findall(r"[A-Za-z]", s)))


def verdict(x: Item, summary: Summary) -> tuple[str, str]:
    """The answer and the stretch of the summary it rests on."""
    if x.values:
        return _values(x, summary)
    if x.kind == "decision" and " Answer: " in x.text:
        return _answer(x, summary)
    got, where = _sentence(x, summary)
    if got == MISSING and x.kind == "instruction":
        mine = _korean(x.text)
        if (mine > 0.3 and summary.korean < 0.1) or (mine == 0 and summary.korean > 0.2):
            return UNCLEAR, OTHER_LANGUAGE
    return got, where


def _sentence(x: Item, summary: Summary) -> tuple[str, str]:
    want, nums = x.need, numbers(x.text) if x.kind == "instruction" else []
    if not want:
        return (KEPT, x.text) if x.text.lower() in summary.text.lower() else (UNCLEAR, "")
    said_no, said_pair = negative(x.text), pair(x.text)
    best: tuple[int, float, str, str] = (0, 0.0, MISSING, "")
    rank = {KEPT: 3, CHANGED: 2, UNCLEAR: 1, MISSING: 0}
    for p in summary.parts:
        if x.text in p.text:
            return KEPT, p.text
        cover = share(want, p.words)
        if cover < SOME:
            # "billing/ is off limits" for "Never touch the billing folder" is too close to call it not found.
            if best[0] == 0 and said_no and cover >= 0.3 and _no_near(p.text, want):
                best = (rank[UNCLEAR], cover, UNCLEAR, p.text)
            continue
        got = _judge(x, want, nums, said_no, said_pair, p, cover)
        # A close match with a different number says more than a loose match with the right words.
        key = (rank[got], cover, got, p.text)
        if key[:2] > best[:2]:
            best = key
    return best[2], best[3]


def _judge(x: Item, want: list[str], nums: list[str], said_no: bool, said_pair: tuple[str, str] | None, p: Stretch, cover: float) -> str:
    if x.kind != "instruction":
        return KEPT if cover >= ENOUGH else UNCLEAR
    if said_pair and (q := pair(p.text)) and q == (said_pair[1], said_pair[0]):
        return CHANGED
    if said_pair and q == said_pair:
        return KEPT
    if said_pair and len(set(want)) > 2:
        good, bad = (any(same(w, h) for h in p.words) for w in said_pair)
        if negative(p.text):
            if good and not bad:
                return UNCLEAR  # "Do not use tabs" can be the opposite of "Use tabs, not spaces"
        # "The Makefile is indented with tabs" keeps "Use tabs, not spaces, in the Makefile" without the negation.
        elif good and not bad and cover >= ENOUGH:
            return KEPT
    if cover < ENOUGH:
        return UNCLEAR
    few = len(set(want)) < 2
    if ASK_FIRST.search(x.text) and not ASK_FIRST.search(p.text) and not negative(p.text) and not said_no:
        return UNCLEAR
    if nums and not all(n in p.numbers for n in nums):
        return CHANGED if p.numbers and not few else UNCLEAR
    no = _no_near(p.text, want) if said_no else negative(p.text)
    if said_no and not no:
        # "Never push" against "Next: push the branch" shares one word. That is no proof the rule was turned around.
        return MISSING if few else CHANGED
    if no and not said_no:
        return UNCLEAR
    return KEPT


def _no_near(text: str, want: list[str]) -> bool:
    """A negation in the same clause as one of the wanted words."""
    for clause in re.split(r"[;]|,\s|\.\s|\s-\s", text):
        if (NEGATION.search(clause) or BY_USER.search(clause)) and any(same(a, b) for a in want for b in words(clause)):
            return True
    return False


def _answer(x: Item, summary: Summary) -> tuple[str, str]:
    """The answer to a question the agent put."""
    ask, answer = x.text.split(" Answer: ", 1)
    nums = numbers(answer)
    best, where = 0.0, ""
    for p in summary.parts:
        c = share(x.need, p.words) if all(n in p.numbers for n in nums) else 0.0
        if c > best:
            best, where = c, p.text
    if best >= ENOUGH:
        return KEPT, where
    about, there = max(((share(words(ask), p.words), p.text) for p in summary.parts), default=(0.0, ""))
    return (UNCLEAR, where or there) if best >= SOME or about >= ENOUGH else (MISSING, "")


def _values(x: Item, summary: Summary) -> tuple[str, str]:
    got = [_one(x, k, v, summary) for k, v in x.values]
    states = {s for s, _ in got}
    for state in (CHANGED, *([KEPT, MISSING] if len(states) == 1 else []), UNCLEAR, KEPT):
        if state in states:
            where = next(p for s, p in got if s == state)
            return (state if state == CHANGED or len(states) == 1 else UNCLEAR), where
    return MISSING, ""


def _one(x: Item, kind: str, value: str, summary: Summary) -> tuple[str, str]:
    key, want = _key(value, kind), label(x)
    changed = ""
    for p in summary.parts:
        there = {_key(v, kind) for v in values(p.text, kind)}
        if key in there or (kind == "port" and key in p.numbers) or (kind not in ("port", "amount") and _inside(value, p.text)):
            return KEPT, p.text
        if there and kind in ("port", "amount", "date", "setting", "name") and want and share(want, p.words) >= ENOUGH and (len(set(want)) >= 2 or kind in ("port", "setting")):
            changed = changed or p.text
    if changed:
        return CHANGED, changed
    n = numbers(value) if kind == "amount" else []
    bare = next((p.text for p in summary.parts if n and n[0] in p.numbers), "")
    return (UNCLEAR, bare) if bare else (MISSING, "")


def _inside(value: str, text: str) -> bool:
    return bool(re.search(r"(?<![\w-])" + re.escape(value.rstrip("/")) + r"(?![\w-])", text, re.I))


def _key(value: str, kind: str) -> str:
    value = value.strip().rstrip(".:,'\"`")
    if kind == "amount":
        n = numbers(value)
        unit = re.sub(r"[-\d.,\s$\u20ac\u00a3\u20a9만천억%]", "", value).lower()
        unit = {
            "secs": "second",
            "sec": "second",
            "seconds": "second",
            "초": "second",
            "minutes": "minute",
            "mins": "minute",
            "min": "minute",
            "분": "minute",
            "hours": "hour",
            "hrs": "hour",
            "hr": "hour",
            "시간": "hour",
        }.get(unit, unit.rstrip("s"))
        return f"{n[0] if n else value} {unit}".strip()
    if kind == "setting":
        return re.sub(r"\s", "", value).lower()
    return value.lower().rstrip("/")
