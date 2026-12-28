# SE London Culture Scout

Live guide: https://favour-moon.github.io/se-london-culture-scout/

## Key-free refresh architecture

**No OpenAI API key, API credits or separate AI billing.** GitHub Actions uses only its built-in repository token. Editorial discovery is moving from ChatGPT's scheduled tasks to Claude's: see `docs/agents/README.md`. Both can run at once because each writes its own files. The previous paid-API script and secret dependency have been removed.

- `scout/sources.json`: persistent source register; named leads without URLs require editorial resolution. Machine-readable venue programmes are opt-in. A successful fetch does not imply good coverage; missing structured data is logged.
- `scout/inbox/*.json`: independent editorial batches. Each task writes its own file, with worker, researchedAt, coverage and events. Keep exact official dates, source links, prices and restrictions; no invented sessions, age or image. Do not write site HTML or overwrite another worker's batch.
- `scripts/update_events.py`: crawls eligible sources concurrently using standard Python, obeying robots rules, then merges with inbox and previous catalogue. Validates URLs and dates, excludes expired records, groups explicit performances into one production, preserves reviewed image metadata and saved IDs, and archives finished productions. Unknown multi-day event schedules are not inferred from structured metadata.
- `scout/inbox/claude-*.json`: Claude's researchers. They push one file to a `claude/` branch, and `.github/workflows/publish-research.yml` checks it, compiles and publishes. Nothing else is taken from that branch.
- `scout/ledger.json`: what each source, search and audit has produced, lessons, and measures day by day. Written by the compiler (`scripts/learning.py`).
- `scout/briefs.json`: the next few days' research briefs, for Codex, which can't run the scripts (`docs/agents/search-only.md`). Written by the compiler.
- `scripts/editorial.py`: how events are scored, ranked and given the hidden gem badge. `scripts/brief.py`: the daily research brief.
- `scout/inbox/editorial-scores.json`: starting scores and lessons.
- `scout/venues.json`: map positions and opening `hours`, which apply to every long run at that venue. Researchers can add venues in their own file.
- `scout/status.json`: also records when each Claude researcher last ran (`health`), links that are gone (`brokenLinks`), listings not checked for 21 days (`staleListings`) and unreadable research files (`batchProblems`).
- `scout/status.json`: daily source-by-source results, worker coverage, area/category counts, and quality target (20 picks, at least 10 genuine hidden gems, at most two per venue) and `measures`, the success measures. Shortfalls remain visible. HTTP errors or inaccessible sources never justify inventing listings.
- `.github/workflows/refresh-events.yml`: daily 06:17 UTC, manual trigger, and on inbox/source/compiler changes; tests and publishes with up to three non-force attempts. GitHub may delay scheduled jobs. No secrets required.
- The Pages site reads the public main-branch feed directly with a local fallback. This avoids dependence on a new Pages build for each bot commit (GitHub's built-in token does not trigger branch-based Pages rebuilds). Direct human/connector changes to site assets still deploy through existing Pages settings.

## Research batch format

```json
{"worker":"makers","researchedAt":"YYYY-MM-DD","coverage":[{"area":"Deptford","source":"official site","result":"checked, two eligible events"}],"events":[]}
```

Events use the existing events.json schema: title, date, optional endDate or explicit sessions array of date/startTime/endTime, venue, area, category, price, URL/sourceUrl, description, note, verifiedAt, family, optional minAge, featured, foundBy, recurring, linkStatus and optional reviewed image fields. Use details for a direct event page, programme for a programme-only source. Never mark sold-out or cancelled events as bookable. Use scheduleUnverified for long-running events with unconfirmed opening days.

## Testing

```sh
python -m unittest discover -s scripts -p 'test_*.py'
python scripts/update_events.py --offline
node --check scout.js
node scripts/build-static.js
```

Offline mode runs the compiler without crawling and explicitly records that sources were not fetched. The website is an editorial guide, not live ticket inventory; confirm availability, dates and age guidance with organisers.
