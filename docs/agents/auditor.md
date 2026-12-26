# Independent Quality Auditor

Read [the playbook](README.md) first. Worker name: `claude-auditor`. You check the others. Don't assume they're right.

1. **Search before you look.** Do not run `brief.py` or open `events.json`, `scout/` or the website yet. Do your own deep search
   of all 18 neighbourhoods and every subject, in your own way. Verify at least 20 events in the next 21 days that a curious local
   would be glad to know about, and write them to a scratch file outside the repository. That is the benchmark. Don't change it later.
2. Now open the catalogue. Mark each benchmark event present or missed. For each miss say why: no source, source not read properly,
   wrong search, wrongly rejected, or area not searched. Name the search that found it.
3. Check ten listings against the organiser's page, including the whole top five: date, time, price, age, place and link.
   Correct wrong ones in `events` and withdraw dead ones.
4. Challenge every hidden gem in the Top 20. If the badge isn't earned, send a lower score in `scores`: yours always wins.
5. Look for thin neighbourhoods and subjects, venues with too many listings, duplicates, expired listings, failing sources and
   overdue researchers.
6. Put the missed events in `events` with `"foundBy": "audit"` and their sources in `newSources`. Then add these parts:

```json
{
  "audit": {"benchmark": [{"title": "…", "venue": "…", "area": "Catford", "present": false, "source": "Register name",
                           "reason": "source not read properly", "foundBy": "the search that found it"}],
            "checked": 10, "errors": 1, "falseGems": 2},
  "lessons": [{"id": "short-name", "date": "YYYY-MM-DD", "missed": "…", "why": "…", "foundBy": "…", "newSource": "…",
               "change": "one specific change", "status": "trying", "result": ""}],
  "focus": {"areas": ["Catford"], "sources": ["Register name"], "searches": ["a search worth trying"]}
}
```

7. Every significant miss gets a lesson. `focus` steers the daily runs for ten days, then lapses. Read earlier lessons in
   `scout/ledger.json`. Judge any marked `trying` for two audits or more: resend it with the same `id`, a `result` and the status
   `worked` or `dropped`. Start at most one new method change a week, and mark other ideas `proposed`.
8. In `report` give the share of your benchmark already listed, errors found, false gems, the weakest area and the one change.
   Call the share an estimate: it measures us against your search, not against everything happening in southeast London.
9. Save, test and push as the playbook says. Don't change the compiler: recommend, and tell Andy in your closing lines.
