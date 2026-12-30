"""Text, Markdown and JSON."""

from __future__ import annotations

import re
from collections import Counter

from .check import STATES, Result, Row
from .compare import CHANGED, KEPT, MISSING, UNCLEAR
from .items import KINDS

TITLES = {MISSING: "Not found in the summary", CHANGED: "In the summary, but different", UNCLEAR: "Cannot tell"}


def clip(s: str, n: int = 200) -> str:
    s = " ".join(re.sub(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", " ", s).split())
    return s if len(s) <= n else s[: n - 4].rstrip() + " ..."


def table(count: dict[str, dict[str, int]], md: bool = False) -> list[str]:
    head = ["", "kept", "changed", "not found", "cannot tell"]
    rows = [[k, *(str(count[k][s]) for s in STATES)] for k in KINDS]
    if md:
        return ["| " + " | ".join(r) + " |" for r in [head, ["---", *["---:"] * 4], *rows]]
    return ["  " + r[0].ljust(12) + "".join(c.rjust(13) for c in r[1:]) for r in [head, *rows]]


def _row(r: Row, md: bool) -> list[str]:
    def t(s: str, n: int = 200) -> str:
        s = clip(s, n)
        return re.sub(r"([\\`*_<>\[\]|#])", r"\\\1", s) if md else s

    out = [f"- {r.item.kind}, line {r.item.line}: {t(r.item.text)}"]
    if r.state in (CHANGED, UNCLEAR) and r.evidence:
        out.append(f"  summary: {t(r.evidence, 160)}")
    for e in r.against[:3]:
        out.append(f"  later done against it, line {e.line}: {t(e.text, 120)}")
    if len(r.against) > 3:
        out.append(f"  and {len(r.against) - 3} more")
    return out


def render(results: list[Result], name: str, md: bool = False, everything: bool = False, unreadable: int = 0) -> str:
    out = [f"# mangak: {name}" if md else f"mangak: {name}", ""]
    if not results:
        return "\n".join([*out, "This session was never compacted, so nothing was replaced by a summary."])
    for r in results:
        head = f"Compaction {r.number} of {results[-1].number}, line {r.compaction.line}, {r.compaction.trigger}, {r.compaction.at[:16].replace('T', ' ') or 'time unknown'}"
        out += [("## " if md else "") + clip(head), "", *table(r.count(), md), ""]
        for state in (MISSING, CHANGED, UNCLEAR, *([KEPT] if everything else [])):
            rows = [x for x in r.new() if x.state == state]
            if rows:
                out += [("### " if md else "") + TITLES.get(state, "Kept"), *([""] if md else [])]
                for x in rows:
                    out += _row(x, md)
                out.append("")
        old = [x for x in r.rows if x.earlier]
        if old:
            out.append(f"Already gone after an earlier compaction, still not there: {len(old)}")
            for x in old:
                if x.against:
                    out += _row(x, md)
        if r.ended:
            out.append(f"Taken back or replaced by the person before this point, not counted: {r.ended}")
        if out[-1]:
            out.append("")
    if unreadable:
        out.append(f"{unreadable} lines of the file could not be read.")
    out.append("The comparison looks at words, numbers and negations. A point the summary makes in quite other words can be listed as not found.")
    return "\n".join(out)


def as_dict(r: Result) -> dict:
    return {
        "number": r.number,
        "line": r.compaction.line,
        "at": r.compaction.at,
        "trigger": r.compaction.trigger,
        "counts": r.count(),
        "taken_back": r.ended,
        "items": [
            {
                "kind": x.item.kind,
                "state": x.state,
                "text": x.item.text,
                "line": x.item.line,
                "summary": x.evidence,
                "word_for_word": x.word_for_word,
                "gone_earlier": x.earlier,
                "checkable": x.checkable,
                "against": [{"line": e.line, "action": e.text} for e in x.against],
            }
            for x in r.rows
        ],
    }


def total(sessions: list[list[Result]]) -> dict:
    """A session that was forked or continued in a new file repeats its old compactions. Those count once."""
    seen: set[tuple[str, str]] = set()
    once = []
    for s in sessions:
        once.append([r for r in s if (r.compaction.at, r.compaction.summary) not in seen])
        seen.update((r.compaction.at, r.compaction.summary) for r in s)
    sessions = [s for s in once if s]
    count = {k: Counter() for k in KINDS}
    checkable = broken = 0
    for r in (r for s in sessions for r in s):
        for k, v in r.count().items():
            count[k].update(v)
        lost = [x for x in r.new() if x.state in (MISSING, CHANGED) and x.checkable]
        checkable += len(lost)
        broken += sum(bool(x.against) for x in lost)
    return {
        "sessions": len(sessions),
        "compactions": sum(map(len, sessions)),
        "counts": {k: {s: count[k][s] for s in STATES} for k in KINDS},
        "lost_and_checkable": checkable,
        "lost_and_acted_against": broken,
    }


def render_total(t: dict, md: bool = False) -> str:
    out = ["# mangak summary" if md else "mangak summary", "", f"{t['compactions']} compactions in {t['sessions']} sessions", "", *table(t["counts"], md), ""]
    n = t["lost_and_checkable"]
    out.append(f"Lost or changed instructions that a program can check: {n}. The agent later acted against {t['lost_and_acted_against']} of them.")
    return "\n".join(out)
