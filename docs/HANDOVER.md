# Handover from ChatGPT to Claude

Record started 26 December 2026. Andy asked Claude to take over operating Culture Scout without rebuilding the website.

## What was found

- 112 sources, but only 17 had an address and 9 were crawled. The latest crawl found no events from any of them, so new events
  depended on the research tasks.
- 27 listings. The Top 20 had 16 picks with 7 hidden gems. Five listings hadn't been checked for over three weeks or had no check date.
- 10 of the venues in use had no map pin.
- The five weekly runs before 25 December all failed. They used the old paid-API script, which was removed that day.

## What changed

- Three scheduled Claude researchers and one that runs on request: see [the playbook](agents/README.md).
- A publishing workflow that takes only `scout/inbox/claude-*.json` from a `claude/` branch, checks it and publishes.
- The compiler copes with a bad research file, withdraws cancelled events, drops dates an organiser has removed, keeps gone links
  out of the Top 20, and reports overdue researchers and stale listings.
- Lasting preferences and limited ranking changes from Andy, in `scout/inbox/claude-requests.json`.
- The website's design, search, filters, calendar, map, saved events and archive weren't changed.

## Method change, later on 26 December

Andy's lessons from the first version led to a review. All 20 picks were marked hidden gems, because whoever found an event also
gave it the badge. Five of the 18 neighbourhoods had nothing. So:

- Seven specialisms take turns inside the two daily runs, and checking stays with the weekly audit. No extra runs.
- Discovery takes about two thirds of each run, aimed at the weakest neighbourhoods.
- Badges and ranking come from scores with a written reason. Under this test the same Top 20 target gave 9 gems, not 20.
- A ledger records what each source, search and audit produces, and decides what to visit next.
- The audit reports what share of its own finds were already listed.

## Acceptance checks

| Check | Result |
| --- | --- |
| Audit | Done 26 December |
| Scheduled tasks | Created 26 December |
| Full research cycle | Hyperlocal and arts done 26 December: 22 new events |
| Published and live | Seen on the live site 26 December |
| Unattended scheduled run | Arts & Culture started by itself at 8:33 on 26 December, added 18 events, removed 2 and published at 8:38 |
| Features and graphics | The site's browser checks passed on the live site at three widths. Filters, saved events, map pins and banner also checked |
| Seen working | Scheduled Hyperlocal and Arts runs (27 December) and the first audit (28 December): an estimated 75% of its benchmark was already listed |
| Still to see | A run on Codex, started from Mission Control on the Mac |

## Costs

No API keys, paid services or metered calls. Runs use Andy's Claude subscription allowance and GitHub Actions on a public
repository. If the allowance runs out, runs wait until it resets, unless usage credits are turned on in Claude's settings.
Mission Control can run any researcher on Codex instead, on Andy's ChatGPT plan, while the Mac is on.

## Limits

- Some venue sites can't be read from the cloud, or only as a copy a few days old. `verifiedAt` shows when the page was read, and
  each file's `coverage` shows what failed.
- Social media, noticeboards and paper newsletters mostly can't be read.
- Prices and tickets change. The site is a guide, not live availability.
- The 6:17 daily refresh in `refresh-events.yml` was paused on 26 December from Andy's account. Each Claude run also refreshes
  the whole catalogue. If every run failed, finished events would still be hidden by the website, but nothing new would appear.
- New events use the site's illustrations unless a researcher has checked the organiser's photo and credit.
