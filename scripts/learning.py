"""Culture Scout's memory: what each source, search and audit has produced. Kept in scout/ledger.json."""
import datetime as dt
from collections import Counter
from urllib.parse import urlsplit
from editorial import norm, is_gem

NEIGHBOURHOODS = ["Honor Oak","Forest Hill","Catford","Sydenham","Brockley","Crofton Park","Nunhead","Peckham","East Dulwich","Dulwich","Camberwell","Deptford","Lewisham","Greenwich","Blackheath","Crystal Palace","Beckenham","West Norwood"]
ALIASES = {"honor oak park": "Honor Oak", "ladywell": "Lewisham", "hither green": "Lewisham", "kidbrooke": "Blackheath", "bellingham": "Catford", "new cross": "Deptford", "penge": "Crystal Palace", "gipsy hill": "Crystal Palace"}
ESTABLISHED = ["dulwich picture gallery", "horniman", "south london gallery", "greenwich theatre", "blackheath halls", "national maritime museum", "queen s house", "royal observatory", "cutty sark", "old royal naval college", "shakespeare s globe", "broadway theatre", "the albany", "up the creek"]
SHARED_HOSTS = ("eventbrite.", "tickettailor.", "wegottickets.", "designmynight.", "dice.fm", "ra.co", "meetup.", "facebook.", "instagram.", "southwark.gov.uk", "lewisham.gov.uk")
OUTCOMES = {"found", "nothing", "failed"}
text = lambda x, n=300: str(x or "").strip()[:n]
rows = lambda b, name: [x for x in b.get(name) or [] if isinstance(x, dict)] if isinstance(b.get(name), list) else []

def host(url):
    name = (urlsplit(str(url or "")).hostname or "").removeprefix("www.")
    return "" if any(h in name for h in SHARED_HOSTS) else name

def area_of(name):
    names = {norm(a): a for a in NEIGHBOURHOODS}
    return names.get(norm(name)) or ALIASES.get(norm(name))

def find_source(sources, name="", venue="", url=""):
    """Name first, then venue, then website. Ambiguous websites match nothing."""
    for wanted in (norm(name), norm(venue)):
        if not wanted: continue
        for s in sources:
            if wanted in (norm(s["name"]), norm(s.get("venue", ""))): return s["name"]
    site = host(url)
    same = [s["name"] for s in sources if site and host(s["url"]) == site]
    return same[0] if len(same) == 1 else None

def update(ledger, today, events, archive, sources, batches, crawled):
    """Fold today's research into the ledger. Safe to repeat: running it twice changes nothing."""
    old = ledger.get("sources", {})
    out = {"events": dict(ledger.get("events", {})), "sources": {}, "searches": dict(ledger.get("searches", {})), "areas": dict(ledger.get("areas", {})),
           "audits": dict(ledger.get("audits", {})), "lessons": dict(ledger.get("lessons", {})), "history": dict(ledger.get("history", {}))}
    for e in list(archive) + list(events):
        if not e.get("id") or not e.get("venue"): continue
        kept = out["events"].get(e["id"], {})
        found = e.get("foundBy") if e.get("foundBy") in ("discovery", "harvest", "audit") else kept.get("foundBy")
        out["events"][e["id"]] = {"source": find_source(sources, e.get("source"), e["venue"], e.get("sourceUrl")) or kept.get("source"),
            "firstSeen": kept.get("firstSeen") or e.get("addedAt") or today.isoformat(), "checked": max(kept.get("checked", ""), e.get("verifiedAt") or ""),
            "distinctive": is_gem(e.get("editorial")) if e.get("editorial") else kept.get("distinctive", False), "foundBy": found}
    reports = {r["name"]: r for r in crawled}
    for s in sources:
        kept = old.get(s["name"], {}); mine = [e for e in out["events"].values() if e["source"] == s["name"]]; r = reports.get(s["name"], {})
        out["sources"][s["name"]] = {"area": s["area"], "specialism": s.get("specialism") or s["category"], "firstSeen": kept.get("firstSeen", today.isoformat() if old else None),
            "lastSearched": kept.get("lastSearched"), "lastSuccess": max([kept.get("lastSuccess") or ""] + [e["checked"] for e in mine]) or None,
            "lastFailed": kept.get("lastFailed"), "verified": len(mine), "distinctive": sum(e["distinctive"] for e in mine),
            "machineReadable": True if r.get("events") else kept.get("machineReadable", False), "auditCatches": 0}
    for b in batches:
        when = str(b.get("researchedAt") or "")
        for c in rows(b, "coverage"):
            named = text(c.get("source"))
            hit = find_source(sources, named, "", c.get("url") or ("https://" + named.split()[0].split("/")[0] if "." in named else ""))
            if hit and when:
                s = out["sources"][hit]; s["lastSearched"] = max(s["lastSearched"] or "", when)
                if c.get("outcome") == "found": s["lastSuccess"] = max(s["lastSuccess"] or "", when)
                if c.get("outcome") == "failed": s["lastFailed"] = max(s["lastFailed"] or "", when)
        for q in rows(b, "searches"):
            if not q.get("query") or not when: continue
            k = norm(q["query"]); kept = out["searches"].get(k, {})
            if when >= kept.get("last", ""):
                out["searches"][k] = {"query": text(q["query"], 160), "area": area_of(q.get("area")), "last": when, "found": q["found"] if isinstance(q.get("found"), int) else 0}
            if area_of(q.get("area")): out["areas"][area_of(q["area"])] = max(out["areas"].get(area_of(q["area"]), ""), when)
        for x in rows(b, "lessons"):
            if x.get("id") and when >= out["lessons"].get(text(x["id"], 60), {}).get("updated", ""):
                out["lessons"][text(x["id"], 60)] = {**{k: text(x.get(k)) for k in ("date", "missed", "why", "foundBy", "newSource", "change", "status", "result")}, "updated": when}
        a = b.get("audit")
        if b.get("worker") == "claude-auditor" and isinstance(a, dict) and when:
            bench = [x for x in rows(a, "benchmark") if x.get("title") and isinstance(x.get("present"), bool)]
            number = lambda n: a[n] if isinstance(a.get(n), int) and a[n] >= 0 else None
            out["audits"][when] = {"benchmark": len(bench), "present": sum(x["present"] for x in bench), "checked": number("checked"), "errors": number("errors"), "falseGems": number("falseGems"),
                "missed": [{k: text(x.get(k), 160) for k in ("title", "venue", "area", "source", "reason", "foundBy")} for x in bench if not x["present"]]}
    for a in out["audits"].values():
        for m in a["missed"]:
            hit = find_source(sources, m.get("source"), m.get("venue"))
            if hit: out["sources"][hit]["auditCatches"] += 1
    for s in out["sources"].values(): s["needsInterpreting"] = not s["machineReadable"]
    out["searches"] = dict(sorted(out["searches"].items(), key=lambda kv: kv[1]["last"])[-300:])
    return out

def measures(ledger, today, events, picks):
    """The success measures. Recall is an estimate against the auditor's own search, not every event in the area."""
    since = lambda days: (today-dt.timedelta(days=days)).isoformat()
    areas = Counter(area_of(e["area"]) for e in events); venues = Counter(e["venue"] for e in events)
    slots = Counter((norm(e["venue"]), e["date"], (e.get("sessions") or [e])[0].get("startTime")) for e in events if e["date"] == e.get("endDate", e["date"]) and (e.get("sessions") or [e])[0].get("startTime"))
    known = [ledger["events"].get(e["id"], {}).get("foundBy") for e in events]; known = [k for k in known if k]
    audits = sorted(ledger["audits"].items()); last = audits[-1][1] if audits else {}
    share = lambda a, b: round(a/b, 2) if b else None
    return {"checkedEvents": sum((e.get("verifiedAt") or "") >= since(21) for e in events), "quirkyPicks": sum(bool(e.get("hiddenGem")) for e in picks),
        "establishedPicks": sum(any(v in norm(e["venue"]) for v in ESTABLISHED) for e in picks),
        "areasCovered": sum(1 for a in NEIGHBOURHOODS if areas[a]), "emptyAreas": [a for a in NEIGHBOURHOODS if not areas[a]],
        "venues": len(venues), "biggestVenueShare": share(max(venues.values(), default=0), len(events)), "categories": len({e["category"] for e in events}),
        "foundByDiscovery": share(sum(k != "harvest" for k in known), len(known)), "newSourcesThisWeek": sum((s["firstSeen"] or "") >= since(6) for s in ledger["sources"].values()),
        "possibleDuplicates": sum(n-1 for n in slots.values() if n > 1), "notScored": [e["title"] for e in events if not e.get("editorial")],
        "estimatedRecall": share(last.get("present", 0), last.get("benchmark", 0)), "auditErrorRate": share(last.get("errors") or 0, last.get("checked") or 0), "lastAudit": audits[-1][0] if audits else None,
        "updateDaysThisWeek": sum(since(6) <= d < today.isoformat() for d in ledger["history"]) + 1}

def remember(ledger, today, m):
    compact = {k: v for k, v in m.items() if k not in ("notScored", "emptyAreas", "lastAudit")}
    ledger["history"] = dict(sorted({**ledger["history"], today.isoformat(): compact}.items())[-400:])
    return ledger
