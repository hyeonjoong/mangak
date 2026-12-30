"""Compare every compaction of a session with what stood before it."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .actions import against, forbidden
from .compare import CHANGED, KEPT, MISSING, OTHER_LANGUAGE, UNCLEAR, Summary, verdict
from .items import KINDS, Item, collect
from .transcript import Compaction, Event, Session

STATES = (KEPT, CHANGED, MISSING, UNCLEAR)


@dataclass
class Row:
    item: Item
    state: str
    evidence: str = ""
    word_for_word: bool = False  # the message itself stayed beside the summary
    earlier: bool = False  # was already gone after an earlier compaction
    checkable: bool = False
    against: list[Event] = field(default_factory=list)


@dataclass
class Result:
    number: int
    compaction: Compaction
    rows: list[Row]
    ended: int  # instructions and decisions the person took back or replaced before this compaction

    def new(self) -> list[Row]:
        return [r for r in self.rows if not r.earlier]

    def count(self) -> dict[str, dict[str, int]]:
        c = Counter((r.item.kind, r.state) for r in self.new())
        return {k: {s: c[k, s] for s in STATES} for k in KINDS}


def compare(items: list[Item], c: Compaction) -> list[Row]:
    summary = Summary(c.summary)
    rows = []
    for x in items:
        if x.ended:
            continue
        if x.uuid and x.uuid in c.kept:
            rows.append(Row(x, KEPT, x.text, word_for_word=True))
        else:
            rows.append(Row(x, *verdict(x, summary)))
    return rows


def check(s: Session) -> list[Result]:
    out: list[Result] = []
    gone: set[tuple[str, str]] = set()
    for n, c in enumerate(s.compactions, 1):
        items = collect(s.events[: c.before])
        rows = compare(items, c)
        until = s.compactions[n].before if n < len(s.compactions) else len(s.events)
        for r in rows:
            key = (r.item.kind, r.item.text)
            lost = r.state in (MISSING, CHANGED)
            r.earlier = lost and key in gone
            r.checkable = forbidden(r.item) is not None
            if lost or r.evidence == OTHER_LANGUAGE:
                r.against = against(r.item, s.events, c.before, until)
            if lost:
                gone.add(key)
            else:
                gone.discard(key)
        out.append(Result(n, c, rows, sum(bool(x.ended) for x in items)))
    return out
