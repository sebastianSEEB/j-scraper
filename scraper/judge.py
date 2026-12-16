"""Classify, describe and price a listing. Pure functions, no network."""
import html as htmllib
import re

from profile import (
    BACHELOR_OK, BUSINESS_TEXT, CATEGORIES, CERT, DEFAULT_PAY, EXCLUDE, FLAGS, GENERIC_TITLE,
    LONG_EXP, MASTER, NEAR_HOME_COUNTIES, NEAR_MUNICIPALITIES, NEAR_TOWNS, ROLE_PAY, SERVICE, SOFT, STUDENT, UNPAID, YEARS, annualize,
)


def plain(value):
    """HTML to readable plain text."""
    if not value:
        return ""
    s = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", " ", value, flags=re.S | re.I)
    s = re.sub(r"</(p|div|li|h[1-6]|tr)>|<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"<li\b[^>]*>", "\n• ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = htmllib.unescape(s).replace(" ", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\s*\n\s*", "\n", s)
    return s.strip()


def sentences(text):
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+|\n", text) if x.strip()]


def clip(text, limit):
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(",;:–- ") + "…"


def classify(title, text="", extent="", engagement="", counties=()):
    """Return (categories, track) or None when the listing is not relevant."""
    t = title or ""
    if not t.strip() or EXCLUDE.search(t):
        return None
    if re.search(r"lærling", engagement or "", FLAGS):
        return None
    near_home = any((c or "").lower() in NEAR_HOME_COUNTIES for c in counties)
    studentish = bool(STUDENT.search(t)) or (extent or "").lower() == "deltid" or bool(re.search(r"sommer|sesong", engagement or "", FLAGS))
    cats = [name for name, rx in CATEGORIES if rx.search(t)]
    if not cats and GENERIC_TITLE.search(t):
        # "Konsulent", "Rådgiver" and similar only count with a business subject.
        if BUSINESS_TEXT.search(t):
            cats = ["Business"]
        else:
            return None
    if cats:
        return cats + (["Student / deltid"] if studentish and "Student / deltid" not in cats else []), "career"
    # Only roles that use the business degree: no shop, service or generic summer jobs.
    if re.search(r"intern|praktikant|trainee|graduate", t, FLAGS) and not SERVICE.search(t):
        return ["Student / deltid"], "student"
    return None


def _place(name):
    n = re.sub(r"\s*\+\s*\d+\s*til$", "", (name or "").strip().lower())
    n = re.sub(r"\s+(s|n|ø|v)$", "", n)  # "Kristiansand S"
    return n


def near_home(places):
    """True when any work place is within ~75 km of Nesodden."""
    for raw in places or []:
        n = _place(raw)
        if not n:
            continue
        if n in NEAR_MUNICIPALITIES or n in NEAR_TOWNS:
            return True
        parts = re.split(r"[,/()]| og | - ", n)
        if any(p.strip() in NEAR_MUNICIPALITIES or p.strip() in NEAR_TOWNS for p in parts):
            return True
    return False


INTERNSHIP = re.compile(r"intern|praktikant|trainee|graduate", FLAGS)


def bachelor_relevant(job):
    """False for listings saved by older rules that are not about the degree."""
    if job.get("track") == "service" or EXCLUDE.search(job.get("title", "")):
        return False
    if not near_home(job.get("places") or [job.get("location", "")]):
        return False
    cats = job.get("categories") or []
    if cats == ["Student / deltid"] and not INTERNSHIP.search(job.get("title", "")):
        return False
    if SERVICE.search(job.get("title", "")) and not any(c for c in cats if c != "Student / deltid"):
        return False
    return True


def assess(title, text):
    """Return (fit, flags) from the advert text. fit is 'potential' or 'stretch'."""
    flags = []
    stretch = False
    body = sentences(text)
    master_hits = [s for s in body if MASTER.search(s)]
    if master_hits or MASTER.search(title):
        required = [s for s in master_hits if not SOFT.search(s) and not BACHELOR_OK.search(s)]
        if MASTER.search(title) or (required and not BACHELOR_OK.search(text)):
            stretch = True
            flags.append("Ser ut til å kreve master.")
        else:
            flags.append("Master nevnes, men bachelor ser ut til å holde.")
    years_needed = 0
    for s in body:
        if SOFT.search(s):
            continue
        for m in YEARS.finditer(s):
            n = int(m.group(1))
            if 0 < n < 30:
                years_needed = max(years_needed, n)
    if years_needed >= 2:
        stretch = True
        flags.append(f"Ber om minst {years_needed} års erfaring.")
    elif any(LONG_EXP.search(s) and not SOFT.search(s) for s in body):
        stretch = True
        flags.append("Ber om lang/solid erfaring.")
    if CERT.search(text) or CERT.search(title):
        stretch = True
        flags.append("Krever autorisasjon/fagbrev/sertifikat.")
    if re.search(r"nyutdannet|newly graduated|recent graduate|ingen erfaring|uten erfaring|no prior experience|students?\b|studenter", text, FLAGS):
        flags.append("Nyutdannede/studenter nevnt.")
    return ("stretch" if stretch else "potential"), flags


QUAL_HEAD = re.compile(r"kvalifikasjon|qualification|vi ser etter|we are looking|we're looking|vi søker deg som|krav|requirements|hvem er du|om deg|du har|you have|your profile|din profil|ønsket kompetanse|competence", FLAGS)


def requirements(text, flags):
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    picked = []
    for i, line in enumerate(lines):
        if QUAL_HEAD.search(line) and len(line) < 80:
            for nxt in lines[i + 1:i + 8]:
                if nxt.startswith("•"):
                    item = nxt.lstrip("• ").strip()
                    if item:
                        picked.append(item)
                elif picked:
                    break
                if len(picked) >= 4:
                    break
            if picked:
                break
    if not picked:
        picked = [s for s in sentences(text) if re.search(r"utdanning|erfaring|education|experience|degree|grad\b", s, FLAGS)][:2]
    base = "; ".join(picked).strip() or "Kravene står ikke tydelig i annonsen."
    return clip(" ".join([clip(base, 320)] + flags), 500) or "Kravene står ikke tydelig i annonsen."


def summary(text, fallback=""):
    for s in sentences(text):
        if len(s) > 60 and not QUAL_HEAD.match(s):
            return clip(s, 240)
    return clip(text or fallback, 240) or clip(fallback, 240) or "Se annonsen."


_NUM = r"(?<!\d)(\d{2,3}(?:[ .\u00a0]\d{3})+|\d{5,7})(?!\d)"
PAY_CONTEXT = re.compile(r"lønn|salary|lønnsramme|årslønn|godtgjør|compensation|betaling|honorar|pay\b|kr\b|nok", FLAGS)


def _n(s):
    return int(re.sub(r"[ .\u00a0]", "", s))


def stated_pay(text):
    """Find pay written in the advert. Returns (unit, low, high) or None."""
    t = text.replace(" ", " ")
    # hourly: "kr 210 per time", "200,- pr. time", "timelønn 230"
    m = re.search(r"(?:timelønn|timesats|hourly (?:rate|wage|pay))[^.\n\d]{0,30}(\d{3}(?:[.,]\d{1,2})?)(?:\s*[-–]\s*(\d{3}(?:[.,]\d{1,2})?))?", t, FLAGS) or \
        re.search(r"(\d{3}(?:[.,]\d{1,2})?)(?:\s*[-–]\s*(\d{3}(?:[.,]\d{1,2})?))?\s*(?:kr|nok|,-)?\.?\s*(?:per|pr\.?|i|/)\s*(?:time|timen|hour|t\b)", t, FLAGS)
    if m:
        lo = float(m.group(1).replace(",", "."))
        hi = float(m.group(2).replace(",", ".")) if m.group(2) else lo
        if 140 <= lo <= 900 and 140 <= hi <= 900:
            return "hour", int(lo), int(hi)
    # monthly
    m = re.search(_NUM + r"(?:\s*(?:kr|nok|,-))?\s*(?:[-–]\s*" + _NUM + r")?\s*(?:kr|nok|,-)?\.?\s*(?:per|pr\.?|i|/)\s*(?:måned|mnd|month|md)", t, FLAGS)
    if m:
        lo = _n(m.group(1)); hi = _n(m.group(2)) if m.group(2) else lo
        if 15000 <= lo <= 200000 and 15000 <= hi <= 200000:
            return "month", lo, hi
    # yearly, needs a pay word nearby
    for m in re.finditer(r"(?:kr\.?\s*|nok\s*)?" + _NUM + r"(?:\s*(?:kr|nok|,-))?(?:\s*(?:[-–]|til|to)\s*(?:kr\.?\s*|nok\s*)?" + _NUM + r")?", t, FLAGS):
        lo = _n(m.group(1)); hi = _n(m.group(2)) if m.group(2) else lo
        if not (250000 <= lo <= 3000000 and 250000 <= hi <= 3000000 and hi >= lo):
            continue
        around = t[max(0, m.start() - 90):m.end() + 60]
        if PAY_CONTEXT.search(around) and not re.search(r"omsetning|turnover|revenue|budsjett|budget|innbygger|ansatte|employees|tonn|kvm|m2", around, FLAGS):
            return "year", lo, hi
    m = re.search(r"(\d{3})\s?(?:k|tusen)\b(?:\s*[-–]\s*(\d{3})\s?(?:k|tusen)\b)?", t, FLAGS)
    if m and PAY_CONTEXT.search(t[max(0, m.start() - 60):m.end() + 40]):
        lo = int(m.group(1)) * 1000; hi = int(m.group(2)) * 1000 if m.group(2) else lo
        if 250000 <= lo <= 3000000:
            return "year", lo, hi
    return None


def pay(title, text="", extent=""):
    """Pay as stated in the ad, otherwise a rough estimate for the role."""
    found = stated_pay(text) if text else None
    if found:
        unit, lo, hi = found
        mid = (lo + hi) / 2
        return {
            "annual": annualize(unit, mid), "amount": int(mid), "low": lo, "high": hi, "unit": unit,
            "basis": "stated", "note": "Oppgitt i annonsen.",
        }
    if UNPAID.search(title) or UNPAID.search(text[:4000] if text else ""):
        return {"annual": 0, "amount": 0, "low": 0, "high": 0, "unit": "month", "basis": "stated", "note": "Ulønnet ifølge annonsen."}
    probe = title + (" deltid" if (extent or "").lower() == "deltid" else "")
    unit, amount, label = DEFAULT_PAY
    for rx, u, a, lab in ROLE_PAY:
        if rx.search(probe):
            unit, amount, label = u, a, lab
            break
    note = f"Estimat: typisk nivå for {label} i Norge. Ikke oppgitt i annonsen."
    if re.search(r"lønnstrinn|stillingskode|lønnsramme", text or "", FLAGS):
        note += " Annonsen viser til lønnstrinn/stillingskode."
    return {"annual": annualize(unit, amount), "amount": amount, "low": None, "high": None, "unit": unit, "basis": "estimated", "note": note}
