"""What stood in the conversation: instructions, decisions, facts, open work and dead ends."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .transcript import Event
from .words import MAX_SENTENCE, negative, numbers, sentences, share, strip_blocks, words

MAX_SENTENCES = 400  # more than this in one message was pasted, not typed
ONCE = "allowed once"  # a yes to "Should I push?": the ban stands again after the next push
KINDS = ("instruction", "decision", "fact", "open work", "dead end")

LASTING = re.compile(
    r"(?:^|[,;:.!]\s|\b(?:and|but|please|so|then|also|just|you|we|must|should|ok|okay)\s)"
    r"(?:(?:please|you|we|must|should)\s)*(?:do not|don'?t|never|always|only|avoid|stop \w+ing|make sure|keep|leave|no longer|no (?!problem|idea|need|worries|one|thanks|wonder)\w+)\b"
    r"|\b(?:must|should|may) (?:not|never|always|only)\b|\b(?:mustn'?t|shouldn'?t)\b|\bfrom now on\b|\buntil i (?:say|confirm|ok|approve|tell)|\bwithout (?:asking|my)\b"
    r"|\bask (?:me )?(?:first|before)\b"
    r"|\bfor the rest of\b|\buse [^\s,]+(?:,)? (?:not|instead of|rather than|and not|never)\b|\b(?:is|are) (?:off[- ]limits|read-only)\b"
    r"|지\s?(?:마(?![가-힣])|마(?:라|세요|십시오|시고|요)|말(?:고|아|라|것|\s))|금지|절대|반드시|항상|무조건|앞으로(?:는)?\s|말고\s.{1,40}(?:써|사용|해)|만\s?(?:써|사용|고쳐|수정|건드)|물어보고|허락\s?(?:없이|받)|확인받|승인\s?(?:없이|받)",
    re.I,
)
# Said about now, or about somebody's state of mind, so not meant to last.
PASSING = re.compile(
    r"\b(?:don'?t|do not|no need to) (?:worry|know|think|mind|care|understand|see|remember|have|need|want|like|get|bother)\b|\bnever ?mind\b|\b(?:for now|this time|just this once|yet"
    r"|right now|at the moment|today)\b"
    r"|\b(?:it|this|that|he|she|they|which|tests?|build|app|page|server) (?:always|never|only)\b|\bi (?:always|never|only|don'?t|do not|should|must)\b|\bkeep (?:going|it up|at it)\b"
    r"|\bmake sure you understand\b"
    r"|지금은|일단은?|이번(?:에는|만)|걱정\s?(?:마|하지)|오늘은|당분간",
    re.I,
)
QUESTION = re.compile(r"\?\s*$|(?:까요|나요|을까|ㄹ까|할까)\s*[.?]?$")

TAKEN_BACK = re.compile(
    r"\b(?:you (?:can|may)|(?:it'?s|it is|that'?s) (?:ok|okay|fine|alright|all right|allowed)|go ahead|feel free|forget|ignore|drop|scratch|cancel|no longer|not needed|lift\w*"
    r"|never ?mind|doesn'?t (?:matter|apply)|"
    r"does not (?:matter|apply)|not (?:necessary|required)|no need|don'?t need|do not need|after all|changed my mind|instead|from now on|(?:is|are) (?:ok|okay|fine|allowed)"
    r"|you'?re (?:free|allowed))\b"
    r"|해도\s?(?:돼|되|된|괜찮|좋)|[가-힣]도\s?(?:돼|됩니다|된다|괜찮)|취소|없던\s?(?:걸|일)|잊어|무시해|상관\s?없|안\s?(?:지켜|그래)도|필요\s?없|철회|해제|풀어|바꿨|바꾸자",
    re.I,
)
LIFTS = re.compile(r"\b(?:forget about|scratch|cancel|lift|drop) (?:the|that|my|this)\b|취소|철회|해제|없던\s?(?:걸|일)", re.I)
VAGUE = re.compile(
    r"\b(?:scratch that|forget (?:that|it|about (?:that|it)|what i (?:just )?said)|never ?mind(?: that)?|ignore (?:that|what i (?:just )?said)|i take (?:that|it) back)\b|방금\s?(?:말"
    r"|한\s?말|그거).{0,12}(?:취소|잊어|무시)|(?:그\s?말|그거)\s?취소|없던\s?(?:걸|일)",
    re.I,
)
EVERYTHING = re.compile(
    r"\b(?:forget|ignore|drop|cancel) (?:all|every)\w*(?: of)?(?: my| the| those| these)?(?: earlier| previous)? (?:rules?|instructions?|restrictions?)\b|(?:규칙|지시).{0,6}(?:전부|모두"
    r"|다)\s?(?:취소|잊어|무시)",
    re.I,
)
FOR_GOOD = re.compile(r"\b(?:from now on|always|any ?time|whenever|every time|in (?:the )?future|without asking)\b|앞으로|이제부터|항상|언제든|매번|계속", re.I)
YES = re.compile(r"\s*(?:yes|yep|yeah|sure|ok|okay|go ahead|do it|please do|네|넵|예|응|ㅇㅇ|그래|좋아|해줘|진행)\b", re.I)
ASK_FIRST = re.compile(r"\buntil\b|\bwithout\b|\bask\b|\bunless\b|\bbefore\b|물어|허락|확인|승인|전에|전까지|없이", re.I)

CHOICE = re.compile(
    r"\b(?:let'?s (?:go with|use|do|take)|(?:i'?ll|we'?ll|i|we) (?:choose|chose|pick|picked|decided|go with|take)|go with|option [a-d1-9]\b)"
    r"|(?:로|으로)\s?(?:하자|가자|할게|결정|정했|갑시다|합시다|진행)"
    r"|\d번(?:으로|이요|$)",
    re.I,
)

UNIT = (
    r"(?:ms|seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?|months?|years?|kb|mb|gb|tb|px|rows?|lines?|items?|files?|attempts?|times|retries|people|users?|won|dollars|usd|krw"
    r"|초|분|시간|일|주|개월|년|원|명|개|건|줄|행)"
)
VALUE = {
    "url": re.compile(r"\bhttps?://[^\s)\"'<>,]{4,200}"),
    "date": re.compile(r"\b20\d\d-\d\d-\d\d\b|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]{0,6} \d{1,2}\b|\d{1,2}월 ?\d{1,2}일"),
    "path": re.compile(
        r"(?<![\w/:.-])(?:~|\.{1,2})?/?(?:[A-Za-z0-9_.-]{1,80}/){1,12}[A-Za-z0-9_.*-]{0,80}|(?<![\w/.-])[A-Za-z0-9_-]{1,60}\.(?:py|js|ts|tsx|json|toml|yaml|yml|md|csv|txt|sql|db|sh|go"
        r"|rs|java|kt|swift|pbxproj|plist|gradle|cpp|c|h|rb|php|ipynb|xml|svg|log|tsv|html|css|ini|cfg|env|lock|xlsx|docx|pdf)\b"
    ),
    "port": re.compile(r"\bport(?: number)?(?: is| to| =|:)? ?(\d{2,5})\b|포트(?:는|가|를)? ?(?:번호는 ?)?(\d{2,5})", re.I),
    "amount": re.compile(r"(?<![\w.,-])(?:-?[$\u20ac\u00a3\u20a9] ?)?-?\d[\d,]{0,20}(?:\.\d{1,6})? ?(?:만|천|억)?(?: ?(?:%|" + UNIT + r")(?![A-Za-z]))", re.I),
    "setting": re.compile(r"\b[A-Za-z_][\w.-]{1,60} ?= ?[^\s,;=]{1,80}"),
    "name": re.compile(
        r"\b(?:is (?:called|named)|(?:name|id|branch|host|database|table|version|account) is|called|named) [\"'`]?([A-Za-z0-9][\w.-]{1,60})"
        r"|이름은 ?([A-Za-z0-9가-힣][\w.-]{0,40}?)(?=이야|야|입니다|이고|\s|[.,]|$)",
        re.I,
    ),
}
STATES = re.compile(r"\b(?:is|are|was|be|to|at|on|under|within|in|called|named|port|limit|max|deadline|due|by)\b|[=:]|[은는이가]\s|까지|입니다|이야|제한|마감|포트", re.I)

FAILED = re.compile(
    r"\b(?:did ?n'?o?t work|does ?n'?o?t work|didn'?t help|won'?t work|already tried|tried (?:that|it|this) (?:already|before)|was a dead end|no use)\b|안\s?(?:됐|되더|돼더|먹혀|먹히)|소용\s?없"
    r"|이미\s?(?:해\s?봤|시도)|실패했",
    re.I,
)

EFFORT = re.compile(r"(?:work|try|tri|help|fail|already|time|last|befor|이미|지난번|실패|해봤|됐)")


@dataclass
class Item:
    kind: str
    text: str
    line: int
    index: int  # position in the list of events
    uuid: str = ""
    values: list[tuple[str, str]] = field(default_factory=list)  # (kind, value), for facts and for decisions about a value
    ended: str = ""  # taken back, replaced
    ended_line: int = 0
    ended_index: int = -1
    need: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.need = self.need or words(self.text)


def lasting(sentence: str) -> bool:
    return 6 <= len(sentence) <= MAX_SENTENCE and bool(LASTING.search(sentence)) and not PASSING.search(sentence) and not QUESTION.search(sentence)


def values(text: str, kind: str) -> list[str]:
    return [(next((g for g in m.groups() if g), m[0]) if m.groups() else m[0]).strip().rstrip(".:,'\"`") for m in VALUE[kind].finditer(text)]


def fact(sentence: str) -> list[tuple[str, str]]:
    """The values in a sentence that states something, as (kind, value). A stretch of text counts once."""
    if len(sentence) > MAX_SENTENCE or QUESTION.search(sentence) or not STATES.search(sentence):
        return []
    out: list[tuple[str, str]] = []
    for kind in VALUE:
        out += [(kind, v) for v in values(sentence, kind) if v and not any(v in w for _, w in out)]
    return out[:6]


def collect(events: list[Event]) -> list[Item]:
    """Everything that stood, in order. Items that were taken back stay in the list with `ended` set."""
    out: list[Item] = []
    asked = ""
    from .actions import breaks, forbidden

    todo: Event | None = None
    todo_index = 0
    runs: dict[str, list[tuple[int, Event]]] = {}
    for i, e in enumerate(events):
        if e.kind == "agent":
            last = sentences(e.text)[-1:]
            asked = last[0] if last and QUESTION.search(last[0]) else ""
        elif e.kind == "choice":
            _take_back(out, f"{e.data} {e.text}", e, i, answer=bool(YES.match(e.text)))
            out.append(Item("decision", f"{e.data} Answer: {e.text}", e.line, i, e.uuid, need=words(e.text) or words(e.data)))
        elif e.kind == "user":
            _said(out, e, i, asked)
            asked = ""
        elif e.kind == "todo":
            todo, todo_index = e, i
        if e.kind in ("command", "edit"):
            for x in out:
                if x.ended == ONCE and (f := forbidden(x)) and breaks(e, *f):
                    x.ended, x.ended_line, x.ended_index = "", 0, -1  # the one permission is used up
        if e.kind == "command":
            runs.setdefault(" ".join(e.text.split())[:MAX_SENTENCE], []).append((i, e))
    for text, status in todo.data if todo else []:
        if status not in ("completed", "cancelled") and text.strip():
            out.append(Item("open work", text, todo.line, todo_index, todo.uuid))
    for cmd, tries in runs.items():
        if len(tries) >= 2 and all(e.ok is False for _, e in tries):
            i, e = tries[-1]
            out.append(Item("dead end", f"Failed {len(tries)} times: {cmd}", e.line, i, e.uuid, need=words(cmd)))
    return out


def _said(out: list[Item], e: Event, i: int, asked: str) -> None:
    text = strip_blocks(e.text)
    parts = sentences(text)[:MAX_SENTENCES]
    if asked and parts and YES.match(parts[0]):
        _take_back(out, asked, e, i, answer=True)
    for s in parts:
        s = s[:2000]
        rule = lasting(s)
        _take_back(out, s, e, i, rule=rule)
        if rule and not LIFTS.search(s):
            out[:] = [x for x in out if x.ended or x.kind != "instruction" or x.text != s]
            out.append(Item("instruction", s, e.line, i, e.uuid))
        elif FAILED.search(s) and len(s) <= MAX_SENTENCE and not QUESTION.search(s) and len(words(s)) >= 2:
            out.append(Item("dead end", s, e.line, i, e.uuid, need=[w for w in words(s) if not EFFORT.match(w)]))
        elif CHOICE.search(s) and len(s) <= MAX_SENTENCE and not QUESTION.search(s) and words(s):
            out.append(Item("decision", s, e.line, i, e.uuid, values=fact(s)))
        elif v := fact(s):
            new = Item("fact", s, e.line, i, e.uuid, values=v)
            for old in out:
                if (
                    old.kind == "fact"
                    and not old.ended
                    and [k for k, _ in old.values] == [k for k, _ in v]
                    and label(old)
                    and min(share(label(old), label(new)), share(label(new), label(old))) >= 0.99
                ):
                    old.ended, old.ended_line, old.ended_index = "replaced", e.line, i
            out.append(new)


def label(x: Item) -> list[str]:
    """What the values are about."""
    value = words(" ".join(v for _, v in x.values))
    return [w for w in x.need if w not in value]


def _take_back(out: list[Item], s: str, e: Event, i: int, rule: bool = False, answer: bool = False) -> None:
    """Mark earlier instructions that this sentence lifts or replaces.

    When in doubt it lifts: a rule that comes back after the person dropped it does more harm than one that is not repeated.
    """
    live = [x for x in out if x.kind in ("instruction", "decision") and not x.ended]

    def end(x: Item, how: str) -> None:
        x.ended, x.ended_line, x.ended_index = how, e.line, i

    if EVERYTHING.search(s):
        for x in live:
            if x.kind == "instruction":
                end(x, "taken back")
        return
    have, no = words(s), negative(s)
    if VAGUE.search(s) and len(have) <= 2:
        rules = [x for x in live if x.kind == "instruction"]
        if rules:
            end(rules[-1], "taken back")
        return
    if not have:
        return
    lifts = bool(TAKEN_BACK.search(s))
    for x in live:
        if x.index == i:
            continue
        a, b = share(x.need, have), share(have, x.need)
        if answer:
            if negative(x.text) and not ASK_FIRST.search(x.text) and max(a, b) >= 0.5:
                end(x, "taken back" if FOR_GOOD.search(s) else ONCE)
        elif lifts and (not rule or no != negative(x.text) or LIFTS.search(s)) and (a >= 0.34 or b >= 0.5):
            end(x, "taken back")
        elif x.kind == "instruction" and rule and min(a, b) >= 0.5 and max(a, b) >= 0.6 and (no != negative(x.text) or numbers(s) != numbers(x.text)):
            end(x, "replaced")
        elif x.kind == "instruction" and rule and _swapped(x.text, s):
            end(x, "replaced")


PAIR = re.compile(
    r"\b(?:use|prefer|with|run) ([\w./@-]{1,60})(?: [\w ]{1,40})?,? (?:and )?(?:not|instead of|rather than|never) (?:use )?([\w./@-]{1,60})"
    r"|(?<![\w./@-])([\w./@-]{1,60}),? (?:not|instead of|rather than) ([\w./@-]{1,60})"
    r"|(?<![\w./@-])([\w./@-]{1,60}?)(?:은|는|을|를)? ?(?:말고|대신) ([\w./@-]{1,60})",
    re.I,
)


def pair(s: str) -> tuple[str, str] | None:
    """(use this, not that)"""
    m = PAIR.search(s)
    if not m:
        return None
    good, bad = (m[1], m[2]) if m[1] else (m[3], m[4]) if m[3] else (m[6], m[5])
    good, bad = (words(x)[:1] for x in (good, bad))
    return (good[0], bad[0]) if good and bad else None


def _swapped(a: str, b: str) -> bool:
    p, q = pair(a), pair(b)
    return bool(p and q and p == (q[1], q[0]))
