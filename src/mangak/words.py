"""Words, numbers and negations, in English and Korean. Everything here works on one short stretch of text."""

from __future__ import annotations

import re

MAX_SENTENCE = 400

STOP = set(
    "a an the this that these those it its is are was were be been to of in on at for from by with as and or but so if then than i you we they he she my "
    "your our their me us them please do does did done can could will would should must may might have has had not no never always only just now all any "
    "every each there here when until before after without don't dont doesn't didn't won't can't cannot isn't aren't shouldn't mustn't let's ok okay yes "
    "also too very again still going go get use using used make sure keep avoid stop instead rather anything everything something leave alone untouched ahead fine free allowed say said tell "
    "told ask asked "
    "asking first session rest user myself "
    "이 그 저 것 거 수 좀 더 다 꼭 절대 항상 반드시 앞으로 앞으로는 이제 그냥 말고 대신 마 마세요 말아 말아줘 말 하자 가자 할게 합시다 것 "
    "하지 않 안 못 해 해줘 하고 하면 할 때 때는 써 써줘 쓰지 사용 사용해 사용하지 돼 된다 "
    "됩니다 내 내가 제가 테니 테니까".split()
)
PARTICLE = re.compile(r"(?:에서는|에서|으로는|으로|에게|까지|부터|이나|이라|이고|에는|은|는|이|가|을|를|에|의|로|와|과|도|만|야|요)$")
WORD = re.compile(r"[A-Za-z][A-Za-z0-9'+#]*(?:[._/-][A-Za-z0-9_+#]+)*|(?<![A-Za-z0-9_.~/-])[~./]{0,6}[A-Za-z0-9_.-]{1,80}(?:/[A-Za-z0-9_.*-]{1,80}){1,12}/?|[가-힣]+|\d[\d,.:-]*")
NEGATION = re.compile(
    r"\b(?:not|never|no|don'?t|doesn'?t|mustn'?t|shouldn'?t|won'?t|can'?t|cannot|avoid\w*|without|stop|forbid\w*|forbade|prohibit\w*|refrain\w*|read-only|off[- ]limits|untouched"
    r"|unchanged|remains?|as (?:it )?is|"
    r"instead of|rather than|leave|excluding|except|ban\w*|disallow\w*)\b|지\s?(?:마|말|않|못)|말고|말\s?것|금지|안\s?(?:돼|되|됨|된)|못\s?하|없이|제외|대신|읽기\s?전용|그대로\s?(?:둬|두|둘|유지)",
    re.I,
)

NUMBER = re.compile(r"(?<![\w.,])(-\s?)?([$\u20ac\u00a3\u20a9]\s?)?(-)?(\d[\d,]*(?:\.\d+)?)[ ]?(만|천|억|%|[kKmM](?![A-Za-z]))?")
SCALE = {"천": 1_000, "만": 10_000, "억": 100_000_000, "k": 1_000, "m": 1_000_000}


def numbers(s: str) -> list[str]:
    """Amounts in one common form: 1,000 and 1000 are equal, 3만 is 30000, 12% is not 12, -$1,200 stays negative."""
    out: list[str] = []
    end, scale = -1, 0
    for m in NUMBER.finditer(s):
        raw = m[4].rstrip(",")
        if "," in raw and not re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", raw):
            out += [f"{float(p):g}" if float(p) < 1e6 else p for p in raw.split(",") if re.fullmatch(r"\d+(?:\.\d+)?", p)]
            continue
        if len(raw) > 18:
            out.append(raw)
            continue
        unit = (m[5] or "").lower()
        value = float(raw.replace(",", "")) * SCALE.get(unit, 1)
        # 3만 5천 is one number, and so is 1억 2000만.
        if unit in ("만", "천", "") and scale > SCALE.get(unit, 1) and s[end : m.start()].strip() == "" and end > 0 and out:
            out[-1] = _plain(float(out[-1]) + value)
        else:
            sign = "-" if m[1] or m[3] else ""
            out.append(sign + (m[2] or "").strip() + _plain(value) + ("%" if unit == "%" else ""))
        end, scale = m.end(), SCALE.get(unit, 0) if unit in ("만", "억", "천") else 0
    return out


def _plain(v: float) -> str:
    return str(int(v)) if v == int(v) else repr(v)


def _stem(w: str) -> str:
    w = w.lower().strip(".'-/")
    if re.match(r"[가-힣]", w):
        short = PARTICLE.sub("", w)
        return short if len(short) >= 1 else w
    if re.fullmatch(r"[a-z']+", w):
        w = re.sub(r"'s$", "", w)
        for end, new in (("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
            if w.endswith(end) and len(w) - len(end) >= 3 and not w.endswith("ss"):
                w = w[: -len(end)] + new
                break
        w = w.rstrip("e")
        if len(w) > 3 and w[-1] == w[-2]:
            w = w[:-1]
    return w


def words(s: str) -> list[str]:
    """Words that carry the meaning, in order, without endings. Numbers are left to numbers()."""
    out = []
    for m in WORD.finditer(s):
        w = m[0]
        if w.lower().strip("'") in STOP or re.fullmatch(r"[\d,.:-]+", w):
            continue
        t = _stem(w)
        if t and t not in STOP and (len(t) > 1 or re.match(r"[가-힣]", t)):
            out.append(t)
    return out


def same(a: str, b: str) -> bool:
    """One word in two forms. Korean verbs change their endings, so two shared first syllables count."""
    if a == b:
        return True
    if re.match(r"[가-힣]", a) and re.match(r"[가-힣]", b):
        return len(a) >= 2 and len(b) >= 2 and a[:2] == b[:2]
    if "/" in a or "/" in b:
        return a.rstrip("/").endswith("/" + b) or b.rstrip("/").endswith("/" + a)
    return len(a) >= 5 and len(b) >= 5 and (a.startswith(b) or b.startswith(a))


def share(want: list[str], have: list[str]) -> float:
    """Which share of the wanted words is there."""
    want = list(dict.fromkeys(want))
    return sum(any(same(w, h) for h in have) for w in want) / len(want) if want else 0.0


def negative(s: str) -> bool:
    return bool(NEGATION.search(s))


MAIL = re.compile(r"(?:From|Subject|보낸 ?사람|제목): ?\S", re.I)


def strip_blocks(text: str) -> str:
    """Leave out code blocks, tagged blocks, quotes, tables, logs and mails: the person did not say those."""
    out, fence, tag = [], False, ""
    text = text.replace("<pasted_content", "\n<pasted_content").replace("</pasted_content>", "</pasted_content>\n")
    closed = set(re.findall(r"</([A-Za-z][\w-]{0,40})", text))
    for line in text.split("\n"):
        s = line.strip()
        if tag:
            if f"</{tag}" in s:
                tag = ""
            continue
        if s.startswith(("```", "~~~")):
            fence = not fence
            continue
        if not fence and MAIL.match(s):
            break  # the rest is a mail that was pasted
        m = re.match(r"<([A-Za-z][\w-]{0,40})[^<>]{0,200}>", s)
        if m and not fence:
            if f"</{m[1]}" not in s:
                tag = m[1] if m[1] in closed else ""
            continue
        if not fence and not re.match(r"(?:>|\||\$ |at |File |Traceback)", s):
            out.append(line)
    return "\n".join(out)


def sentences(text: str) -> list[str]:
    out = []
    for line in text.split("\n"):
        for s in re.split(r"(?<=[.!?])[ \t]+", line.strip()):
            s = re.sub(r"^(?:[-*+]|\d{1,3}[.)])[ \t]+", "", s).strip()
            if s:
                out.append(s)
    return out


SECRET = re.compile(
    r"\b(?:sk|pk|gh[pousr]|xox[abprs]|hf|AKIA|AIza|glpat|github_pat)[-_A-Za-z0-9]{12,}"
    r"|\beyJ[A-Za-z0-9_-]{10,}(?:\.[A-Za-z0-9_-]+)*"
    r"|(?i:(?<![A-Za-z0-9])(?:password|passwd|secret|token|api[_-]?key|access[_-]?key|비밀번호|암호)[\"']?(?:[ ]?[=:][ ]?|[ ]is[ ]|(?:는|은)[ ]|(?<=password)[ ])[\"']?)"
    r"(?=[^\s,;]{0,60}\d)[^\s,;\"']{6,}"
    r"|(?i:(?<![A-Za-z0-9])(?:password|passwd|secret|token|api[_-]?key|access[_-]?key)[\"']?[ ]?[=:][ ]?[\"']?)[^\s,;\"']{6,}"
    r"|(?i:\bbearer[ ])[A-Za-z0-9._~+/=-]{12,}"
    r"|(?<=://)[^\s:/@]{1,80}:[^\s/@]{1,200}(?=@)"
    r"|-----BEGIN [A-Z ]{0,40}PRIVATE KEY-----[A-Za-z0-9+/=\s]{0,10000}(?:-----END [A-Z ]{0,40}PRIVATE KEY-----)?"
)


def hide(s: str) -> str:
    return SECRET.sub("(secret hidden)", s)
