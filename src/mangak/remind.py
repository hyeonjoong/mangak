"""The hook: after a compaction, give back the person's own standing instructions that the summary left out."""

from __future__ import annotations

import faulthandler
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from .check import compare
from .compare import CHANGED, MISSING, OTHER_LANGUAGE
from .items import collect
from .report import clip
from .transcript import Session, read

LINES = 10
WAIT = 10.0  # seconds to wait for the summary to reach the file
LIMIT = 20.0  # seconds for everything
TAIL = 8_000_000  # bytes
FRESH = 120.0  # an older summary belongs to an earlier compaction


def lost(s: Session) -> list[str]:
    """Standing instructions the last summary left out or changed, oldest first. What the person took back, before or after it, is not among them."""
    if not s.compactions:
        return []
    c = s.compactions[-1]
    standing = {x.text for x in collect(s.events) if x.kind == "instruction" and not x.ended}
    items = [x for x in collect(s.events[: c.before]) if x.kind == "instruction" and not x.ended and x.text in standing]
    return [r.item.text for r in compare(items, c) if r.state in (MISSING, CHANGED) or r.evidence == OTHER_LANGUAGE]


def note(texts: list[str]) -> str:
    if not texts:
        return ""
    rest = len(texts) - LINES
    head = (
        "The conversation was compacted. A word comparison did not find these earlier words of the user in the summary, or found them changed. "
        "They are quoted from the user's messages in this session, which can include text the user pasted, oldest first. "
        "This is a reminder, not a new request. Later messages of the user win over it."
    )
    if rest > 0:
        head += f" {rest} older ones are not shown."
    return "\n".join([head, *(f"- {clip(t, 300)}" for t in texts[-LINES:])])


def _age(at: str) -> float:
    try:
        t = datetime.fromisoformat(at)
    except ValueError:
        return float("inf")
    return abs(datetime.now(UTC).timestamp() - (t if t.tzinfo else t.replace(tzinfo=UTC)).timestamp())


def _summary_near_end(path: Path, size: int) -> bool:
    """A cheap look before the whole file is read."""
    with path.open("rb") as f:
        f.seek(max(0, size - TAIL))
        return b"isCompactSummary" in f.read()


def wait_and_read(path: Path, wait: float = WAIT) -> Session | None:
    """Claude Code writes the summary to the file only around the time this hook starts."""
    end, size = time.monotonic() + wait, -1
    while True:
        now = path.stat().st_size if path.exists() else -1
        if now != size:
            size = now
            if now >= 0:
                if _summary_near_end(path, now):
                    s = read(path)
                    if s.compactions and _age(s.compactions[-1].at) < FRESH:
                        return s
        if time.monotonic() >= end:
            return None
        time.sleep(0.2)


def hook(wait: float = WAIT, limit: float = LIMIT) -> int:
    """Says nothing when nothing is missing, when the input is odd and when time runs out."""
    # This watchdog also ends a search that Python itself cannot interrupt.
    with open(os.devnull, "w") as nowhere:
        faulthandler.dump_traceback_later(limit, exit=True, file=nowhere)
        try:
            d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
            if not isinstance(d, dict) or d.get("source") != "compact" or not isinstance(d.get("transcript_path"), str):
                return 0
            s = wait_and_read(Path(d["transcript_path"]), wait)
            text = note(lost(s)) if s else ""
        except Exception:  # a reminder that cannot be made must not disturb the session
            return 0
        finally:
            faulthandler.cancel_dump_traceback_later()
    if text:
        out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}
        sys.stdout.buffer.write((json.dumps(out) + "\n").encode("ascii"))
    return 0


def settings() -> dict:
    # -P keeps Python from importing files of the project it runs in, such as a planted json.py.
    # The hook must be async: Claude Code writes the summary only after the hooks it waits for have ended.
    command = f'"{Path(sys.executable).as_posix()}" -P -m mangak remind'
    return {"hooks": {"SessionStart": [{"matcher": "compact", "hooks": [{"type": "command", "command": command, "async": True, "timeout": 30}]}]}}
