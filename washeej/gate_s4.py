"""Program Stage 4 Part G: stricter evidence-gate rules (docs/program/17_Stage4_Protocol.md section 4, Part G).

Used by washeej/gate.py only when WASHEEJ_AGENT_S4 contains G. These rules only ADD failures: every start-commit rule
in gate.py still runs unchanged, so nothing the start gate blocked can pass (test T2). No AI; deterministic text rules.

 G1 direction   a percentage stated as a rise or a fall is read with the nearest direction word in its own clause
                (back to the sentence start, ';', a contrast word such as "while"/«بينما», or the previous percentage),
                not only the 30 characters before it, or else the one word right after it ("a 60% fall"); the cited
                value must have the same sign
 G2 measure     the measure named for a percentage (the nearest measure word before it, or the measure after it in
                "X% in Y") must be the measure of the cited value it matches; numbers whose value has no fixed measure,
                or named with a measure that has none (cash flow, transfers, sector), are not judged

Revised once on dev data (14 Dec 2026, before any held-out data exists), after reading the weekly dev templates and the
step 1 model drafts it blocked: the word after a number counts only right after it; G2 takes the nearest measure, reads
"X% in Y", abstains on measures with no fixed value, groups only measure words directly next to each other; «حيث»,
«مما», "where" and "which" start a clause; a few Arabic measure words; negation three words back.
 G3 near-repeat no statement repeats another after normalising digits, punctuation, word order and a few filler words
 G4 verdict     the relationship, activity or business may not be described as improving, recovering or stable when
                the verdict is deterioration or contraction, nor as deteriorating when it is seasonal

Every message starts with its rule tag ("G1 direction: ...") so eval/ can count them per rule.
"""
from __future__ import annotations

import re

from washeej.gate import _PCT, _matches, normalise_digits

_TASHKEEL = re.compile("[ً-ْـ]")       # Arabic short vowels, shadda, sukun and tatweel
_BOUNDARY = re.compile(r"(?<!\d)\.(?!\d)|[;!?؛؟\n]|\s/\s|\b(?:but|while|whereas|however|although|though|yet|where|which)\b"
                       r"|بينما|ولكن|لكن|في حين|فيما|غير أن|حيث|مما", re.I)
_WORD = re.compile(r"[A-Za-z][A-Za-z'-]*|[ء-غف-يٱ-ۓ]+")   # Arabic letters only, no punctuation

_UP_EN = re.compile(r"\b(?:rose|rise[sn]?|rising|increas(?:e|ed|es|ing)|grew|grow(?:s|n|th|ing)?|higher|gain(?:ed|s)?|"
                    r"climb(?:ed|s|ing)?|jump(?:ed|s)?|up(?=\s+(?:by\s+)?-?\d))\b", re.I)
_DOWN_EN = re.compile(r"\b(?:fell|fall(?:s|en|ing)?|drop(?:ped|s|ping)?|declin(?:e|ed|es|ing)|decreas(?:e|ed|es|ing)|lower|"
                      r"shr(?:ank|unk|ink|inks|inking)|reduc(?:ed|tion|ing)|plung(?:e|ed|es|ing)|slump(?:ed|s)?|"
                      r"down(?=\s+(?:by\s+)?-?\d))\b", re.I)
_UP_AR = frozenset("ارتفع ارتفعت يرتفع ترتفع ارتفاع ارتفاعا زاد زادت يزيد تزيد زيادة ازداد ازدادت يزداد تزداد ازدياد نما نمت "
                   "ينمو تنمو نمو صعد صعدت صعود تضاعف تضاعفت".split())
_DOWN_AR = frozenset("انخفض انخفضت ينخفض تنخفض انخفاض انخفاضا تراجع تراجعت يتراجع تتراجع تراجعا هبط هبطت يهبط تهبط هبوط "
                     "نقص نقصت ينقص تنقص تقلص تقلصت يتقلص تتقلص تقلصا تدنى تدنت انكمش انكمشت انكماش".split())
_NEG_EN = re.compile(r"(?:\b(?:not|no|never|without)|n't)\s+(?:\w+\s+)?$", re.I)
_NEG_AR = frozenset("لم لا ليس ليست لن غير دون بدون".split())

# G2: evidence values with a fixed measure, and the words that name that measure. Values not listed here (for example
# change_vs_own_level_pct, whose measure is given separately) are not judged.
_FAMILIES = {
    "payroll": (("payroll_change_pct", "payroll_headcount_change_pct"),
                r"\bpayroll|\bsalar(?:y|ies)\b|\bwages?\b|\bheadcount\b|\bemployees?\b|\bstaff\b", ("رواتب", "راتب", "موظف", "أجور")),
    "pos": (("pos_change_pct",), r"\bpos\b|point[- ]of[- ]sale|in-store|\bterminals?\b", ("نقاط البيع", "نقطة البيع", "نقاط بيع")),
    "ecom": (("ecom_change_pct",), r"e-?commerce|\bonline\b|\becom\b", ("الإلكترونية", "الالكترونية", "إلكترونية", "الإنترنت")),
    "card_total": (("card_sales_total_change_pct",), r"\bcards?\b", ("البطاقات", "بطاقات", "بطاقة")),
    "money_in": (("money_in_change_pct",), r"\bmoney\s+(?:coming\s+)?in\b|\binflows?\b|\bincoming\b|\breceived\b|\bincome\b",
                 ("الواردة", "واردة", "الوارد", "الداخلة", "الدخل", "المستلمة", "المقبوضات")),
    "payments": (("operating_payments_change_pct", "money_out_change_pct"),
                 r"\bpayments?\b|\bmoney\s+(?:going\s+)?out\b|\boutflows?\b|\boutgoing\b|\bspending\b",
                 ("المدفوعات", "مدفوعات", "الدفعات", "دفعات", "الصادرة", "الخارجة", "المصروفات")),
    "digital": (("digital_logins_change_pct", "active_users_change_pct"), r"\blog-?ins?\b|\bdigital\b|\busers\b",
                ("الدخول", "الرقمي", "الرقمية", "المستخدمين")),
    "credit": (("credit_limit_use_now_pct", "credit_limit_use_usual_pct", "utilization_pct"),
               r"\bcredit\b|\butili[sz]ation\b", ("ائتمان",)),
}
_KEY_FAMILY = {k: f for f, (keys, _, _) in _FAMILIES.items() for k in keys}
_FAMILY_EN = {f: re.compile(rx, re.I) for f, (_, rx, _) in _FAMILIES.items()}
# Measures with no fixed evidence value: when one of these is the measure named next to a number, G2 does not judge it.
_OTHER_EN = re.compile(r"\bcash\s*flow|\btransfers?\b|\bbalances?\b|\bcollections?\b|\brevenue\b|\bsector\b|\bpeers?\b", re.I)
_OTHER_AR = ("التدفق النقدي", "التدفقات النقدية", "التحويلات", "الرصيد", "التحصيلات", "الإيرادات", "القطاع", "قطاع", "النظراء")
_PREP = frozenset("in of for في من".split())

# G4
_SUBJECT_EN = re.compile(r"\b(?:relationship|activity|business|client|customer|company)\b", re.I)
_SUBJECT_AR = ("العلاقة", "علاقة", "النشاط", "نشاط", "العميل", "الشركة", "أعمال")
_IMPROVE_EN = re.compile(r"\b(?:improv\w*|recover\w*|rebound\w*|stable|stabili[sz]\w*|steady|steadied|strengthen\w*)\b", re.I)
_WORSE_EN = re.compile(r"\b(?:deteriorat\w*|worsen\w*)\b", re.I)
_IMPROVE_AR = frozenset("تحسن يتحسن تتحسن تحسنت تعافى يتعافى تتعافى تعافت تعافي مستقر مستقرة مستقرا استقرار ثابت ثابتة ثابتا".split())
_WORSE_AR = frozenset("تدهور يتدهور تتدهور تدهورت تسوء يسوء ساءت ساء".split())
_CONTRARY = {"deterioration": "improve", "contraction": "improve", "seasonal": "worse"}

_STOP = frozenset("by the a an of to in on at for from with and its this that is was has have been are were it "
                  "بنسبة من في إلى على عن مع و هذا هذه ذلك التي الذي قد أن ب".split())


def _clean(text: str) -> str:
    return _TASHKEEL.sub("", normalise_digits(text))


def _ar_forms(tok: str) -> list[str]:
    """A token and the same token without the clitics that attach to Arabic words (و ف ب ل ال لل)."""
    out = [tok]
    for pre in ("و", "ف"):
        if tok.startswith(pre) and len(tok) > 3:
            out.append(tok[1:])
    for t in list(out):
        for pre in ("بال", "لل", "ال", "ب", "ل"):
            if t.startswith(pre) and len(t) - len(pre) >= 3:
                out.append(t[len(pre):])
    return out


def _ar_in(tok: str, words: frozenset) -> bool:
    return any(f in words or f.rstrip("ا") in words for f in _ar_forms(tok))


def _directions(span: str, base: int = 0) -> list[tuple[int, str]]:
    """(position, 'up'|'down') of every direction word in the span that is not negated, in order."""
    hits = []
    for rx, d in ((_UP_EN, "up"), (_DOWN_EN, "down")):
        for m in rx.finditer(span):
            if not _NEG_EN.search(span[:m.start()]):
                hits.append((base + m.start(), d))
    toks = list(_WORD.finditer(span))
    for i, m in enumerate(toks):
        t = m.group()
        if not ("؀" <= t[0] <= "ۿ"):
            continue
        d = "up" if _ar_in(t, _UP_AR) else "down" if _ar_in(t, _DOWN_AR) else None
        if d and not any(_ar_in(p.group(), _NEG_AR) for p in toks[max(0, i - 3):i]):
            hits.append((base + m.start(), d))
    return sorted(hits)


def _families(span: str) -> set[str]:
    fams = {f for f, rx in _FAMILY_EN.items() if rx.search(span)}
    fams |= {f for f, (_, _, ar) in _FAMILIES.items() if any(w in span for w in ar)}
    return fams


def _mentions(span: str) -> list[tuple[int, int, str | None]]:
    """(start, end, family) of every measure word in the span; family None for a measure with no fixed value."""
    out = []
    for f, rx in _FAMILY_EN.items():
        out += [(m.start(), m.end(), f) for m in rx.finditer(span)]
    ar = [(w, f) for f, (_, _, ws) in _FAMILIES.items() for w in ws] + [(w, None) for w in _OTHER_AR]
    for w, f in ar:                                   # an Arabic measure word covers the whole word it sits in
        for m in re.finditer(re.escape(w), span):
            s, e = m.start(), m.end()
            while s > 0 and _AR_LETTER.match(span[s - 1]):
                s -= 1
            while e < len(span) and _AR_LETTER.match(span[e]):
                e += 1
            out.append((s, e, f))
    out += [(m.start(), m.end(), None) for m in _OTHER_EN.finditer(span)]
    return out


_AR_LETTER = re.compile(r"[ء-غف-يٱ-ۓ]")


_JOIN = re.compile(r"^\s*[,،]?\s*(?:و|and|&|or|أو)?\s*(?:[^\s,،]+\s+)?$", re.I)   # a list: ", and operating ..."


def _group(span: str, ms: list, anchor: tuple) -> set | None:
    """The anchor mention and the mentions directly next to it, separated by nothing but a space or "and"
    ("payroll payments", «المدفوعات المستلمة», «المدفوعات والمصروفات»): their families, or None if they name only
    measures with no fixed value."""
    ms = sorted(set(ms))
    grp = {anchor}
    grown = True
    while grown:
        lo, hi = min(m[0] for m in grp), max(m[1] for m in grp)
        add = {m for m in ms if m not in grp and (m[0] < hi and m[1] > lo                                   # overlaps
               or (m[1] <= lo and _JOIN.match(span[m[1]:lo])) or (m[0] >= hi and _JOIN.match(span[hi:m[0]])))}
        grp |= add
        grown = bool(add)
    fams = {m[2] for m in grp if m[2]}
    return fams or None


def _named(before: str, after: str) -> set | None:
    """The measure named for a number. "X% in Y" / «%X في Y»: the measure after it; otherwise the measure word nearest
    before it. Empty set: no measure named. None: a measure with no fixed evidence value (G2 does not judge)."""
    words = re.split(r"[,:;،؛()]", after, maxsplit=1)[0].split()
    k = 0 if words and words[0] in _PREP else \
        1 if len(words) > 1 and words[1] in _PREP and words[0].isascii() and _directions(words[0]) else -1   # "60% fall in"
    if k >= 0:
        rest = " ".join(words[k + 1:k + 4])
        ms = _mentions(rest)
        if ms:
            return _group(rest, ms, min(ms))
    ms = _mentions(before)
    if not ms:
        return set()
    return _group(before, ms, max(ms, key=lambda m: m[1]))


def _clause_start(text: str, pos: int, prev_end: int) -> int:
    start = prev_end
    for m in _BOUNDARY.finditer(text, prev_end, pos):
        start = m.end()
    return start


def _clause_end(text: str, pos: int, next_start: int) -> int:
    m = _BOUNDARY.search(text, pos, next_start)
    return m.start() if m else next_start


def text_failures(text: str, evs, skip_direction: list[float] = ()) -> list[str]:
    """G1 and G2 on one text (headline, statement, free text, ten-question answer). `evs`: the cited evidence."""
    text = _clean(text)
    pcts = list(_PCT.finditer(text))
    out = []
    for i, m in enumerate(pcts):
        a, b = m.groups()
        x = abs(float((a or b).replace(",", "")))
        matched = [(k, float(v)) for e in evs for k, v in e.values.items()
                   if isinstance(v, (int, float)) and not isinstance(v, bool) and _matches(x, [float(v)])]
        if not matched:
            continue                                   # check 1 already fails an untraceable number
        prev_end = pcts[i - 1].end() if i else 0
        next_start = pcts[i + 1].start() if i + 1 < len(pcts) else len(text)
        before = text[_clause_start(text, m.start(), prev_end):m.start()]
        after = text[m.end():_clause_end(text, m.end(), next_start)]
        # G2: the measure named next to the number
        named = _named(before, after)
        fams = {_KEY_FAMILY.get(k) for k, _ in matched}
        use = matched
        if named and None not in fams:
            if not fams & named:
                out.append(f"G2 measure: {x:g}% is attached to {', '.join(sorted(named))} but the cited value is "
                           f"{', '.join(sorted({k for k, _ in matched}))}")
                continue
            use = [(k, v) for k, v in matched if _KEY_FAMILY[k] in named]
        # G1: the nearest direction word in the clause before the number, else just after it
        if x in skip_direction:
            continue                                   # the start-commit rule already reported this number
        dirs = _directions(before)
        d = dirs[-1][1] if dirs else None
        if d is None:                                  # "a 60% fall", "60% lower": only the word right after the number
            near = (re.split(r"[,:;،؛()]", after, maxsplit=1)[0].split() or [""])[0]
            dirs = _directions(near)
            d = dirs[0][1] if dirs else None
        if d is None:
            continue
        signs = {v > 0 for _, v in use if v != 0}
        if (signs == {False} and d == "up") or (signs == {True} and d == "down"):
            out.append(f"G1 direction: {x:g}% is stated as a {'rise' if d == 'up' else 'fall'} but the cited value is "
                       f"{'negative' if d == 'up' else 'positive'}")
    return out


def _repeat_key(text: str) -> tuple:
    toks = re.findall(r"-?\d+(?:\.\d+)?|[^\W\d_]+", _clean(text).casefold())
    return tuple(sorted(t for t in toks if t not in _STOP))


def _exact_key(text: str) -> str:
    return " ".join(normalise_digits(text).casefold().split()).rstrip(" .")       # gate.py rule 8, unchanged


def _contrary_words(clause: str, kind: str) -> list[tuple[int, str]]:
    rx, ar = (_IMPROVE_EN, _IMPROVE_AR) if kind == "improve" else (_WORSE_EN, _WORSE_AR)
    hits = [(m.start(), m.group()) for m in rx.finditer(clause) if not _NEG_EN.search(clause[:m.start()])]
    toks = list(_WORD.finditer(clause))
    for i, m in enumerate(toks):
        if "؀" <= m.group()[0] <= "ۿ" and _ar_in(m.group(), ar) \
                and not any(_ar_in(p.group(), _NEG_AR) for p in toks[max(0, i - 3):i]):
            hits.append((m.start(), m.group()))
    return hits


def _subjects(clause: str) -> list[int]:
    pos = [m.start() for m in _SUBJECT_EN.finditer(clause)]
    for w in _SUBJECT_AR:
        pos += [m.start() for m in re.finditer(re.escape(w), clause)]
    return sorted(pos)


def verdict_failures(label: str, text: str, verdict: str) -> list[str]:
    kind = _CONTRARY.get(verdict)
    if not kind:
        return []
    text = _clean(text)
    out = []
    cuts = [0] + [m.end() for m in _BOUNDARY.finditer(text)] + [len(text)]
    for s, e in zip(cuts, cuts[1:]):
        clause = text[s:e]
        subj = _subjects(clause)
        for pos, word in _contrary_words(clause, kind):
            before = [p for p in subj if p < pos]
            if before and not _families(clause[before[-1]:pos]):
                out.append(f"{label}: G4 verdict: '{word}' describes the relationship against the {verdict} verdict")
    return out


def report_failures(report) -> list[str]:
    """G3 and G4 on a whole report."""
    out = []
    seen_exact, seen_near = set(), {}
    for i, s in enumerate(report.statements):
        ek, nk = _exact_key(s.text), _repeat_key(s.text)
        if nk and nk in seen_near and ek not in seen_exact:
            out.append(f"statement {i}: G3 near-repeat: repeats statement {seen_near[nk]}")
        seen_exact.add(ek)
        seen_near.setdefault(nk, i)
    v = report.verdict.value
    out += verdict_failures("headline", report.headline, v)
    for i, s in enumerate(report.statements):
        out += verdict_failures(f"statement {i}", s.text, v)
    return out
