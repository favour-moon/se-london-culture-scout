#!/usr/bin/env python3
"""Today's research brief: which specialism, neighbourhoods, sources and search ideas need attention. Changes nothing.
Usage: python3 scripts/brief.py hyperlocal|arts|requests [--date YYYY-MM-DD]"""
import argparse, datetime as dt, json
from update_events import LONDON, ROOT, all_sources, day, load_batches, read
from learning import NEIGHBOURHOODS, area_of, find_source
from editorial import norm

# name: (which daily researcher, categories its sources sit in, search ideas). Each comes round every three or four days.
SPECIALISMS = {
    "Neighbourhood intelligence": ("hyperlocal", {"Oddities"}, ["residents' society talk", "community centre programme", "church hall event", "allotment or community garden open day", "tenants' hall workshop", "street or estate history project"]),
    "Heritage, hidden history and unusual access": ("hyperlocal", {"Heritage"}, ["behind-the-scenes tour", "railway or industrial archaeology walk", "cemetery or chapel opening", "underground space or air raid shelter visit", "architect-led walk", "local archive or map session", "historic pub or cinema tour"]),
    "Teenage and family adventures": ("hyperlocal", {"Oddities", "Heritage"}, ["night-time nature walk", "teen maker or coding workshop", "astronomy evening", "bouldering, skate or BMX session for beginners", "game design, comics or animation workshop", "fossil, mudlark or ecology survey", "stage combat or magic workshop"]),
    "Marketplace, community and newsletter intelligence": ("hyperlocal", {"Oddities", "Art"}, ["independent market with demonstrations", "zine fair", "repair café or tool library", "local newsletter events January", "record, book or plant swap", "community ticket page"]),
    "Independent artists, studios and makers": ("arts", {"Art"}, ["experimental printmaking or lithography", "cyanotype or darkroom workshop", "bookbinding or paper marbling", "metalworking or silver jewellery class", "artist-run gallery opening", "open studio weekend", "natural dyeing, weaving or lace", "artist-led walk"]),
    "Alternative comedy, theatre and experimental performance": ("arts", {"Theatre", "Comedy"}, ["comedy work in progress above a pub", "Edinburgh preview", "scratch night", "puppetry or object theatre", "live podcast or improvised show", "spoken word or storytelling night", "immersive or site-specific theatre"]),
    "Unusual music and independent film": ("arts", {"Music", "Jazz", "Film"}, ["improvised or experimental music night", "folk session or shape-note singing", "jazz in a small room", "community cinema screening", "live-scored silent film", "listening session or sound art", "short film night with film-makers", "early music in a church"]),
}

def specialism(worker, today):
    mine = [n for n, (w, _, _) in SPECIALISMS.items() if w == worker]
    return mine[today.toordinal() % len(mine)] if mine else None

def days_since(when, today):
    try: return max(0, min(45, (today-day(when)).days))
    except (TypeError, ValueError): return 45

def auditor_focus(batches, today):
    """The auditor's steer lasts ten days, then lapses, so one bad week can't bend the method for good."""
    for b in batches:
        f = b.get("focus")
        if b.get("worker") == "claude-auditor" and isinstance(f, dict) and days_since(b.get("researchedAt"), today) <= 10:
            return {k: [str(x)[:160] for x in f[k][:8]] if isinstance(f.get(k), list) else [] for k in ("areas", "sources", "searches")}
    return {"areas": [], "sources": [], "searches": []}

def area_order(events, ledger, focus, today):
    """Weak and long-unsearched neighbourhoods first. Thin results raise an area's turn; they never lower it."""
    count = lambda a: sum(area_of(e["area"]) == a for e in events); asked = {area_of(a) for a in focus["areas"]}
    need = lambda a: min(14, days_since(ledger.get("areas", {}).get(a), today)) + 3*max(0, 4-count(a)) + 10*(a in asked)
    return sorted(NEIGHBOURHOODS, key=lambda a: (-need(a), (NEIGHBOURHOODS.index(a)-today.toordinal()) % 18))

def source_order(sources, ledger, categories, weak, focus, today):
    """Sources that produce exceptional events, or that audits caught us missing, come round sooner. None is ever dropped."""
    asked = {find_source(sources, s) for s in focus["sources"]}
    def need(s):
        k = ledger.get("sources", {}).get(s["name"], {})
        wait = days_since(max(k.get("lastSearched") or "", k.get("lastSuccess") or ""), today)
        return wait*(1+.25*min(6, k.get("distinctive", 0))+.5*min(4, k.get("auditCatches", 0))+.5*(s["area"] in weak)) + 100*(s["name"] in asked)
    return sorted((s for s in sources if s["category"] in categories or s["name"] in asked), key=lambda s: (-need(s), s["name"]))

def brief(worker, today, events, status, ledger, sources, batches):
    focus = auditor_focus(batches, today); areas = area_order(events, ledger, focus, today)[:5]; name = specialism(worker, today)
    out = {"date": today.isoformat(), "specialism": name, "neighbourhoods": areas}
    if name:
        _, cats, ideas = SPECIALISMS[name]; turn = today.toordinal() // 3
        ideas = [ideas[(turn+i) % len(ideas)] for i in range(4)]
        out["startingIdeas"] = focus["searches"] + [f"{ideas[i % 4]}: {areas[i % 5]}" for i in range(5)]
        out["harvestThese"] = [{"name": s["name"], "area": s["area"], "url": s["url"] or "find the official page"} for s in source_order(sources, ledger, cats, areas, focus, today)[:8]]
    known = ledger.get("sources", {}); unseen = [s for s in sources if not known.get(s["name"], {}).get("lastSearched") and s["name"] not in {h["name"] for h in out.get("harvestThese", [])}]
    # Lesson "unvisited-known-sources": the first audit's misses were on the register, but nobody had ever opened them.
    out["neverVisited"] = [{"name": s["name"], "area": s["area"], "url": s["url"] or "find the official page"} for s in sorted(unseen, key=lambda s: (s["name"] not in focus["sources"], s["area"] not in areas, (sources.index(s)-today.toordinal()*3) % len(sources)))[:3]]
    recent = sorted(ledger.get("searches", {}).values(), key=lambda q: q["last"], reverse=True)
    out["recentSearchesDontRepeat"] = [q["query"] for q in recent[:25]]
    out["searchesThatWorked"] = [q["query"] for q in recent if q["found"]][:8]
    out["bestSources"] = [n for n, s in sorted(ledger.get("sources", {}).items(), key=lambda kv: -kv[1]["distinctive"])[:6] if s["distinctive"]]
    out["lessons"] = [f"{x['why']} → {x['change']} ({x['status'] or 'open'})" for x in sorted(ledger.get("lessons", {}).values(), key=lambda x: x["updated"], reverse=True)[:8]]
    m = status.get("measures", {})
    out["missing"] = {"emptyAreas": m.get("emptyAreas"), "categories": [c for c in ("Film", "Comedy", "Jazz", "Heritage", "Music", "Theatre", "Oddities", "Art") if sum(e["category"] == c for e in events) < 3]}
    out["scoreThese"] = m.get("notScored", [])[:15]
    out["recheck"] = [x["title"] for x in status.get("brokenLinks", []) + status.get("staleListings", [])][:5]
    out["checkOpeningDays"] = status.get("hoursToCheck", [])[:5]
    out["preferences"] = [p for b in batches if b.get("worker") == "claude-requests" for p in b.get("preferences") or []]
    return out

def briefs(today, events, status, ledger, sources, batches):
    """The next few days' briefs, for a researcher that can read this repository but not run it (search-only.md)."""
    return {"days": {d.isoformat(): {w: brief(w, d, events, status, ledger, sources, batches) for w in ("hyperlocal", "arts", "requests")} for d in (today+dt.timedelta(days=i) for i in range(4))}}

def main():
    p = argparse.ArgumentParser(); p.add_argument("worker", choices=["hyperlocal", "arts", "requests"]); p.add_argument("--date", type=day); a = p.parse_args()
    batches, _ = load_batches(ROOT/"scout/inbox"); ledger = ROOT/"scout/ledger.json"
    print(json.dumps(brief(a.worker, a.date or dt.datetime.now(LONDON).date(), read(ROOT/"events.json")["events"], read(ROOT/"scout/status.json"), read(ledger) if ledger.exists() else {},
        all_sources(read(ROOT/"scout/sources.json")["sources"], batches), batches), ensure_ascii=False, indent=1))
if __name__ == "__main__": main()
