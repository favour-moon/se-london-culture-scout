# SE London Culture Scout

Live guide: https://favour-moon.github.io/se-london-culture-scout/

## Key-free refresh architecture

**No OpenAI API key, API credits or separate AI billing.** GitHub Actions uses only its built-in repository token. Editorial discovery uses the existing ChatGPT scheduled research tasks. The previous paid-API script and secret dependency have been removed.

- `scout/sources.json`: persistent source register; named leads without URLs require editorial resolution. Machine-readable venue programmes are opt-in. A successful fetch does not imply good coverage; missing structured data is logged.
- `scout/inbox/*.json`: independent editorial batches. Each task writes its own file, with worker, researchedAt, coverage and events. Keep exact official dates, source links, prices and restrictions; no invented sessions, age or image. Do not write site HTML or overwrite another worker's batch.
- `scripts/update_events.py`: crawls eligible sources concurrently using standard Python, obeying robots rules, then merges with inbox and previous catalogue. Validates URLs and dates, excludes expired records, groups explicit performances into one production, preserves reviewed image metadata and saved IDs, and archives finished productions. Unknown multi-day event schedules are not inferred from structured metadata.
- `scout/status.json`: daily source-by-source results, worker coverage, area/category counts, and quality target (20 picks, at least 10 genuine hidden gems, at most two per venue). Shortfalls remain visible. HTTP errors or inaccessible sources never justify inventing listings.
- `.github/workflows/refresh-events.yml`: daily 06:17 UTC, manual trigger, and on inbox/source/compiler changes; tests and publishes with up to three non-force attempts. GitHub may delay scheduled jobs. No secrets required.
- The Pages site reads the public main-branch feed directly with a local fallback. This avoids dependence on a new Pages build for each bot commit (GitHub's built-in token does not trigger branch-based Pages rebuilds). Direct human/connector changes to site assets still deploy through existing Pages settings.

## Research batch format

```json
{"worker":"makers","researchedAt":"YYYY-MM-DD","coverage":[{"area":"Deptford","source":"official site","result":"checked, two eligible events"}],"events":[]}
```

Events use the existing events.json schema: title, date, optional endDate or explicit sessions array of date/startTime/endTime, venue, area, category, price, URL/sourceUrl, description, note, verifiedAt, family, optional minAge, featured, hiddenGem, linkStatus and optional reviewed image fields. Use details for a direct event page, programme for a programme-only source. Never mark sold-out or cancelled events as bookable. Use scheduleUnverified for long-running events with unconfirmed opening days.

## Testing

```sh
python -m unittest discover -s scripts -p 'test_update_events.py'
python scripts/update_events.py --offline
node --check scout.js
node scripts/build-static.js
```

Offline mode runs the compiler without crawling and explicitly records that sources were not fetched. The website is an editorial guide, not live ticket inventory; confirm availability, dates and age guidance with organisers.
