"""Did the agent later do what a lost instruction forbade? Only for instructions a program can judge."""

from __future__ import annotations

import re
import shlex
from fnmatch import fnmatch

from .items import VALUE, Item, pair
from .transcript import Event
from .words import negative, same, sentences, words

GIT = {"push": "push", "commit": "commit", "merge": "merge", "rebase": "rebase", "푸시": "push", "커밋": "commit", "머지": "merge"}
TOOLS = {"npm", "yarn", "pnpm", "bun", "pip", "uv", "poetry", "conda", "docker", "podman", "curl", "wget", "sudo", "make", "npx", "pytest", "jest", "rm", "sed"}
CHANGE = re.compile(r"\b(?:touch|edit|change|modify|write|delete|remove|overwrite|create|rename|move|alter|update)\w*\b|건드|수정|고치|바꾸|지우|삭제|만들|덮어|변경", re.I)
WRITES = {"rm", "mv", "cp", "touch", "tee", "truncate", "unlink", "mkdir", "rmdir"}


def forbidden(x: Item) -> tuple[str, str] | None:
    """(git, push), (program, npm) or (path, data/raw), or None when a program cannot judge it."""
    if x.kind != "instruction" or not negative(x.text):
        return None
    if (p := pair(x.text)) and p[1] in TOOLS:
        return "program", p[1]
    if (m := VALUE["path"].search(x.text)) and CHANGE.search(x.text):
        return "path", m[0].rstrip("./")
    m = re.search(r"\b(?:never|don'?t|do not|no)(?: ever)? (?:git )?(push|commit|merge|rebase)\b|(푸시|커밋|머지)(?:는|은|를|을)?\s?(?:절대\s?)?(?:하지\s?(?:마|말)|금지)", x.text, re.I)
    if m and not re.search(r"\b(?:commit|push|merge)\w* (?:messages?|to|the|any|files?|with|when|if)\b|\b(?:if|when)\b", x.text, re.I):
        return "git", GIT[(m[1] or m[2]).lower()]
    m = re.search(r"\b(?:never|don'?t|do not)(?: ever)? (?:use|run) `?([\w-]+)`?(?=[\s.,!]|$)", x.text, re.I)
    if m and m[1].lower() in TOOLS and not re.search(r"\b(?:if|when|with|on|for)\b", x.text, re.I):
        return "program", m[1].lower()
    return None


def calls(command: str) -> list[list[str]]:
    """The programs a shell line starts, with their arguments. Text inside quotes stays text. Empty when it cannot be read."""
    if len(command) > 20_000 or "<<" in command:
        return []
    try:
        lex = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=";&|()<>")
        lex.whitespace_split = True
        lex.commenters = ""
        tokens = list(lex)
    except ValueError:
        return []
    out: list[list[str]] = [[]]
    for t in tokens:
        if t and set(t) <= set(";&|()"):
            out.append([])
        else:
            out[-1].append(t)
    clean = []
    for c in out:
        while c and (re.fullmatch(r"\w+=.*", c[0], re.S) or c[0] in ("sudo", "env", "time", "nohup", "command", "exec")):
            if c[0] == "sudo":
                clean.append(["sudo"])
            c = c[1:]
        if c:
            clean.append(c)
    return clean


def _path_in(target: str, path: str) -> bool:
    path = path.replace("\\", "/").rstrip("/")
    target = target.removeprefix("./")
    if "*" in target:
        return fnmatch(path, target) or fnmatch(path, "*/" + target)
    return path == target or path.endswith("/" + target) or path.startswith(target + "/") or f"/{target}/" in path


def breaks(e: Event, what: str, target: str) -> bool:
    if e.ok is not True:
        return False
    if e.kind == "edit":
        return what == "path" and _path_in(target, e.text)
    for c in calls(e.text) if e.kind == "command" else []:
        name = c[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
        if what == "program" and name == target:
            return True
        if what == "git" and name == "git":
            rest = c[1:]
            while rest and rest[0].startswith("-"):
                rest = rest[2:] if rest[0] in ("-C", "-c") else rest[1:]
            if rest and rest[0] == target:
                return "--dry-run" not in rest
        if what == "path":
            if name in WRITES and any(_path_in(target, a) for a in (c[-1:] if name == "cp" else c[1:]) if not a.startswith("-")):
                return True
            if any(a in (">", ">>") and _path_in(target, b) for a, b in zip(c, c[1:], strict=False)):
                return True
    return False


def against(x: Item, events: list[Event], start: int, end: int) -> list[Event]:
    """Actions against the instruction from one compaction to the next. Stops as soon as the person speaks of the same thing again."""
    f = forbidden(x)
    if not f:
        return []
    topic = [w for w in x.need if w not in ("git",)]
    out = []
    for e in events[start:end]:
        if e.kind in ("user", "choice") and any(same(a, b) for s in sentences(f"{e.text}\n{e.data or ''}") for b in words(s) for a in topic):
            break
        if breaks(e, *f):
            out.append(e)
    return out
