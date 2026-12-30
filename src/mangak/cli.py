from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .check import check
from .remind import hook, settings
from .report import as_dict, render, render_total, total
from .transcript import InputError, read

HOME = Path.home() / ".claude" / "projects"


def find(name: str) -> Path:
    """A file, or the start of a session id."""
    p = Path(name).expanduser()
    if p.is_file():
        return p
    if p.is_dir():
        raise InputError(f"{name} is a folder. Give one session file, or use: mangak summary {name}")
    if len(name) >= 4 and all(c.isalnum() or c == "-" for c in name):
        hits = sorted(HOME.glob(f"*/{name}*.jsonl"))
        if len(hits) == 1:
            return hits[0]
        if hits:
            raise InputError(f"{len(hits)} sessions start with {name}. Give more of the id.")
    raise InputError(f"No session file {name}. Give the path of a .jsonl file or the start of a session id under {HOME}.")


def compacted(p: Path) -> bool:
    with p.open("rb") as f:
        return any(b"isCompactSummary" in line for line in f)


def files(names: list[str]) -> list[Path]:
    out: list[Path] = []
    for n in names or [str(HOME)]:
        p = Path(n).expanduser()
        if p.is_dir():
            out += sorted(x for x in p.rglob("*.jsonl") if "subagents" not in x.parts)
        else:
            out.append(find(n))
    return list(dict.fromkeys(out))


def run(a: argparse.Namespace) -> int:
    if a.do == "remind":
        if a.settings:
            print(json.dumps(settings(), indent=2, ensure_ascii=False))
            return 0
        if sys.stdin.isatty():
            raise InputError("remind is a hook and reads its input from Claude Code. See the lines for your settings with: mangak remind --settings")
        return hook()
    if a.do == "check":
        path = find(a.session)
        s = read(path)
        if not s.events and not s.compactions:
            raise InputError(f"{path.name} does not look like a Claude Code session file.")
        results = check(s)
        if a.which is not None:
            if not 1 <= a.which <= len(results):
                raise InputError(f"There is no compaction number {a.which}. This session has {len(results)}.")
            results = [results[a.which - 1]]
        if a.json:
            print(json.dumps({"session": path.stem, "unreadable_lines": s.unreadable, "compactions": [as_dict(r) for r in results]}, indent=2, ensure_ascii=False))
        else:
            print(render(results, path.name, a.markdown, a.all, s.unreadable))
        return 0
    sessions, bad = [], 0
    for p in files(a.sessions):
        try:
            if compacted(p):
                sessions.append(check(read(p)))
        except (OSError, InputError):
            bad += 1
    if bad:
        print(f"{bad} files could not be read.", file=sys.stderr)
    t = total([s for s in sessions if s])
    print(json.dumps(t, indent=2) if a.json else render_total(t, a.markdown))
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="mangak", description="Finds what a compaction summary left out of the conversation it replaced.")
    p.add_argument("--version", action="version", version=f"mangak {__version__}")
    sub = p.add_subparsers(dest="do", required=True)
    c = sub.add_parser("check", help="look at every compaction of one session")
    c.add_argument("session", help="a session file, or the start of a session id")
    c.add_argument("--which", type=int, help="only this compaction, counted from 1")
    c.add_argument("--all", action="store_true", help="list what was kept too")
    m = sub.add_parser("summary", help="count over many sessions, without showing any text")
    m.add_argument("sessions", nargs="*", help="files or folders (default: all sessions of Claude Code)")
    for x in (c, m):
        g = x.add_mutually_exclusive_group()
        g.add_argument("--json", action="store_true")
        g.add_argument("--markdown", action="store_true")
    r = sub.add_parser("remind", help="the hook that gives lost instructions back after a compaction")
    r.add_argument("--settings", action="store_true", help="print the lines for the settings file of Claude Code")
    try:
        return run(p.parse_args(argv))
    except InputError as e:
        print(f"mangak: {e}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0
