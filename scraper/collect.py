"""Daily job collection for dist/jobs.json.

Sources:
  * NAV job vacancy feed (pam-stilling-feed.nav.no), the official open feed of
    almost all publicly advertised jobs in Norway (not FINN-only ads).
  * Jobbnorge's public listing API (publicapi.jobbnorge.no).

FINN and LinkedIn are not scraped: both forbid automated collection in their
terms. Listings found there earlier by hand stay until their deadline passes.

Usage: python scraper/collect.py [--dry-run] [--out PATH]
"""
import argparse
import datetime as dt
import email.utils
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(__file__))
import judge  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JOBS = os.path.join(ROOT, "dist", "jobs.json")
STATE = os.path.join(ROOT, "data", "state.json")
OSLO = ZoneInfo("Europe/Oslo")
UA = "j-scraper/2.0 (+https://github.com/sebastianSEEB/j-scraper; personal job search)"
NAV = "https://pam-stilling-feed.nav.no"
JOBBNORGE = "https://publicapi.jobbnorge.no/v3/jobs?language=1"
BOOTSTRAP_DAYS = int(os.environ.get("BOOTSTRAP_DAYS", "90"))
MAX_DETAILS = 5000
LEGACY_UNDATED_DAYS = 45
AUTO = {"nav-feed", "jobbnorge-api"}


def now():
    return dt.datetime.now(dt.timezone.utc)


def today_oslo(at=None):
    return (at or now()).astimezone(OSLO).date().isoformat()


def iso(t):
    return t.astimezone(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def http(url, headers=None, tries=3, timeout=30):
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code in (304, 404):
                return e.code, ""
            last = e
            if e.code == 429 or e.code >= 500:
                time.sleep(3 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            time.sleep(3 * (attempt + 1))
    raise last


def parse_no_date(value):
    """'30.12.2026', '2026-12-30', '2026-12-30T00:00:00+01:00' -> '2026-12-30'."""
    if not value:
        return None
    v = str(value).strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", v)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", v)
    if m:
        try:
            return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
        except ValueError:
            return None
    return None


def title_case(s):
    s = (s or "").strip()
    return s.title() if s.isupper() else s


def norm_key(title, company):
    k = lambda s: re.sub(r"[^a-z0-9æøå]+", " ", (s or "").lower()).strip()
    return k(title)[:80] + "|" + k(company)[:40]


# ---------------------------------------------------------------- NAV

def nav_token():
    tok = os.environ.get("NAV_FEED_TOKEN", "").strip()
    if tok:
        return tok, "privat token"
    _, body = http(NAV + "/api/publicToken", headers={"Accept": "text/plain"})
    m = re.search(r"eyJ[\w-]+\.[\w-]+\.[\w-]+", body)
    if not m:
        raise RuntimeError("NAV public token not found")
    return m.group(0), "offentlig token"


def nav_changes(token, since):
    """Walk the feed from `since`. Returns {uuid: feed item} with the newest change per ad."""
    auth = {"Authorization": "Bearer " + token}
    url, first, pages, latest = "/api/v1/feed", True, 0, {}
    while url and pages < 1500:
        headers = dict(auth)
        if first:
            headers["If-Modified-Since"] = email.utils.format_datetime(since.astimezone(dt.timezone.utc), usegmt=True)
        status, body = http(NAV + url, headers=headers)
        first = False
        if status != 200 or not body:
            break
        page = json.loads(body)
        pages += 1
        for item in page.get("items") or []:
            entry = item.get("_feed_entry") or {}
            uuid = entry.get("uuid") or item.get("id")
            if uuid:
                latest[uuid] = {**entry, "url": item.get("url"), "date_modified": item.get("date_modified")}
        url = page.get("next_url")
    return latest, pages


def nav_job(ad, seen_at):
    title = (ad.get("title") or "").strip()
    text = judge.plain(ad.get("description") or "")
    locs = ad.get("workLocations") or []
    counties = [l.get("county") for l in locs if l.get("county")]
    extent = ad.get("extent") or ""
    engagement = ad.get("engagementtype") or ""
    places = [x for l in locs for x in (l.get("municipal"), l.get("city")) if x]
    if not judge.near_home(places):
        return None
    verdict = judge.classify(title, text, extent, engagement, counties)
    if not verdict:
        return None
    cats, track = verdict
    fit, flags = judge.assess(title, text)
    place = next((l for l in locs if judge.near_home([l.get("municipal"), l.get("city")])), locs[0] if locs else {})
    location = title_case(place.get("city") or place.get("municipal") or place.get("county") or "Norge")
    if len({(l.get("city") or l.get("municipal")) for l in locs}) > 1:
        location += f" + {len(locs) - 1} til"
    employer = (ad.get("employer") or {}).get("name") or ad.get("businessName") or "Ukjent arbeidsgiver"
    published = parse_no_date(ad.get("published"))
    expires = parse_no_date(ad.get("expires"))
    deadline = parse_no_date(ad.get("applicationDue"))
    due_text = (ad.get("applicationDue") or "").strip()
    flags_text = list(flags)
    if not deadline and due_text:
        flags_text.append(f"Søknadsfrist: {due_text}.")
    return {
        "id": "nav-" + ad["uuid"],
        "title": title,
        "company": employer.strip(),
        "location": location,
        "type": " · ".join(x for x in [engagement, extent, ad.get("sector")] if x) or "Ikke oppgitt",
        "source": "NAV",
        "categories": cats,
        "fit": fit,
        "status": "open",
        "summary": judge.summary(text, title),
        "requirements": judge.requirements(text, flags_text),
        "url": ad.get("link") or f"https://arbeidsplassen.nav.no/stillinger/stilling/{ad['uuid']}",
        "deadline": deadline,
        "published": published,
        "expires": expires,
        "pay": judge.pay(title, text, extent),
        "track": track,
        "places": sorted({title_case(p) for p in places}),
        "collector": "nav-feed",
        "verifiedAt": seen_at,
    }


def collect_nav(state, existing, seen_at, log):
    last = state.get("nav", {}).get("lastModifiedSince")
    since = dt.datetime.fromisoformat(last.replace("Z", "+00:00")) - dt.timedelta(hours=2) if last else now() - dt.timedelta(days=BOOTSTRAP_DAYS)
    started = now()
    token, token_kind = nav_token()
    changes, pages = nav_changes(token, since)
    log(f"NAV: {pages} feed pages, {len(changes)} changed ads since {since:%Y-%m-%d %H:%M}Z")
    inactive = {u for u, e in changes.items() if e.get("status") != "ACTIVE"}
    candidates = [u for u, e in changes.items() if e.get("status") == "ACTIVE" and quick_match(e.get("title"))]
    log(f"NAV: {len(inactive)} inactive, {len(candidates)} active title matches to open")
    found, failed = {}, 0
    auth = {"Authorization": "Bearer " + token}
    candidates.reverse()  # newest changes first, in case the cap is reached
    for i, uuid in enumerate(candidates[:MAX_DETAILS]):
        try:
            status, body = http(NAV + changes[uuid]["url"], headers=auth)
            if status != 200:
                continue
            entry = json.loads(body)
            if entry.get("status") != "ACTIVE":
                inactive.add(uuid)
                continue
            ad = {**(entry.get("ad_content") or {}), "uuid": uuid, "businessName": changes[uuid].get("businessName")}
            job = nav_job(ad, seen_at)
            if job:
                found[job["id"]] = job
            elif "nav-" + uuid in existing:
                inactive.add(uuid)  # changed so it no longer fits
        except Exception as e:  # one bad ad must not stop the run
            failed += 1
            if failed < 5:
                log(f"NAV detail {uuid} failed: {e}")
        if i % 25 == 24:
            time.sleep(0.5)
    note = (f"Offisiell NAV-stillingsfeed ({token_kind}). {len(changes)} endrede annonser sjekket, "
            f"{len(found)} relevante oppdatert, {len(inactive & {k[4:] for k in existing})} fjernet som inaktive. "
            "Inkluderer de fleste offentlige annonser i Norge, men ikke annonser som bare ligger på FINN.")
    if failed:
        note += f" {failed} annonser kunne ikke leses denne gangen."
    state.setdefault("nav", {})["lastModifiedSince"] = iso(started)
    return found, {"nav-" + u for u in inactive}, {"name": "NAV Arbeidsplassen", "status": "Automatisk daglig", "note": note}


QUICK_INCLUDE = re.compile("|".join(rx.pattern for _, rx in judge.CATEGORIES) + "|" + judge.STUDENT.pattern + "|" + judge.SERVICE.pattern + "|" + judge.GENERIC_TITLE.pattern, judge.FLAGS)


def quick_match(title):
    return bool(title) and not judge.EXCLUDE.search(title) and bool(QUICK_INCLUDE.search(title))


# ---------------------------------------------------------------- Jobbnorge

def collect_jobbnorge(seen_at, log):
    _, body = http(JOBBNORGE)
    listing = json.loads(body).get("jobs") or []
    found = {}
    for j in listing:
        title = (j.get("title") or "").strip()
        locs = j.get("locations") or []
        counties = [l.get("county") for l in locs]
        places = [x for l in locs for x in (l.get("municipality"), l.get("area")) if x]
        if not judge.near_home(places):
            continue
        verdict = judge.classify(title, "", j.get("jobScope") or "", j.get("jobDuration") or "", counties)
        if not verdict:
            continue
        cats, track = verdict
        fit, flags = judge.assess(title, "")
        if re.search(r"rådgiver|advisor", title, judge.FLAGS):
            fit = "stretch"
            flags.append("Rådgiverstillinger i offentlig sektor krever ofte master.")
        place = next((l for l in locs if judge.near_home([l.get("municipality"), l.get("area")])), locs[0] if locs else {})
        deadline = parse_no_date(j.get("deadline"))
        employer = j.get("department") if j.get("regardDepartmentAsEmployer") and j.get("department") else j.get("employer")
        req = "Jobbnorge viser ikke kravene i sitt åpne API. Sjekk utdanning og erfaring i annonsen."
        if not deadline and j.get("deadline"):
            req += f" Frist: {j.get('deadline')}."
        found[f"jobbnorge-{j['id']}"] = {
            "id": f"jobbnorge-{j['id']}",
            "title": title,
            "company": (employer or "Ukjent arbeidsgiver").strip(),
            "location": place.get("municipality") or place.get("county") or "Norge",
            "type": " · ".join(x for x in [j.get("jobDuration"), j.get("jobScope")] if x) or "Ikke oppgitt",
            "source": "Jobbnorge",
            "categories": cats,
            "fit": fit,
            "status": "open",
            "summary": judge.clip(j.get("summary") or title, 240),
            "requirements": judge.clip(" ".join([req] + flags), 500),
            "url": j.get("link") or f"https://www.jobbnorge.no/ledige-stillinger/stilling/{j['id']}",
            "deadline": deadline,
            "published": parse_no_date(j.get("publicationDate")),
            "pay": judge.pay(title, "", j.get("jobScope") or ""),
            "track": track,
            "places": sorted(set(places)),
            "collector": "jobbnorge-api",
            "verifiedAt": seen_at,
        }
    log(f"Jobbnorge: {len(listing)} active listings, {len(found)} relevant")
    note = f"Åpent Jobbnorge-API: alle {len(listing)} aktive annonser sjekket, {len(found)} relevante. API-et gir ikke annonsetekst, så krav og lønn er ikke lest ut."
    return found, {str(j.get("id")) for j in listing}, {"name": "Jobbnorge", "status": "Automatisk daglig", "note": note}


# ---------------------------------------------------------------- merge

def merge(existing, nav, nav_removed, nav_ok, jb, jb_live_ids, jb_ok, today, seen_at):
    """Combine old and new listings. Removes expired and withdrawn ads."""
    out, removed = {}, {"expired": 0, "withdrawn": 0, "stale": 0, "irrelevant": 0}
    for job in existing.values():
        jid, collector = job["id"], job.get("collector")
        if (job.get("deadline") and job["deadline"] < today) or (job.get("expires") and job["expires"] < today) or job.get("status") == "closed":
            removed["expired"] += 1
            continue
        if not judge.bachelor_relevant(job):
            removed["irrelevant"] += 1
            continue
        if collector == "nav-feed" and nav_ok:
            if jid in nav_removed:
                removed["withdrawn"] += 1
                continue
            job = {**job, "verifiedAt": seen_at}
        if collector == "jobbnorge-api" and jb_ok:
            if jid.split("-", 1)[1] not in jb_live_ids:
                removed["withdrawn"] += 1
                continue
            job = {**job, "verifiedAt": seen_at}
        if collector not in AUTO and not job.get("deadline"):
            age = (dt.date.fromisoformat(today) - dt.date.fromisoformat(job["firstSeen"][:10])).days
            if age > LEGACY_UNDATED_DAYS:
                removed["stale"] += 1
                continue
        out[jid] = job
    added = 0
    for jid, job in {**jb, **nav}.items():
        prev = out.get(jid) or existing.get(jid)
        if prev is None:
            added += 1
        if (job.get("deadline") and job["deadline"] < today) or (job.get("expires") and job["expires"] < today):
            out.pop(jid, None)
            continue
        out[jid] = {**job, "firstSeen": (prev or {}).get("firstSeen") or today}
    # Same ad on several sites: keep the one with advert text (NAV), then the oldest record.
    rank = {"nav-feed": 0, None: 1, "jobbnorge-api": 2}
    best = {}
    for job in sorted(out.values(), key=lambda j: (rank.get(j.get("collector"), 1), j["firstSeen"])):
        key = norm_key(job["title"], job["company"])
        if key in best:
            keep = best[key]
            keep["firstSeen"] = min(keep["firstSeen"], job["firstSeen"])
            continue
        best[key] = job
    seen_urls, final = set(), []
    for job in best.values():
        if job["url"] in seen_urls:
            continue
        seen_urls.add(job["url"])
        job.setdefault("published", job.get("firstSeen"))
        if "pay" not in job:
            job["pay"] = judge.pay(job["title"], job.get("requirements", "") + " " + job.get("summary", ""), "")
        final.append(job)
    for job in final:  # required text fields must never be empty
        for field, fallback in (("title", "Uten tittel"), ("company", "Ukjent arbeidsgiver"), ("location", "Norge"), ("type", "Ikke oppgitt"), ("summary", "Se annonsen."), ("requirements", "Kravene står ikke tydelig i annonsen.")):
            if not str(job.get(field) or "").strip():
                job[field] = fallback
    final.sort(key=lambda j: (j.get("published") or j["firstSeen"], j["firstSeen"], j["id"]), reverse=True)
    return final, added, removed


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="do not write state; write jobs to --out")
    ap.add_argument("--out", default=JOBS)
    args = ap.parse_args(argv)
    log = lambda m: print(m, flush=True)
    run_at = now()
    seen_at = iso(run_at)
    today = today_oslo(run_at)
    snapshot = load(JOBS, {"jobs": [], "sources": []})
    state = load(STATE, {})
    existing = {j["id"]: j for j in snapshot.get("jobs", [])}
    old_sources = {s["name"]: s for s in snapshot.get("sources", [])}
    sources = []

    nav, nav_removed, nav_ok = {}, set(), False
    try:
        nav, nav_removed, src = collect_nav(state, existing, seen_at, log)
        nav_ok = True
        sources.append(src)
    except Exception as e:
        log(f"NAV failed: {e!r}")
        sources.append({"name": "NAV Arbeidsplassen", "status": "Feil", "note": f"Kunne ikke hente NAV-feeden {today}. Forrige resultater beholdes til fristen går ut."})

    jb, jb_ids, jb_ok = {}, set(), False
    try:
        jb, jb_ids, src = collect_jobbnorge(seen_at, log)
        jb_ok = True
        sources.append(src)
    except Exception as e:
        log(f"Jobbnorge failed: {e!r}")
        sources.append({"name": "Jobbnorge", "status": "Feil", "note": f"Kunne ikke hente Jobbnorge {today}. Forrige resultater beholdes til fristen går ut."})

    jobs, added, removed = merge(existing, nav, nav_removed, nav_ok, jb, jb_ids, jb_ok, today, seen_at)
    legacy_left = sum(1 for j in jobs if j.get("collector") not in AUTO)
    sources.append({
        "name": "FINN, LinkedIn og arbeidsgiversider",
        "status": "Ikke automatisk",
        "note": f"FINN og LinkedIn forbyr automatisk innhenting, så de skrapes ikke. {legacy_left} tidligere manuelt funnede annonser ligger igjen til fristen går ut (uten frist: fjernes etter {LEGACY_UNDATED_DAYS} dager). Mange FINN-annonser ligger også på NAV og kommer med derfra.",
    })
    if not nav_ok and not jb_ok:
        log("All automatic sources failed; keeping previous file.")
        return 1
    result = {"updatedAt": seen_at, "sources": sources, "jobs": jobs[:2000]}
    potential = sum(1 for j in jobs if j["fit"] == "potential")
    log(f"Result: {len(jobs)} listings ({potential} potential), {added} new, removed {removed}")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    tmp = args.out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, args.out)
    if not args.dry_run:
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
            f.write("\n")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write(f"### Jobber {today}\n\n{len(jobs)} annonser ({potential} mulige), {added} nye, fjernet {removed}.\n\n")
            for s in sources:
                f.write(f"- **{s['name']}** ({s['status']}): {s['note']}\n")
            f.write("\n| Publisert | Stilling | Firma | Sted | Lønn | Fit |\n|---|---|---|---|---|---|\n")
            for j in [j for j in jobs if j.get("collector") in AUTO][:40]:
                p = j["pay"]
                f.write(f"| {j.get('published')} | {j['title']} | {j['company']} | {j['location']} | {p['annual']:,} ({p['basis']}) | {j['fit']} |\n".replace(",", " "))
    return 0


if __name__ == "__main__":
    sys.exit(main())
