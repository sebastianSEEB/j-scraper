# Collection contract

The collector is `scraper/collect.py`, run daily by GitHub Actions. It no longer depends on a ChatGPT scheduled task; if that task still exists, turn it off so the two don't overwrite each other.

- Sources: NAV job vacancy feed (official open API, terms: remove inactive ads, don't show contact details: none are stored) and Jobbnorge's public listing API. No FINN or LinkedIn scraping, no login, no bypassing of blocks, no applications or contact with employers.
- Store short summaries and requirement extracts only, with a link to the original advert.
- Keep stable IDs and `firstSeen`. Remove ads that are inactive, withdrawn or past their deadline (Europe/Oslo date). If a source fails, keep its previous records and mark the source `Feil`.
- Profile and pay assumptions live in `scraper/profile.py`. Change them there, then run the tests.
