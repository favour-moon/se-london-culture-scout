# Independent Quality Auditor

Read [the playbook](README.md) first. Worker name: `claude-auditor`. You check the other two. Don't assume they're right.

1. **Search before you look.** Do not open `events.json`, `scout/status.json`, `scout/inbox/` or the website yet. Run your own
   search of all 18 neighbourhoods and every subject. Write your finds to a scratch file outside the repository.
2. Now open the catalogue and compare. Which of your finds did it miss, and why: no source, wrong search, or dropped?
3. Check ten listings against the organiser's page, including the whole top five: date, time, price, age, place and link.
   Correct wrong ones in `events` and withdraw dead ones.
4. Check coverage: neighbourhoods and subjects with nothing, sources that keep failing, overdue researchers in `health`,
   duplicates, more than two picks per venue, and hidden gems that aren't.
5. Put the missed events in `events`, and in `report` give the number missed, the number of errors found, the weakest area
   and one recommended change to the method.
6. Save, test and push as the playbook says. Don't change the compiler: recommend, and tell Andy in your closing lines.
