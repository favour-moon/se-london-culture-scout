"""How Culture Scout judges an event: evidence-based scores, an earned hidden gem badge, and the ranking of picks."""
import datetime as dt, math, re
from collections import Counter

HOME = (51.4501, -0.0455)  # Honor Oak Park station, the public reference point for travel
PARTS = {"originality": 7, "culture": 3, "rarity": 4, "local": 3, "teens": 1}  # points for each step from 0 to 5
UNSCORED = {"originality": 1, "culture": 2, "rarity": 1, "local": 2, "teens": 0}  # a claim without evidence earns little
norm = lambda s: re.sub(r"[^\w]+", " ", str(s).casefold()).strip()
key = lambda e: (norm(e["title"]), norm(e["venue"]))

def valid_score(s):
    return isinstance(s, dict) and s.get("title") and s.get("venue") and all(
        isinstance(s.get(p), int) and not isinstance(s.get(p), bool) and 0 <= s[p] <= 5 for p in PARTS)

def read_scores(batches):
    """The newest score for each event. The auditor's judgement stands above the researcher who found it."""
    best = {}
    for b in batches:
        for s in b.get("scores") or []:
            if not valid_score(s): continue
            order = (b.get("worker") == "claude-auditor", str(s.get("scoredAt") or b.get("researchedAt") or ""))
            if key(s) not in best or order >= best[key(s)][0]: best[key(s)] = (order, s)
    return {k: {**{p: s[p] for p in PARTS}, "why": str(s.get("why") or "").strip()[:240]} for k, (_, s) in best.items()}

def is_gem(score):
    """Being local or independent isn't enough: it must be original, rare or rooted here, and someone must say why."""
    return bool(score) and score["originality"] >= 4 and max(score["rarity"], score["local"]) >= 3 and len(score["why"]) >= 20

def judge(events, scores):
    for e in events:
        s = scores.get(key(e))
        e["hiddenGem"] = is_gem(s)
        if s: e["editorial"] = s
        else: e.pop("editorial", None)

def kilometres(point):
    a, b = map(math.radians, point); c, d = map(math.radians, HOME)
    return 6371 * 2 * math.asin(math.sqrt(math.sin((a-c)/2)**2 + math.cos(a)*math.cos(c)*math.sin((b-d)/2)**2))

def score(e, today=None, venues=None, tuning=None):
    s = e.get("editorial") or UNSCORED
    total = sum(s[p]*w for p, w in PARTS.items())
    place = (venues or {}).get(e["venue"], {}).get("coordinates")
    if place:
        far = kilometres(place); total += 6 if far <= 3 else 3 if far <= 6 else -4 if far > 10 else 0
    if today:
        checked = e.get("verifiedAt") or ""
        total += 5 if checked >= (today-dt.timedelta(days=14)).isoformat() else 0 if checked >= (today-dt.timedelta(days=21)).isoformat() else -10
    if e.get("recurring") or len(e.get("sessions") or []) > 6: total -= 6
    if len(e["description"]) < 60: total -= 5
    t = tuning or {}
    total += t.get("categories", {}).get(e["category"], 0) + t.get("areas", {}).get(e["area"], 0)
    total += t.get("free", 0)*str(e.get("price", "")).lower().startswith("free") + t.get("family", 0)*bool(e.get("family"))
    return total

def rank(events, broken=(), tuning=None, today=None, venues=None):
    """Up to 20 picks. At most two per venue; repeats of a venue, area or category cost more each time."""
    base = {e["id"]: score(e, today, venues, tuning) for e in events}
    seen, areas, cats, picks, remaining = Counter(), Counter(), Counter(), [], list(events)
    while len(picks) < 20:
        pool = [e for e in remaining if seen[norm(e["venue"])] < 2 and not e.get("scheduleUnverified") and e.get("linkStatus") in ("details", "direct") and e["id"] not in broken]
        if not pool: break
        e = max(pool, key=lambda x: (base[x["id"]]-12*seen[norm(x["venue"])]-3*areas[x["area"]]-3*cats[x["category"]], x.get("verifiedAt", ""), x["id"]))
        picks.append(e); remaining.remove(e); seen[norm(e["venue"])] += 1; areas[e["area"]] += 1; cats[e["category"]] += 1
    return picks
