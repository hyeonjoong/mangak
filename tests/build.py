"""Turn a short script of a session into the records Claude Code writes."""

import json
from pathlib import Path


def records(steps: list, at: str = "2026-12-01T10:00:00.000Z") -> list[dict]:
    out, n = [], 0

    def add(kind: str, content, **more) -> dict:
        nonlocal n
        n += 1
        d = {"type": kind, "uuid": f"u{n}", "timestamp": at, "message": {"role": kind, "content": content}, **more}
        out.append(d)
        return d

    for what, *rest in steps:
        if what == "user":
            add("user", rest[0], origin={"kind": "human"})
        elif what == "agent":
            add("assistant", [{"type": "text", "text": rest[0]}])
        elif what in ("bash", "edit", "write"):
            name = {"bash": "Bash", "edit": "Edit", "write": "Write"}[what]
            key = "command" if what == "bash" else "file_path"
            ok = rest[1] if len(rest) > 1 else True
            call = f"t{n}"
            add("assistant", [{"type": "tool_use", "id": call, "name": name, "input": {key: rest[0]}}])
            add("user", [{"type": "tool_result", "tool_use_id": call, "is_error": not ok, "content": "done" if ok else "exit code 1"}], toolUseResult={})
        elif what == "ask":
            call = f"t{n}"
            add("assistant", [{"type": "tool_use", "id": call, "name": "AskUserQuestion", "input": {}}])
            add("user", [{"type": "tool_result", "tool_use_id": call, "content": "answered"}], toolUseResult={"answers": {rest[0]: rest[1]}})
        elif what == "todo":
            add("assistant", [{"type": "tool_use", "id": f"t{n}", "name": "TodoWrite", "input": {"todos": [{"content": t, "status": s} for t, s in rest[0]]}}])
        elif what == "summary":
            n += 1
            keep = [out[i]["uuid"] for i in (rest[1] if len(rest) > 1 else [])]
            meta = {"trigger": "auto", "preservedMessages": {"uuids": keep}}
            out.append({"type": "system", "subtype": "compact_boundary", "uuid": f"u{n}", "timestamp": at, "compactMetadata": meta})
            add("user", "This session is being continued from a previous conversation.\n" + rest[0], isCompactSummary=True)
        else:
            raise ValueError(what)
    return out


def write(path: Path, steps: list, **more) -> Path:
    path.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in records(steps, **more)), encoding="utf-8")
    return path
