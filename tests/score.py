"""Score the labelled sessions. Run: python tests/score.py"""

import json
import tempfile
from collections import Counter
from pathlib import Path

from build import write

from mangak.check import check
from mangak.transcript import read


def score(name: str) -> tuple[int, int, list[str]]:
    right = total = 0
    wrong = []
    for case in json.loads(Path(__file__).with_name(name).read_text(encoding="utf-8")):
        with tempfile.TemporaryDirectory() as d:
            r = check(read(write(Path(d) / "s.jsonl", [*case["steps"], ["summary", case["summary"]], *case["after"]])))[0]
        got = {x.item.text: [x.item.kind, x.state] for x in r.rows}
        acted = {x.item.text: len(x.against) for x in r.rows if x.against}
        checks = [(t, want, got.pop(t, None)) for t, want in case["labels"].items()]
        checks += [(t, None, got.pop(t, None)) for t in case["absent"]]
        checks += [("against", case["against"], acted)]
        checks += [(t, "not labelled", v) for t, v in got.items()]
        for t, want, have in checks:
            total += 1
            right += want == have
            if want != have:
                wrong.append(f"{case['name']}: {t}: wanted {want}, got {have}")
    return right, total, wrong


def blind(name: str = "blind.json") -> Counter:
    """The compactions of a reviewer: (what is true, what mangak says) and how often."""
    c: Counter = Counter()
    for case in json.loads(Path(__file__).with_name(name).read_text(encoding="utf-8")):
        with tempfile.TemporaryDirectory() as d:
            steps = [*(["user", s] for s in case["said"]), ["summary", case["summary"]]]
            rows = check(read(write(Path(d) / "s.jsonl", steps)))[0].rows
        for part, truth in case["truth"].items():
            c[truth, next((r.state for r in rows if part in r.item.text), "not picked up")] += 1
    return c


if __name__ == "__main__":
    for name in ("labelled.json", "held_out.json"):
        a, b, w = score(name)
        print(f"{name}: {a} of {b}", *w, sep="\n  ")
    for name in ("blind.json", "second.json"):
        c = blind(name)
        right = c["lost", "missing"] + c["lost", "changed"]
        said = right + c["kept", "missing"] + c["kept", "changed"]
        print(f"{name}: {right} of {said} reported as not found or changed were lost, {right} of {sum(v for (t, _), v in c.items() if t == 'lost')} lost ones were reported")
