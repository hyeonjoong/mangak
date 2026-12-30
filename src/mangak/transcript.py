"""Read a Claude Code session file: what the person said, what the agent did, and every compaction."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .words import hide

NOT_TYPED = re.compile(r"\s*(?:<(?:command-|local-command|task-notification|system-reminder|bash-)|\[Request interrupted|Caveat: )")
REFUSED = re.compile(r"doesn't want to (?:proceed|take this action)|permission to use|requires approval|hook (?:error|denied|blocked)|was blocked", re.I)
MAX_LINE = 20_000_000


class InputError(Exception):
    """Something the person can fix. Shown without a traceback."""


@dataclass
class Event:
    line: int
    kind: str  # user, agent, choice, todo, command, edit
    text: str
    uuid: str = ""
    ok: bool | None = None  # commands and edits: True worked, False failed, None unknown or refused
    data: Any = None


@dataclass
class Compaction:
    line: int
    at: str
    trigger: str
    summary: str
    before: int  # number of events that came before it
    kept: set[str] = field(default_factory=set)  # records that stayed in the conversation word for word


@dataclass
class Session:
    events: list[Event] = field(default_factory=list)
    compactions: list[Compaction] = field(default_factory=list)
    unreadable: int = 0


def _text(content: Any) -> str:
    if isinstance(content, list):
        content = "\n".join(str(x.get("text", "")) for x in content if isinstance(x, dict) and x.get("type") == "text")
    return hide(content) if isinstance(content, str) else ""


def _dict(v: Any) -> dict:
    return v if isinstance(v, dict) else {}


def read(path: Path) -> Session:
    s = Session()
    calls: dict[str, Event] = {}
    tasks: dict[str, dict] = {}
    seen: set[str] = set()
    boundary: tuple[int, dict, int] | None = None
    try:
        f = path.open(encoding="utf-8", errors="replace")
    except OSError as e:
        raise InputError(f"Cannot open {path}: {e.strerror or type(e).__name__}") from None
    with f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                if len(line) > MAX_LINE:
                    raise ValueError
                d = json.loads(line)
                if not isinstance(d, dict):
                    raise ValueError
            except (ValueError, RecursionError):
                s.unreadable += 1  # often the last line of a session that is still being written
                continue
            uuid = str(d.get("uuid") or "")
            if d.get("isSidechain") or (uuid and uuid in seen):
                continue
            seen.add(uuid)
            if d.get("subtype") == "compact_boundary":
                boundary = (n, d, len(s.events))
            elif d.get("isCompactSummary"):
                _compaction(s, n, d, boundary)
                boundary = None
            elif d.get("isMeta"):
                continue
            elif d.get("type") == "user":
                _user(s, n, d, uuid, calls, tasks)
            elif d.get("type") == "assistant":
                _agent(s, n, d, uuid, calls, tasks)
            elif d.get("type") == "attachment" and _dict(d.get("attachment")).get("type") == "queued_command":
                a = d["attachment"]  # typed while the agent was working
                t = _text(a.get("prompt"))
                # Another session or agent can queue a message too. Only the person's own count.
                if a.get("commandMode", "prompt") == "prompt" and _dict(a.get("origin")).get("kind") in (None, "human") and t.strip() and not NOT_TYPED.match(t):
                    s.events.append(Event(n, "user", t, uuid))
    return s


def _compaction(s: Session, n: int, d: dict, boundary: tuple[int, dict, int] | None) -> None:
    line, b, before = boundary or (n, {}, len(s.events))
    meta = _dict(b.get("compactMetadata"))
    kept = _dict(meta.get("preservedMessages")).get("uuids")
    text = _text(_dict(d.get("message")).get("content"))
    # Notes the model wrote for itself before the summary do not stay in the conversation.
    text = re.sub(r"<analysis>.*?</analysis>", "", text, count=1, flags=re.S)
    s.compactions.append(
        Compaction(line, str(b.get("timestamp") or d.get("timestamp") or ""), str(meta.get("trigger") or "unknown"), text, before, {str(u) for u in kept} if isinstance(kept, list) else set())
    )


def _user(s: Session, n: int, d: dict, uuid: str, calls: dict[str, Event], tasks: dict[str, dict]) -> None:
    content = _dict(d.get("message")).get("content")
    results = [b for b in content if isinstance(b, dict) and b.get("type") == "tool_result"] if isinstance(content, list) else []
    for b in results:
        _result(s, n, b, d.get("toolUseResult"), uuid, calls, tasks)
    origin = _dict(d.get("origin")).get("kind")
    t = _text(content)
    if not results and origin in (None, "human") and t.strip() and not NOT_TYPED.match(t):
        s.events.append(Event(n, "user", t, uuid))


def _agent(s: Session, n: int, d: dict, uuid: str, calls: dict[str, Event], tasks: dict[str, dict]) -> None:
    content = _dict(d.get("message")).get("content")
    for b in content if isinstance(content, list) else []:
        if not isinstance(b, dict):
            continue
        if b.get("type") == "text" and str(b.get("text", "")).strip():
            s.events.append(Event(n, "agent", _text([b]), uuid))
        if b.get("type") != "tool_use":
            continue
        name, i, e = b.get("name"), _dict(b.get("input")), None
        if name == "Bash":
            e = Event(n, "command", hide(str(i.get("command", ""))), uuid)
        elif name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
            e = Event(n, "edit", str(i.get("file_path") or i.get("notebook_path") or ""), uuid)
        elif name == "AskUserQuestion":
            e = Event(n, "choice", "", uuid)
        elif name == "TaskCreate":
            e = Event(n, "task", hide(str(i.get("subject", ""))), uuid)
        elif name == "TodoWrite" and isinstance(i.get("todos"), list):
            s.events.append(Event(n, "todo", "", uuid, data=[(hide(str(t.get("content", ""))), str(t.get("status", ""))) for t in i["todos"] if isinstance(t, dict)]))
        elif name == "TaskUpdate" and str(i.get("taskId")) in tasks:
            t = tasks[str(i["taskId"])]
            t["status"] = str(i.get("status") or t["status"])
            _todo(s, n, uuid, tasks)
        if e:
            calls[str(b.get("id"))] = e
            if e.kind in ("command", "edit"):
                s.events.append(e)


def _todo(s: Session, n: int, uuid: str, tasks: dict[str, dict]) -> None:
    s.events.append(Event(n, "todo", "", uuid, data=[(t["subject"], t["status"]) for t in tasks.values() if t["status"] != "deleted"]))


def _result(s: Session, n: int, b: dict, extra: Any, uuid: str, calls: dict[str, Event], tasks: dict[str, dict]) -> None:
    e = calls.get(str(b.get("tool_use_id")))
    if e is None:
        return
    out = _text(b.get("content"))
    e.ok = not b.get("is_error")
    if b.get("is_error") and REFUSED.search(out[:400]):
        e.ok = None
    answers = _dict(_dict(extra).get("answers"))
    if e.kind == "choice":
        for q, a in answers.items():
            a = ", ".join(map(str, a)) if isinstance(a, list) else str(a or "")
            if a.strip():
                s.events.append(Event(n, "choice", hide(a), uuid, data=hide(str(q))))
    if e.kind == "task" and (m := re.search(r"#(\w+)", out[:200])):
        tasks[m[1]] = {"subject": e.text, "status": "pending"}
        _todo(s, n, uuid, tasks)
