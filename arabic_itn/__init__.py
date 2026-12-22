"""arabic-itn: inverse text normalization for Arabic ASR transcripts.

normalize(text) turns spoken-form values (numbers, phone numbers, money, times,
dates, spelled emails and order IDs) into their written form. Standard library only.
"""
import datetime
import re

__all__ = ["normalize"]

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫", "01234567890123456789.")
_DIACRITICS = re.compile("[ً-ْٰـ]")
_LETTERS = str.maketrans("أإآٱىةئؤ", "اااايهيو")
_PUNCT = ".,!?؟،؛:;\"'()[]{}«»…"


def _norm(s):
    return _DIACRITICS.sub("", s).lower().translate(_LETTERS)


def _table(groups):
    """Map every word of each space-separated key to its value, by normalized form."""
    return {_norm(w): v for words, v in groups.items() for w in words.split()}


# Number words. "pre_ten" only counts before عشر (احد عشر), "hprefix" only before مية (تلت مية).
_NUMS = _table({
    "صفر زيرو": (0, "zero"),
    "واحد واحدة": (1, "unit"),
    "اثنين اثنان اتنين ثنين تنين اثنتين اثنتان ثنتين اتنتين": (2, "unit"),
    "ثلاثة ثلاث تلاتة تلات": (3, "unit"),
    "أربعة أربع": (4, "unit"),
    "خمسة خمس": (5, "unit"),
    "ستة ست": (6, "unit"),
    "سبعة سبع": (7, "unit"),
    "ثمانية ثماني ثمان تمانية تمنية تمان": (8, "unit"),
    "تسعة تسع": (9, "unit"),
    "عشرة عشر": (10, "ten"),
    "أحد إحدى حادي": (1, "pre_ten"),
    "اثنا اثني اثنتا اثنتي": (2, "pre_ten"),
    "تلت": (3, "hprefix"),
    "ربع": (4, "hprefix"),
    "تمن ثمن": (8, "hprefix"),
    "حداشر احداشر احدعش حدعش احدعشر": (11, "teen"),
    "اتناشر اطناشر اثنعش اطنعش ثنعش اتنعش اثناشر": (12, "teen"),
    "تلتاشر ثلطعش تلطعش تلاتاشر": (13, "teen"),
    "أربعتاشر اربطعش اربعطعش": (14, "teen"),
    "خمستاشر خمسطعش خمسطاشر": (15, "teen"),
    "ستاشر سطاشر سطعش ستطعش": (16, "teen"),
    "سبعتاشر سبعطعش سبعطاشر": (17, "teen"),
    "تمنتاشر ثمنطعش تمنطاشر ثمنتاشر": (18, "teen"),
    "تسعتاشر تسعطعش تسعطاشر": (19, "teen"),
    "عشرين عشرون": (20, "tens"),
    "ثلاثين ثلاثون تلاتين": (30, "tens"),
    "أربعين أربعون": (40, "tens"),
    "خمسين خمسون": (50, "tens"),
    "ستين ستون": (60, "tens"),
    "سبعين سبعون": (70, "tens"),
    "ثمانين ثمانون تمانين": (80, "tens"),
    "تسعين تسعون": (90, "tens"),
    "مية مئة مائة ميت": (100, "hundred"),
    "مئتين مئتان ميتين متين مائتين مائتان مئتا مائتا ميتا": (200, "hundred"),
    "ثلاثمائة ثلاثمئة ثلاثمية تلتمية تلاتمية ثلثمية": (300, "hundred"),
    "أربعمائة أربعمئة أربعمية ربعمية": (400, "hundred"),
    "خمسمائة خمسمئة خمسمية": (500, "hundred"),
    "ستمائة ستمئة ستمية": (600, "hundred"),
    "سبعمائة سبعمئة سبعمية": (700, "hundred"),
    "ثمانمائة ثمانمئة ثمانمية تمنمية ثمنمية تمانمية": (800, "hundred"),
    "تسعمائة تسعمئة تسعمية": (900, "hundred"),
    "ألف": (1000, "big"),
    "ألفين ألفان": (2000, "big"),
    "آلاف ألاف تلاف": (1000, "plural"),
    "مليون": (10 ** 6, "big"),
    "مليونين مليونان": (2 * 10 ** 6, "big"),
    "ملايين": (10 ** 6, "plural"),
})


class _Tok:
    """One whitespace token. start/end cover the core (no edge punctuation, no و prefix)."""

    def __init__(self, start, end, core, post):
        self.start, self.end, self.core, self.post = start, end, core, post
        self.key = _norm(core)
        self.conj = False  # spoken "و" (and) before this token
        lit = re.fullmatch(r"\+?\d+(?:-\d+)*", core)
        self.digits = re.sub(r"\D", "", core) if lit else None
        self.plus = core.startswith("+")


def _tokens(text):
    toks = []
    for m in re.finditer(r"\S+", text):
        raw = m.group()
        core = raw.strip(_PUNCT)
        if not core:
            toks.append(_Tok(m.start(), m.end(), "", raw))
            continue
        lead = len(raw) - len(raw.lstrip(_PUNCT))
        t = _Tok(m.start() + lead, m.start() + lead + len(core), core, raw[lead + len(core):])
        if t.key not in _KNOWN and t.key[:1] == "و" and t.key[1:] in _KNOWN:
            t.key, t.start, t.conj = t.key[1:], t.start + 1, True
        elif t.key in _KNOWN and toks and toks[-1].key == "و" and not toks[-1].post:
            toks.pop()
            t.conj = True
        toks.append(t)
    return toks


def _place(v):
    return 10 ** (len(str(v)) - 1)


def _kind(t):
    return _NUMS.get(t.key, (None, None)) if t.digits is None else (None, None)


def _lead_fraction(toks, i):
    """نص مليون / ربع مليون: a half or quarter in front of ألف or مليون.

    "و" plus a smaller number may follow ("نص مليون وخمسين ألف" -> 550000).
    Returns (end, value) or None.
    """
    key = toks[i].key
    frac = 0.5 if key in _HALF else 0.25 if key in _QUARTER else None
    if frac is None or i + 1 >= len(toks) or toks[i].post or toks[i + 1].conj:
        return None
    v, kind = _kind(toks[i + 1])
    if kind != "big" or v not in (1000, 10 ** 6):
        return None
    end, value = i + 2, int(v * frac)
    if end < len(toks) and toks[end].conj and not toks[end - 1].post:
        r = _number(toks, end)
        if r and r[1] < value:
            end, value = r[0], value + r[1]
    return end, value


def _number(toks, i):
    """Parse one spoken number at toks[i]. Returns (end, value, digit_string) or None."""
    t = toks[i]
    if t.digits is not None:
        return i + 1, int(t.digits), t.digits
    lead = _lead_fraction(toks, i)
    if lead:
        return lead[0], lead[1], str(lead[1])
    v, kind = _kind(t)
    if kind is None or kind == "plural":
        return None
    if kind == "zero":
        return i + 1, 0, "0"
    total = cur = 0
    level = None  # smallest multiplier (1000 / 10**6) used so far
    comps = []  # components added at the current level, for the "و" ordering rule
    j = i
    while j < len(toks):
        t = toks[j]
        v, kind = _kind(t)
        if kind is None or kind == "zero" and j > i:
            break
        if j > i and toks[j - 1].post:
            break
        pv, pkind = _kind(toks[j - 1]) if j > i else (None, None)
        if j == i or t.conj:
            if j > i:
                last = comps[-1] if comps else level
                unit_tens = kind == "tens" and comps and comps[-1] < 10 and (len(comps) == 1 or comps[-2] >= 100)
                if kind == "plural" or not (v < _place(last) or unit_tens):
                    break
            if kind in ("pre_ten", "hprefix"):
                nv, nkind = _kind(toks[j + 1]) if j + 1 < len(toks) else (None, None)
                need = "ten" if kind == "pre_ten" else "hundred"
                if nkind != need or toks[j + 1].conj or (need == "hundred" and nv != 100):
                    break
            if kind == "big":
                if cur:
                    break
                m = 1000 if v < 10 ** 6 else 10 ** 6
                total, level, comps = total + v, m, [m]
            elif kind == "tens" and comps and comps[-1] < 10 and j > i:
                cur += v
                comps.append(1)  # unit + tens closes the group: nothing smaller may follow
            else:
                cur += v
                comps.append(v)
        elif kind == "ten" and pkind in ("unit", "pre_ten") and comps and comps[-1] == pv:
            cur += 10
            comps.append(1)
        elif kind == "hundred" and v == 100 and pkind in ("unit", "hprefix") and 3 <= pv <= 9 and comps[-1] == pv:
            cur += pv * 99
            comps[-1] = pv * 100
        elif kind in ("big", "plural") and cur and v in (1000, 10 ** 6):
            if (level and v >= level) or (kind == "plural" and not 3 <= cur <= 10):
                break
            total, cur, level, comps = total + cur * v, 0, v, [v]
        else:
            break
        j += 1
    if j == i:
        return None
    return j, total + cur, str(total + cur)


_DECIMAL = _table(dict.fromkeys(["فاصلة فاصله نقطة بوينت point"], 1))
_EN_DIGITS = dict(zip(
    ["zero", "oh", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"],
    ["0", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9"]))
_HALF = {"نص", "نصف"}
_QUARTER = {"ربع"}


def _one_digit(t):
    if t.digits is not None and len(t.digits) == 1:
        return t.digits
    v, kind = _kind(t)
    if kind in ("zero", "unit"):
        return str(v)
    return _EN_DIGITS.get(t.key)


def _frac_part(toks, j):
    """Spoken fractional part after فاصلة/point. Digit-by-digit keeps leading zeros."""
    n, digits, k = len(toks), [], j
    while k < n and not (k > j and (toks[k].conj or toks[k - 1].post)):
        d = _one_digit(toks[k])
        if d is None:
            break
        digits.append(d)
        k += 1
    if digits and (digits[0] == "0" or len(digits) > 1):
        return k, "".join(digits)
    r = _number(toks, j)
    if r:
        return r[0], str(r[1])
    if digits:
        return k, "".join(digits)
    return None


def _decimal(toks, i):
    """Parse N فاصلة M. Returns (end, whole, frac) or None."""
    r = _number(toks, i)
    if not r or r[0] >= len(toks) or toks[r[0] - 1].post:
        return None
    if toks[r[0]].key not in _DECIMAL or toks[r[0]].conj:
        return None
    frac = _frac_part(toks, r[0] + 1)
    if not frac:
        return None
    return frac[0], r[1], frac[1]


def _scale_half(toks, start, end, value):
    """مليون ونص / ألف وربع: half or quarter of the last ألف/مليون scale."""
    if end >= len(toks) or toks[end - 1].post or not toks[end].conj:
        return end, value
    if toks[start].key in _HALF or toks[start].key in _QUARTER:
        return end, value  # "نص مليون ونص" has no clear value: leave the trailing ونص
    key = toks[end].key
    frac = 0.5 if key in _HALF else 0.25 if key in _QUARTER else None
    if frac is None:
        return end, value
    if value >= 10 ** 6 and value % 10 ** 6 == 0:
        return end + 1, value + int(10 ** 6 * frac)
    if value >= 1000 and value % 1000 == 0:
        return end + 1, value + int(1000 * frac)
    return end, value


def _match_number(toks, i, country):
    if toks[i].digits is not None:
        return None
    dec = _decimal(toks, i)
    if dec:
        end, whole, frac = dec
        return end, "number", "%d.%s" % (whole, frac)
    r = _number(toks, i)
    if not r:
        return None
    end, value, _ = r
    end, value = _scale_half(toks, i, end, value)
    if end - i == 1 and (value < 11 or value in (100, 1000)):
        return None  # keep lone small words ("واحد صاحبي", "ألف مبروك")
    return end, "number", str(value)


_PLUS = _table(dict.fromkeys(["زائد زايد plus بلس"], 1))
_REPEAT = _table(dict(zip(["دبل دوبل double", "تريبل تربل triple"], [2, 3])))
_CODES = dict(SA="966", AE="971", EG="20")


def _nat_ok(cc, nat):
    if cc == "966":
        return re.fullmatch(r"5\d{8}|1[123467]\d{7}", nat)
    if cc == "971":
        return re.fullmatch(r"5\d{8}|[234679]\d{7}", nat)
    if cc == "20":
        return re.fullmatch(r"1[0125]\d{8}|2\d{8}|3\d{7}", nat)
    if cc in ("965", "974", "973", "968"):
        return re.fullmatch(r"\d{8}", nat)
    if cc == "962":
        return re.fullmatch(r"7\d{8}|[2356]\d{7}", nat)
    return None


def _e164(d, plus, country):
    """Spoken digit string -> E.164 for supported MENA numbers, else None."""
    if d.startswith("00"):
        d, plus = d[2:], True
    intl_ccs = ("966", "971", "965", "974", "973", "968", "962", "20")
    if plus or d[:3] in ("966", "971", "965", "974", "973", "968", "962") or d[:2] == "20":
        for cc in intl_ccs:
            if d.startswith(cc):
                nat = d[len(cc):]
                if nat.startswith("0"):
                    nat = nat[1:]
                # MENA numbers other than SA/AE/EG need an explicit + or 00.
                if cc not in ("966", "971", "20") and not plus:
                    return None
                if _nat_ok(cc, nat):
                    return "+" + cc + nat
                return None
        if plus:
            return None
    if country == "EG":
        if re.fullmatch(r"01[0125]\d{8}", d):
            return "+20" + d[1:]
        if re.fullmatch(r"02\d{8}", d):
            return "+20" + d[1:]
        if re.fullmatch(r"03\d{7}", d):
            return "+20" + d[1:]
        return None
    if re.fullmatch(r"05\d{8}", d) and country in ("SA", "AE"):
        return "+" + _CODES[country] + d[1:]
    # Keep sequential OTP-like runs such as 0123456789 as plain digits.
    sequential = d in ("0123456789", "123456789")
    if country == "SA" and not sequential and re.fullmatch(r"01[123467]\d{7}", d):
        return "+966" + d[1:]
    if country == "AE" and not sequential and re.fullmatch(r"0[234679]\d{7}", d):
        return "+971" + d[1:]
    return None


def _match_digits(toks, i, country):
    """Phone numbers and digit-by-digit runs ("واحد اتنين تلاتة" -> 123)."""
    j = i
    plus = toks[i].key in _PLUS
    if plus:
        j += 1
    parts, single, literal = [], True, False
    while j < len(toks):
        t = toks[j]
        if parts and (t.conj or toks[j - 1].post.strip("،,-")):
            break
        n = _REPEAT.get(t.key)
        if n:
            nxt = toks[j + 1] if j + 1 < len(toks) else None
            en = _EN_DIGITS.get(nxt.key) if nxt is not None else None
            if en is not None and not nxt.conj:
                parts.append(en * n)
                j += 2
                continue
            r = _number(toks, j + 1) if nxt is not None else None
            if not r or len(r[2]) != 1 or nxt.conj:
                break
            parts.append(r[2] * n)
            j = r[0]
            continue
        en = _EN_DIGITS.get(t.key)
        if en is not None:
            parts.append(en)
            j += 1
            continue
        r = _number(toks, j)
        if not r:
            break
        end, value, d = r
        if t.digits is not None:
            literal = True
        elif end - j > 1 or len(d) > 1:
            single = False  # grouped speech like "مية وتلاتة وعشرين"
        parts.append(d)
        j = end
    if not parts:
        return None
    d = "".join(parts)
    if len(parts) > 1 or plus or literal:
        phone = _e164(d, plus or toks[i].plus, country)
        if phone:
            return j, "phone", phone
    # English digit words count as a spoken digit run, but a lone "one" stays a word.
    english = any(toks[k].key in _EN_DIGITS for k in range(i, j))
    if len(parts) > 1 and single and not literal and len(d) >= 3:
        return j, "digits", d
    if english and len(parts) > 1 and single and len(d) >= 3:
        return j, "digits", d
    return None


_CODES4 = ["SAR", "AED", "EGP", "USD"]
_CURRENCY = _table(dict(zip(["ريال ريالات ريالا", "درهم دراهم درهما", "جنيه جنيهات جنيها", "دولار دولارات دولارا"], _CODES4)))
_DUAL = _table(dict(zip(["ريالين ريالان", "درهمين درهمان", "جنيهين جنيهان", "دولارين دولاران"], _CODES4)))
_SUBUNIT = _table(dict(zip(["هللة هللات هلل", "فلس فلوس فلسا", "قرش قروش قرشا", "سنت سنتات"], _CODES4)))
_CUR_ADJ = _table(dict.fromkeys(["سعودي سعودية إماراتي مصري أمريكي امريكي"], 1))


def _money_cents(frac):
    if len(frac) == 1:
        return int(frac) * 10
    if len(frac) == 2:
        return int(frac)
    return None


def _half_cents(toks, j):
    if j >= len(toks) or toks[j - 1].post or not toks[j].conj:
        return None
    if toks[j].key in _HALF:
        return 50, j + 1
    if toks[j].key in _QUARTER:
        return 25, j + 1
    return None


def _match_money(toks, i, country):
    """Money: "ميتين وخمسين ريال" -> 250 SAR, "عشرة ريال وخمسين هللة" -> 10.50 SAR."""
    t, n = toks[i], len(toks)
    bare = False
    frac = None
    if t.key in _DUAL:
        amount, code, j = 2, _DUAL[t.key], i + 1
    elif t.key in _CURRENCY:  # "جنيه وخمسين قرش": only with a subunit after it
        amount, code, j, bare = 1, _CURRENCY[t.key], i + 1, True
    else:
        dec = _decimal(toks, i)
        if dec and dec[0] < n and not toks[dec[0] - 1].post and toks[dec[0]].key in _CURRENCY:
            end, amount, frac = dec
            code, j = _CURRENCY[toks[end].key], end + 1
        else:
            r = _number(toks, i)
            if not r or r[0] >= n or toks[r[0] - 1].post:
                return None
            end, amount = _scale_half(toks, i, r[0], r[1])
            if end >= n or toks[end - 1].post:
                return None
            unit = toks[end].key
            if unit in _SUBUNIT and amount < 100:
                return end + 1, "money", "0.%02d %s" % (amount, _SUBUNIT[unit])
            if unit not in _CURRENCY:
                return None
            code, j = _CURRENCY[unit], end + 1
    if j < n and toks[j].key in _CUR_ADJ and not toks[j - 1].post:
        j += 1
    cents = _money_cents(frac) if frac is not None else None
    if cents is None and frac is not None:
        return None
    if cents is None and j < n and toks[j].conj and not toks[j - 1].post:
        r = _number(toks, j)
        if r and r[1] < 100 and r[0] < n and _SUBUNIT.get(toks[r[0]].key) == code:
            cents, j = r[1], r[0] + 1
        else:
            half = _half_cents(toks, j)
            if half:
                cents, j = half
                bare = False
    elif cents is not None:
        bare = False
    if cents is None:
        half = _half_cents(toks, j) if j < n else None
        if half:
            cents, j = half
            bare = False
    if cents is None:
        return None if bare else (j, "money", "%d %s" % (amount, code))
    return j, "money", "%d.%02d %s" % (amount, cents, code)


_TEN = {"عشر", "عشره"}
_ORD = _table(dict(zip([
    "الأول أول الواحدة الحادي الحادية", "الثاني الثانية", "الثالث الثالثة", "الرابع الرابعة",
    "الخامس الخامسة", "السادس السادسة", "السابع السابعة", "الثامن الثامنة", "التاسع التاسعة",
    "العاشر العاشرة", "العشرين", "الثلاثين"], list(range(1, 11)) + [20, 30])))


def _ordinal(toks, j):
    """"الخامس" / "الحادي عشر" / "الخامس والعشرين" -> (end, value)."""
    v, end = _ORD[toks[j].key], j + 1
    if v < 10 and end < len(toks) and not toks[j].post:
        nxt = toks[end]
        if nxt.key in _TEN and not nxt.conj:
            v, end = v + 10, end + 1
        elif nxt.conj and nxt.key in ("العشرين", "الثلاثين"):
            v, end = v + _ORD[nxt.key], end + 1
    return end, v


_FRACTION = _table(dict(zip(["نص نصف النص النصف", "ربع الربع ربعا", "ثلث الثلث ثلثا تلت التلت"], [30, 15, 20])))
_MINUS = _table(dict.fromkeys(["إلا الا غير"], 1))
_MINUTE = _table(dict.fromkeys(["دقيقة دقايق دقائق"], 1))
_PERIOD = _table(dict(zip([
    "الصبح الصباح صباحا الفجر فجرا",
    "الظهر الضهر ظهرا",
    "العصر عصرا المغرب المسا المساء مساء مسا بالمسا",
    "بالليل الليل ليلا"], ["am", "noon", "pm", "night"])))


def _match_time(toks, i, country):
    """"الساعة تلاتة ونص العصر" -> 15:30. Needs "الساعة" before it or a period word after it."""
    n, t = len(toks), toks[i]
    if t.conj:
        return None
    if t.key in _ORD:
        j, h = _ordinal(toks, i)
    elif t.digits is not None and len(t.digits) <= 2:
        j, h = i + 1, int(t.digits)
    elif _kind(t)[1] in ("unit", "ten", "teen"):
        j, h = i + 1, _kind(t)[0]
    else:
        return None
    if not 1 <= h <= (23 if t.digits else 12):
        return None

    def at(k):
        return toks[k] if k < n and not toks[k - 1].post else None

    m = 0
    nxt = at(j)
    if nxt and nxt.conj and nxt.key in _FRACTION:
        m, j = _FRACTION[nxt.key], j + 1
        nx = at(j)
        if m == 30 and nx and (nx.conj or nx.key in _MINUS):  # "ونص وخمسة" 35, "ونص الا خمسة" 25
            k = j if nx.conj else j + 1
            r = _number(toks, k) if k < n else None
            if r and r[1] in (5, 10):
                m, j = m + (r[1] if nx.conj else -r[1]), r[0]
    elif nxt and nxt.conj:
        r = _number(toks, j)
        if r and 1 <= r[1] <= 59:
            m, j = r[1], r[0]
            if at(j) and toks[j].key in _MINUTE:
                j += 1
    elif nxt and nxt.key in _MINUS and j + 1 < n:
        x = toks[j + 1]
        if _FRACTION.get(x.key) in (15, 20):
            d, j = _FRACTION[x.key], j + 2
        else:
            r = _number(toks, j + 1)
            d = r[1] if r and 1 <= r[1] <= 29 else 0
            if d:
                j = r[0] + (1 if at(r[0]) and toks[r[0]].key in _MINUTE else 0)
        if d:
            h, m = (h - 1) or 12, 60 - d
    period = _PERIOD.get(at(j).key) if at(j) else None
    if period:
        j += 1
    elif not (i > 0 and toks[i - 1].key == "الساعه" and not toks[i - 1].post):
        return None
    if period == "am" and h == 12:
        h = 0
    elif period == "pm" and h < 12 or period == "noon" and h <= 5:
        h += 12
    elif period == "night":
        h = h + 12 if 6 <= h <= 11 else 0 if h == 12 else h
    return j, "time", "%02d:%02d" % (h, m)


_WEEKDAY = _table(dict.fromkeys(["السبت الأحد الإثنين الاتنين الثلاثاء الثلاثا التلات الأربعاء الخميس الجمعة"], 1))
_MONTHS = _table(dict(zip([
    "يناير", "فبراير شباط", "مارس آذار", "أبريل نيسان", "مايو أيار", "يونيو يونيه حزيران",
    "يوليو يوليه تموز", "أغسطس آب", "سبتمبر أيلول", "أكتوبر", "نوفمبر", "ديسمبر"], range(1, 13))))
_MONTH2 = dict(zip([("كانون", "الثاني"), ("تشرين", "الاول"), ("تشرين", "الثاني"), ("كانون", "الاول")], [1, 10, 11, 12]))


def _month(toks, j):
    n = len(toks)
    if j >= n:
        return None
    t = toks[j]
    if t.key in _MONTHS:
        return j + 1, _MONTHS[t.key]
    if j + 1 < n and (t.key, toks[j + 1].key) in _MONTH2:
        return j + 2, _MONTH2[t.key, toks[j + 1].key]
    if t.key == "شهر" and j + 1 < n:
        r = _number(toks, j + 1)
        if r and 1 <= r[1] <= 12:
            return r[0], r[1]
    return None


_HIJRI = _table(dict(zip([
    "محرم", "صفر", "رجب", "شعبان", "رمضان", "شوال"], [1, 2, 7, 8, 9, 10])))
_HIJRI2 = dict(zip([
    ("ربيع", "الاول"), ("ربيع", "الثاني"), ("ربيع", "الاخر"),
    ("جمادي", "الاولي"), ("جمادي", "الاول"),
    ("جمادي", "الاخره"), ("جمادي", "الثانيه"), ("جمادي", "الاخر"),
    ("ذو", "القعده"), ("ذي", "القعده"),
    ("ذو", "الحجه"), ("ذي", "الحجه")], [3, 4, 4, 5, 5, 6, 6, 6, 11, 11, 12, 12]))
_HIJRI_ERA = set(["هجري", "هجريه"])


def _hijri_month(toks, j):
    n = len(toks)
    if j >= n:
        return None
    t = toks[j]
    if t.key in _HIJRI:
        return j + 1, _HIJRI[t.key]
    if j + 1 < n and (t.key, toks[j + 1].key) in _HIJRI2:
        return j + 2, _HIJRI2[t.key, toks[j + 1].key]
    return None


def _read_day(toks, j):
    if j >= len(toks):
        return None
    if toks[j].key in _ORD:
        return _ordinal(toks, j)
    r = _number(toks, j)
    return (r[0], r[1]) if r else None


def _read_year(toks, j, lo, hi, hijri=False):
    n = len(toks)
    if j < n and toks[j].key in ("سنه", "عام"):
        j += 1
    r = _number(toks, j) if j < n else None
    if not r or not lo <= r[1] <= hi:
        return None
    end = r[0]
    if hijri and end < n:
        if toks[end].key in _HIJRI_ERA or (toks[end].key == "ه" and ("ـ" in toks[end].core or toks[end].core == "ه")):
            end += 1
    return end, r[1]


def _gregorian(year, month, day):
    try:
        return datetime.date(year, month, day).isoformat()
    except ValueError:
        return None


def _match_date(toks, i, country):
    """Day-first or month-first Gregorian/Hijri dates. Year required."""
    n, j = len(toks), i
    if toks[j].key == "يوم" and j + 1 < n and toks[j + 1].key in _WEEKDAY:
        j += 1
    if toks[j].key in _WEEKDAY:
        j += 1
    if j >= n:
        return None

    # Day-first: خمسة عشر [من] أكتوبر/رمضان [سنة] YEAR
    day_r = _read_day(toks, j)
    if day_r:
        d_end, day = day_r
        k = d_end
        if k < n and toks[k].key == "من":
            k += 1
        month_r = _month(toks, k)
        if month_r:
            m_end, month = month_r
            year_r = _read_year(toks, m_end, 1900, 2100)
            if year_r:
                iso = _gregorian(year_r[1], month, day)
                if iso:
                    return year_r[0], "date", iso
        h_month = _hijri_month(toks, k)
        if h_month and 1 <= day <= 30:
            m_end, month = h_month
            year_r = _read_year(toks, m_end, 1300, 1600, hijri=True)
            if year_r:
                return year_r[0], "date", "%04d-%02d-%02d AH" % (year_r[1], month, day)

    # Month-first: أكتوبر/رمضان DAY YEAR
    month_r = _month(toks, j)
    if month_r:
        m_end, month = month_r
        day_r = _read_day(toks, m_end)
        if day_r:
            d_end, day = day_r
            year_r = _read_year(toks, d_end, 1900, 2100)
            if year_r:
                iso = _gregorian(year_r[1], month, day)
                if iso:
                    return year_r[0], "date", iso
    h_month = _hijri_month(toks, j)
    if h_month:
        m_end, month = h_month
        day_r = _read_day(toks, m_end)
        if day_r and 1 <= day_r[1] <= 30:
            year_r = _read_year(toks, day_r[0], 1300, 1600, hijri=True)
            if year_r:
                return year_r[0], "date", "%04d-%02d-%02d AH" % (year_r[1], month, day_r[1])
    return None


# English letter names as spoken, in Arabic script. Keyed without alef normalization:
# "إي" (E) and "آي" (I) must stay apart.
_LETTER = {w: c for c, words in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", [
    "إيه ايه أيه", "بي بى", "سي سى", "دي دى", "إي ئي", "إف اف", "جي جى", "إتش اتش ايتش إيتش", "آي اي",
    "جيه جاي", "كيه كاي كي", "إل ال", "إم ام", "إن ان", "أو او", "پي", "كيو", "آر ار", "إس اس", "تي تى",
    "يو", "ڤي في", "دبليو", "إكس اكس", "واي", "زد زي زيد"]) for w in words.split()}
# Letter names that are also everyday Arabic words: letters only next to another letter.
_AMBIG = set("في او أو ان إن ال دي بي اي سي ام كي زي إيه ايه".split())
_DOT = _table(dict.fromkeys(["dot دوت نقطة"], "."))
_AT = _table(dict.fromkeys(["at آت أت @"], "@"))
_UNDERSCORE = _table(dict.fromkeys(["underscore اندرسكور أندرسكور"], "_"))
_DASH = _table(dict.fromkeys(["dash داش شرطة -"], "-"))
_DOMAIN = _table(dict(zip(["جيميل", "ميل", "هوتميل", "ياهو", "أوتلوك آوتلوك", "كوم", "نت", "أورج"],
                          ["gmail", "mail", "hotmail", "yahoo", "outlook", "com", "net", "org"])))
_EMAIL = re.compile(r"[a-z0-9]([a-z0-9._%+-]*[a-z0-9])?@[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9-]+)*\.[a-z]{2,6}")
_TRIGGER = _table(dict.fromkeys(["الطلب طلب order الكود كود code المرجع مرجع رقم id الحجز حجز"], 1))


def _is_letter(t):
    return re.fullmatch("[A-Za-z]", t.core) or _DIACRITICS.sub("", t.core) in _LETTER


def _letter(toks, j):
    """Spoken letter at toks[j] -> (end, "A") or None."""
    t, n = toks[j], len(toks)
    if t.conj:
        return None
    if re.fullmatch("[A-Za-z]", t.core):
        return j + 1, t.core.upper()
    if t.key == "دبل" and j + 1 < n and toks[j + 1].key == "يو":
        return j + 2, "W"
    light = _DIACRITICS.sub("", t.core)
    if light not in _LETTER:
        return None
    if light in _AMBIG and not (j > 0 and _is_letter(toks[j - 1]) or j + 1 < n and _is_letter(toks[j + 1])):
        return None
    return j + 1, _LETTER[light]


def _email_piece(toks, j):
    """One spoken email piece -> (end, text, is_word) or None."""
    t = toks[j]
    if t.conj:
        return None
    for table in (_AT, _DOT, _UNDERSCORE, _DASH, _DOMAIN):
        if t.key in table:
            return j + 1, table[t.key], table is _DOMAIN
    L = _letter(toks, j)
    if L:
        return L[0], L[1].lower(), False
    if t.digits is not None:
        return j + 1, t.digits, False
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._%+-]*", t.core):
        return j + 1, t.core.lower(), True
    v, kind = _kind(t)
    return (j + 1, str(v), False) if kind in ("zero", "unit") else None


def _match_email(toks, i, country):
    """"sara dot ali at gmail dot com" / "اس ايه ار ايه آت جيميل دوت كوم" -> sara.ali@gmail.com."""
    pieces, ends, j, at, prev_word = [], [], i, False, False
    while j < len(toks) and not (pieces and toks[j - 1].post):
        p = _email_piece(toks, j)
        if not p:
            break
        j, text, word = p
        if not at and word and prev_word:
            return None  # two plain words in the local part: start later
        at, prev_word = at or text == "@", word
        pieces.append(text)
        ends.append(j)
    for k in range(len(pieces), 2, -1):  # longest match ending in ". tld"
        s = "".join(pieces[:k])
        if pieces[k - 2] == "." and _EMAIL.fullmatch(s):
            return ends[k - 1], "email", s
    return None


def _match_order(toks, i, country):
    """"ايه بي واحد اتنين تلاتة اربعة" -> AB-1234. One letter or digit is enough after a trigger word."""
    n, letters, j = len(toks), "", i
    while j < n and not (letters and toks[j - 1].post):
        L = _letter(toks, j)
        if not L:
            break
        letters += L[1]
        j = L[0]
    if not letters:
        return None
    if j < n and toks[j].key in _DASH and not toks[j - 1].post:
        j += 1
    digits = ""
    while j < n and not toks[j - 1].post and not toks[j].conj:
        v, kind = _kind(toks[j])
        if toks[j].digits is not None:
            digits += toks[j].digits
        elif kind in ("zero", "unit"):
            digits += str(v)
        else:
            break
        j += 1
    trigger = i > 0 and toks[i - 1].key in _TRIGGER
    if not digits or not trigger and (len(letters) < 2 or len(digits) < 2):
        return None
    return j, "order_id", letters + "-" + digits


_MATCHERS = [_match_email, _match_order, _match_date, _match_time, _match_money, _match_digits, _match_number]

_KNOWN = (set(_NUMS) | set(_PLUS) | set(_REPEAT) | set(_CURRENCY) | set(_DUAL) | set(_SUBUNIT)
          | set(_ORD) | set(_FRACTION) | set(_DECIMAL) | set(_MONTHS) | set(_HIJRI))


def normalize(text, country="SA"):
    """Normalize spoken-form values in an Arabic transcript.

    Returns a dict: "text" (the normalized text) and "spans" (a list of dicts with
    "type", "raw" and "value", one per converted value, in order).
    country ("SA", "AE" or "EG") picks the calling code for local mobile and landline numbers.
    """
    conv = text.translate(_DIGITS)  # 1:1 char map, so offsets match the input
    toks = _tokens(conv)
    out, spans, pos, i = [], [], 0, 0
    while i < len(toks):
        for match in _MATCHERS:
            m = match(toks, i, country)
            if m:
                break
        else:
            i += 1
            continue
        end, kind, value = m
        a, b = toks[i].start, toks[end - 1].end
        out += [conv[pos:a], value]
        spans.append(dict(type=kind, raw=text[a:b], value=value))
        pos, i = b, end
    out.append(conv[pos:])
    return dict(text="".join(out), spans=spans)
