import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scraper"))
import collect  # noqa: E402
import judge  # noqa: E402

AD = {
    "uuid": "abc-123",
    "title": "Logistikkoordinator",
    "description": "<p>Vi søker en strukturert logistikkoordinator til vårt team i Oslo.</p><p><b>Kvalifikasjoner</b></p><ul><li>Bachelor innen logistikk eller økonomi</li><li>Gode Excel-kunnskaper</li></ul><p>Lønn: kr 520 000 - 580 000 per år.</p>",
    "employer": {"name": "Frakt AS"},
    "workLocations": [{"city": "OSLO", "county": "OSLO"}],
    "extent": "Heltid", "engagementtype": "Fast", "sector": "Privat",
    "published": "2026-12-14T09:00:00+01:00", "expires": "2027-01-10T00:00:00+01:00", "applicationDue": "10.01.2027",
    "link": "https://arbeidsplassen.nav.no/stillinger/stilling/abc-123",
}


class Classify(unittest.TestCase):
    def test_relevant_titles(self):
        for t in ["Logistikkoordinator", "Summer Internship 2027 – Shipping", "Junior Controller", "Innkjøper", "Trainee økonomi", "Supply Chain Planner"]:
            self.assertIsNotNone(judge.classify(t), t)

    def test_excluded_titles(self):
        for t in ["Senior Controller", "Logistikkleder", "Sykepleierstudent sommer 2027", "Sommerjobb 2027 – Bygg", "Lærer i økonomi", "PhD Fellow in logistics", "Lagersjef"]:
            self.assertIsNone(judge.classify(t), t)

    def test_generic_titles_need_business_text(self):
        self.assertIsNone(judge.classify("Konsulent kultur- og samfunnsliv", "Arrangere konserter og festivaler."))
        self.assertIsNone(judge.classify("Rådgiver beredskap", "Du jobber med budsjett og økonomi."))
        self.assertIsNotNone(judge.classify("Rådgiver økonomi og analyse"))
        self.assertIsNone(judge.classify("Rådgiver", ""))

    def test_noise_seen_in_real_feed(self):
        for t in ["Sunclass Airlines søker Cabin Crew til Oslo Lufthavn", "Ferievikarar i heimebaserte tenester, Havnahuset", "Medisinstudent/pleieassistent - Sommeren 2027",
                  "Sterilforsyningstekniker", "Strategic Design Lead", "Østensjø Rederi søker kaptein til taubåt", "ELINT-analytikere søkes", "Innkjøpsansvarlig",
                  "Vil du lede skiftene på vårt nye logistikksenter?", "Sommerjobb på Stiklestad", "Strategisk HR-rådgiver"]:
            self.assertIsNone(judge.classify(t, "", "", "", ["TRØNDELAG"]), t)
        self.assertIsNotNone(judge.classify("Summer Interns", "", "", "", ["INNLANDET"]))

    def test_only_bachelor_relevant_roles(self):
        for t in ["Butikkmedarbeider deltid", "Butikkmedarbeider - [16.67% Stilling Kveld/Helg]", "Ekstrahjelp søkes", "Sommerjobb i kundeservice", "Hotellresepsjonist ekstrahjelp", "Deltidsekspeditør", "Telia Buskerud søker Sales Advisor (20%)", "Vi søker nå Salgs- og kunderådgiver 20% til Synsam"]:
            self.assertIsNone(judge.classify(t, "", "Deltid", "", ["OSLO"]), t)
        self.assertIsNotNone(judge.classify("Studentmedarbeider økonomi", "", "Deltid", "", ["OSLO"]))
        self.assertIsNotNone(judge.classify("Summer Internship 2027", "", "", "", ["TROMS"]))

    def test_old_service_listings_are_dropped(self):
        old = {"id": "nav-x", "title": "Butikkmedarbeider Deltid (10-20%)", "categories": ["Student / deltid"], "track": "service", "deadline": "2027-01-10", "firstSeen": "2026-12-16", "collector": "nav-feed", "url": "https://arbeidsplassen.nav.no/x", "company": "Coop"}
        jobs, _, removed = collect.merge({"nav-x": old}, {}, set(), True, {}, set(), False, "2026-12-16", "t")
        self.assertEqual((jobs, removed["irrelevant"]), ([], 1))


class Distance(unittest.TestCase):
    def test_near_home(self):
        for p in ["Oslo", "OSLO", "Nordre Follo", "Lysaker", "Drammen", "Moss", "Jessheim + 1 til", "AURSKOG-HØLAND", "Tønsberg"]:
            self.assertTrue(judge.near_home([p]), p)
        for p in ["Bergen", "Trondheim", "Molde", "Kristiansand S", "Stavanger", "Halden", "Hamar", "Norge", ""]:
            self.assertFalse(judge.near_home([p]), p)
        self.assertTrue(judge.near_home(["Bergen", "Oslo"]))

    def test_far_jobs_are_skipped(self):
        far = dict(AD, uuid="far", workLocations=[{"city": "BERGEN", "municipal": "BERGEN", "county": "VESTLAND"}])
        self.assertIsNone(collect.nav_job(far, "t"))
        old = {"id": "finn-1", "title": "Shipping Coordinator", "location": "Molde", "categories": ["Shipping"], "deadline": "2027-01-03", "firstSeen": "2026-12-10", "url": "https://www.finn.no/job/ad/1", "company": "Brunvoll"}
        self.assertEqual(collect.merge({"finn-1": old}, {}, set(), True, {}, set(), False, "2026-12-16", "t")[0], [])


class Assess(unittest.TestCase):
    def test_master_required_is_stretch(self):
        fit, flags = judge.assess("Analytiker", "Du har mastergrad i økonomi. Det kreves gode analytiske evner.")
        self.assertEqual(fit, "stretch")

    def test_master_or_bachelor_is_fine(self):
        self.assertEqual(judge.assess("Analytiker", "Du har bachelor- eller mastergrad i økonomi.")[0], "potential")

    def test_experience(self):
        self.assertEqual(judge.assess("Innkjøper", "Du har minimum 3 års erfaring fra innkjøp.")[0], "stretch")
        self.assertEqual(judge.assess("Innkjøper", "Erfaring fra innkjøp er en fordel, gjerne 2 års erfaring.")[0], "potential")
        self.assertEqual(judge.assess("Innkjøper", "At least 5 years of experience in procurement.")[0], "stretch")


class Pay(unittest.TestCase):
    def test_stated_year_range(self):
        p = judge.pay("Logistikkoordinator", "Lønn: kr 520 000 - 580 000 per år.")
        self.assertEqual((p["basis"], p["unit"], p["annual"]), ("stated", "year", 550000))

    def test_stated_hourly_and_monthly(self):
        self.assertEqual(judge.pay("Studentassistent", "Timelønn er kr 210 per time.")["unit"], "hour")
        p = judge.pay("Sommerintern", "Vi betaler 42 000 kr per måned.")
        self.assertEqual((p["unit"], p["annual"]), ("month", 504000))

    def test_ignores_non_pay_numbers(self):
        self.assertEqual(judge.pay("Controller", "Selskapet har en omsetning på 750 000 000 kr og 300 ansatte. Ring +4798847729.")["basis"], "estimated")

    def test_estimates(self):
        self.assertEqual(judge.pay("Summer Internship 2027")["unit"], "month")
        self.assertEqual(judge.pay("Kundeservicemedarbeider", "", "Deltid")["unit"], "hour")
        self.assertGreater(judge.pay("Junior shipbroker")["annual"], judge.pay("Logistikkoordinator")["annual"])
        self.assertEqual(judge.pay("Ulønnet praksisplass")["annual"], 0)


class NavJob(unittest.TestCase):
    def test_nav_job_fields(self):
        job = collect.nav_job(dict(AD), "2026-12-15T05:00:00Z")
        self.assertEqual(job["id"], "nav-abc-123")
        self.assertEqual(job["location"], "Oslo")
        self.assertEqual(job["deadline"], "2027-01-10")
        self.assertEqual(job["published"], "2026-12-14")
        self.assertEqual(job["fit"], "potential")
        self.assertEqual(job["pay"]["basis"], "stated")
        self.assertIn("Bachelor innen logistikk", job["requirements"])
        self.assertIn("Logistics", job["categories"])


def legacy(jid, deadline, first="2026-12-01", title=None):
    return {"id": jid, "title": title or jid, "company": "Firma", "location": "Oslo", "type": "Fast", "source": "FINN", "categories": ["Business"], "fit": "potential", "status": "open", "summary": "s", "requirements": "r", "url": f"https://www.finn.no/job/ad/{jid}", "deadline": deadline, "firstSeen": first, "verifiedAt": "2026-11-23T07:00:00Z"}


class Text(unittest.TestCase):
    def test_empty_bullets_never_give_empty_requirements(self):
        text = judge.plain("<p><b>Kvalifikasjoner</b></p><ul><li></li><li> </li></ul>")
        self.assertTrue(judge.requirements(text, []))
        self.assertTrue(judge.requirements("", []))
        self.assertTrue(judge.summary("", ""))


class Merge(unittest.TestCase):
    def test_expired_withdrawn_and_new(self):
        today = "2026-12-15"
        nav_old = collect.nav_job(dict(AD), "2026-12-14T05:00:00Z")
        nav_old["firstSeen"] = "2026-12-14"
        gone = {**nav_old, "id": "nav-gone", "url": "https://arbeidsplassen.nav.no/stillinger/stilling/gone", "title": "Innkjøper"}
        existing = {j["id"]: j for j in [legacy("1", "2026-12-14"), legacy("2", "2026-12-20"), legacy("3", None, "2026-10-01"), legacy("4", None, "2026-12-10"), nav_old, gone]}
        new = {**nav_old, "id": "nav-new", "url": "https://arbeidsplassen.nav.no/stillinger/stilling/new", "title": "Junior Controller", "published": "2026-12-15"}
        jobs, added, removed = collect.merge(existing, {"nav-new": new, "nav-abc-123": nav_old}, {"nav-gone"}, True, {}, set(), False, today, "2026-12-15T05:00:00Z")
        ids = [j["id"] for j in jobs]
        self.assertNotIn("1", ids)          # deadline passed
        self.assertNotIn("3", ids)          # legacy, undated, too old
        self.assertNotIn("nav-gone", ids)   # inactive on NAV
        self.assertIn("2", ids)
        self.assertIn("4", ids)
        self.assertEqual(ids[0], "nav-new")  # newest first
        self.assertEqual(added, 1)
        self.assertEqual(next(j for j in jobs if j["id"] == "nav-abc-123")["firstSeen"], "2026-12-14")
        self.assertTrue(all("pay" in j and "published" in j for j in jobs))

    def test_duplicates_prefer_nav(self):
        jb = {"jobbnorge-9": {**legacy("x", "2027-01-05"), "id": "jobbnorge-9", "url": "https://www.jobbnorge.no/ledige-stillinger/stilling/9", "title": "Logistikkoordinator", "company": "Frakt AS", "collector": "jobbnorge-api", "published": "2026-12-14"}}
        nav = {"nav-abc-123": {**collect.nav_job(dict(AD), "t"), "firstSeen": "2026-12-15"}}
        jobs, _, _ = collect.merge({}, nav, set(), True, jb, {"9"}, True, "2026-12-15", "t")
        self.assertEqual([j["id"] for j in jobs], ["nav-abc-123"])


if __name__ == "__main__":
    unittest.main()
