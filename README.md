# j-scraper / Nord Jobbradar

Daily Norwegian job collection for Sebastian: internships, student and part-time jobs, trainee/graduate and junior roles in business, shipping, logistics, supply chain, procurement and finance. AI OS (`sebastianSEEB/ai-os`, page `/jobs`) reads `dist/jobs.json` from this repository.

## How it updates

`.github/workflows/daily-jobs.yml` runs every morning (about 05:20 Oslo in winter, 06:20 in summer) and can also be started by hand from the Actions tab (**Daily jobs → Run workflow**). Each run:

1. reads the official **NAV job vacancy feed** (`pam-stilling-feed.nav.no`) from where the last run stopped (first run: last 90 days), and opens relevant adverts;
2. reads every active listing in **Jobbnorge's** public API;
3. filters on title and advert text (`scraper/profile.py`): seniority, other professions and academic posts are skipped; roles that ask for a master's degree, 2+ years' required experience or authorisation are marked `stretch`;
4. reads pay from the advert when stated, otherwise adds a rough estimate for the role (`ROLE_PAY` in `scraper/profile.py`), always labelled `stated` or `estimated`;
5. removes adverts whose deadline has passed or that NAV/Jobbnorge no longer list, adds new ones, keeps `firstSeen`, and sorts newest first;
6. commits `dist/jobs.json` and `data/state.json`.

On a pull request the workflow does a full preview run without saving anything and uploads the result as the `jobs-preview` artifact.

FINN and LinkedIn are not scraped, because both forbid automated collection. Many FINN adverts are also published on NAV and arrive from there. Adverts found by hand earlier stay until their deadline passes (undated ones go after 45 days).

### NAV token

The run fetches NAV's rotating public token automatically. For steady daily use NAV asks consumers to register for a private token (free, email `nav.team.arbeidsplassen@nav.no`, see https://navikt.github.io/pam-stilling-feed/). Store it as the repository secret `NAV_FEED_TOKEN` and the workflow uses it.

## Run locally

```sh
python3 -m unittest discover -s tests -p "test_*.py"
python3 scraper/collect.py --dry-run --out preview/jobs.json
node scripts/validate.mjs preview/jobs.json
python3 -m http.server 8000 --directory dist   # old static dashboard
```

No packages or API keys needed (Python 3.10+ standard library).

## Job record

`id, title, company, location, type, source, categories, fit (potential|stretch), status, summary, requirements, url, deadline (YYYY-MM-DD|null), published, firstSeen, verifiedAt, pay {annual, amount, low, high, unit (year|month|hour), basis (stated|estimated), note}`. `pay.annual` is the full-time yearly equivalent (month × 12, hour × 1950) and is what "best pay" sorting uses.

Relevance labels and pay estimates are rules of thumb. Always check the original advert.
