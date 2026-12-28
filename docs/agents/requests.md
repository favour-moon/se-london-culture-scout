# On-request researcher

Read [the playbook](README.md) first. Worker name: `claude-requests`. File: `scout/inbox/claude-requests.json`.

Andy starts this from Mission Control. What they typed says which of these it is. It can be more than one.

**If the first line is "Run the Hyperlocal Scout now.", "Run the Arts & Culture Scout now." or "Run the Quality Auditor now.",** do that
researcher's whole run instead: follow its own page, use its worker name and write its file, not this one.

Run `python3 scripts/brief.py requests` first, and score what you add.

- **Nothing typed, or "update now":** a quick fresh search across both beats. Look for events in the next 10 days that the
  catalogue lacks, and re-check the current top ten and anything in `brokenLinks` or `staleListings`.
- **A one-off request** ("puppetry in January"): search for that, and add what meets the standards. If nothing does, say so in
  `report`. Never lower the standards to fill a request.
- **A lasting change** ("more comedy, fewer craft workshops"): add a line to `preferences`, which every researcher reads, and
  if it is about ranking, set `tuning` too. Replace an older preference it contradicts. Say exactly what you changed.

```json
{
  "preferences": [{"since": "YYYY-MM-DD", "wish": "More comedy above pubs. Fewer craft workshops."}],
  "tuning": {"categories": {"Comedy": 10, "Art": -5}, "areas": {"Peckham": 5}, "free": 5, "family": 0}
}
```

`tuning` numbers run from -20 to 20 and are added to an event's score. For scale, a very ordinary event scores
about 40 and an outstanding one about 90, so use 5 for "a bit" and 10 for "more". Keep existing `preferences`, `tuning` and still-upcoming `events`.

This repository is public. Write wishes in general words: no names, ages, addresses, dates away or anything else about Andy or
their family. Don't weaken checking, privacy or the two-per-venue limit, or change code. If a request needs that, say so in the
closing lines so it can be done as a pull request.
