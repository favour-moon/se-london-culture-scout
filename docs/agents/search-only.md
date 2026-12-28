# When you can search but not run anything

Mission Control starts the researchers this way on Codex: a live web search and nothing else. You can't run a script, open a
file or push. Everything you need from the repository is in the message, and Mission Control sends your answer to the publisher.

- Follow [the playbook](README.md) and your own researcher's page, except the steps about branches, scripts, tests and commits.
- Today's brief is in the message, so don't ask for `brief.py`. `alreadyListed` holds the titles and venues on the website: use the
  same wording for those, and don't send one back unless something about it has changed.
- Open the organiser's own page for every event. If you can't open it, leave the event out.
- Answer with one JSON object in the playbook's file format, and nothing else: no introduction, no code fence, no comments.
- Send **only what this search found or changed**. The publisher adds it to what is already there, so leaving something out never
  deletes it. To take a listing down, use `withdraw`.
- Always include `coverage`, `searches`, `events` (an empty list is fine) and `report`. Leave out `worker` and `researchedAt`:
  Mission Control fills them in.
- Six events you have checked are worth more than twenty you haven't.

**The Auditor works in two messages.** The first asks for the benchmark alone, before you have seen the catalogue: answer with
`{"benchmark": [{"title", "venue", "area", "date", "url", "source", "foundBy"}]}`. The second gives you the catalogue and asks for
the audit itself.
