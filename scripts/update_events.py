#!/usr/bin/env python3
"""Key-free, deterministic Culture Scout catalogue compiler and structured web crawler."""
import argparse, concurrent.futures, datetime as dt, hashlib, html, json, re, urllib.request, urllib.error, urllib.robotparser
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from zoneinfo import ZoneInfo
from editorial import judge, norm, rank, read_scores
from learning import measures, remember, update

ROOT = Path(__file__).resolve().parents[1]
LONDON = ZoneInfo("Europe/London")
CATEGORIES = {"Art","Comedy","Theatre","Music","Jazz","Heritage","Oddities","Film"}
AGENT = "CultureScout/2.0 (+https://favour-moon.github.io/se-london-culture-scout/)"
def read(path): return json.loads(path.read_text(encoding="utf-8"))
def write(path, data):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    tmp.replace(path)
def identity(e): return (norm(e["title"]),norm(e["venue"]))
def day(s): return dt.date.fromisoformat(s)
def load_batches(folder):
    """One unreadable or malformed research file must never stop everyone else's work being published."""
    batches,problems=[],[]
    for path in sorted(folder.glob("*.json")):
        try:
            batch=read(path)
            if not isinstance(batch,dict) or not isinstance(batch.get("events",[]),list): raise ValueError("not a research batch")
            batches.append(batch)
        except (ValueError,OSError) as error: problems.append({"file":path.name,"problem":str(error)[:200]})
    return batches,problems
def valid_url(s):
    try: return urlsplit(s).scheme=="https" and bool(urlsplit(s).hostname)
    except (TypeError,ValueError): return False
def clean_text(s): return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]*>"," ",str(s or "")))).strip()
def session_key(s): return s["date"],s.get("startTime","")
def valid_time(s): return isinstance(s,str) and bool(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",s))
def check(raw,today,until):
    if not isinstance(raw,dict): return None
    e=dict(raw)
    if not all(isinstance(e.get(k),str) and e[k].strip() for k in ("title","venue","area","description","date","url","sourceUrl")): return None
    if e.get("category") not in CATEGORIES or not valid_url(e["url"]) or not valid_url(e["sourceUrl"]): return None
    if e.get("availability") in ("sold_out","cancelled","postponed") or e.get("linkStatus")=="unverified": return None
    try:
        start,end=day(e["date"]),day(e.get("endDate",e["date"]))
        if end<start: return None
        if e.get("sessions"):
            sessions={}
            for s in e["sessions"]:
                d=day(s["date"])
                if d>=today:
                    ss={"date":d.isoformat()}
                    for k in ("startTime","endTime"):
                        if valid_time(s.get(k)): ss[k]=s[k]
                    sessions[session_key(ss)]=ss
            if not sessions or min(s[0] for s in sessions)>until.isoformat(): return None
            e["sessions"]=sorted(sessions.values(),key=session_key)
            e["date"]=e["sessions"][0]["date"]; e["endDate"]=e["sessions"][-1]["date"]
            e.pop("startTime",None)
            e.pop("endTime",None)
            e.pop("openDays",None)
            e.pop("scheduleUnverified",None)
        elif end<today or start>until: return None
    except (TypeError,ValueError,KeyError): return None
    e.setdefault("id","scout-"+hashlib.sha256("|".join(identity(e)).encode()).hexdigest()[:16])
    e.setdefault("price","Check organiser")
    e.setdefault("note","Check organiser for age guidance and ticket availability.")
    e.setdefault("imageKind","category")
    e.setdefault("family",False)
    e.setdefault("hiddenGem",False)
    e.setdefault("linkStatus","details")
    return e
HOURS=("openDays","closedDates","extraOpenDates")
def dates_only(v):
    found=set()
    for x in v if isinstance(v,list) else []:
        try: found.add(day(x).isoformat())
        except (TypeError,ValueError): pass
    return sorted(found)
def good_hours(h):
    """Opening days as the site counts them: 0 is Sunday. None when unusable."""
    if not isinstance(h,dict): return None
    try: day(h["checkedAt"])
    except (KeyError,TypeError,ValueError): return None
    out={"checkedAt":h["checkedAt"],"closedDates":dates_only(h.get("closedDates")),"extraOpenDates":dates_only(h.get("extraOpenDates"))}
    days=h.get("openDays")
    if isinstance(days,list) and days and all(type(d) is int and 0<=d<=6 for d in days): out["openDays"]=sorted(set(days))
    return out
def own_hours(e):
    """Undo the last compile's venue hours, so a venue's changed hours always apply afresh."""
    if "ownHours" not in e: return e
    e=dict(e); own=e.pop("ownHours")
    for k in (*HOURS,"scheduleUnverified"): e.pop(k,None)
    if isinstance(own,dict): e.update(own)
    return e
def apply_hours(events,venues,today,until):
    """A show listed as a run of dates is open only when its venue is. Returns runs whose opening days need checking."""
    unsure=[]
    for e in events:
        if e.get("sessions") or e.get("endDate",e["date"])==e["date"]: continue
        e["ownHours"]={k:e[k] for k in (*HOURS,"scheduleUnverified") if k in e}
        h=good_hours(venues.get(e["venue"],{}).get("hours")) or {}
        extra=set(dates_only(e.get("extraOpenDates"))); closed=set(dates_only(e.get("closedDates")))|(set(h.get("closedDates",[]))-extra)
        if not e.get("openDays") and h.get("openDays"):
            e["openDays"]=h["openDays"]; e.pop("scheduleUnverified",None)
        extra|=set(h.get("extraOpenDates",[]))-closed
        # Almost everywhere shuts on Christmas Day. Assume so unless the organiser says otherwise.
        closed|={x for x in (f"{y}-12-25" for y in range(day(e["date"]).year,day(e["endDate"]).year+1)) if e["date"]<=x<=e["endDate"]}-extra
        e["closedDates"]=sorted(closed)
        if extra: e["extraOpenDates"]=sorted(extra)
        long=(day(e["endDate"])-day(e["date"])).days>13
        if long and not e.get("openDays"): e["scheduleUnverified"]=True # never claim a long run is open every day without evidence
        if long and (not e.get("openDays") or (h.get("checkedAt") or e.get("verifiedAt") or "")<(today-dt.timedelta(days=30)).isoformat()): unsure.append({"title":e["title"],"venue":e["venue"]})
    return unsure
def explicit(e):
    if e.get("sessions"): return e["sessions"]
    if e["date"]==e.get("endDate",e["date"]):
        return [{k:e[k] for k in ("date","startTime","endTime") if k in e}]
    return None
def merge(old,new):
    # Preserve stable IDs (saved events), reviewed imagery and precise editorial metadata.
    a,b=explicit(old),explicit(new)
    oldstamp=old.get("verifiedAt",""); newstamp=new.get("verifiedAt","")
    prefer_new = newstamp>=oldstamp and (new.get("origin")!="structured" or old.get("origin")=="structured")
    result={**old,**new} if prefer_new else {**new,**old}
    result["id"]=old["id"]
    for k in ("imageUrl","imageAlt","imageKind","imageCaption","imageCredit","imageSourceUrl","imageVerifiedAt"):
        if old.get("imageKind") in ("event","venue") and new.get("imageKind") not in ("event","venue") and k in old: result[k]=old[k]
    complete=(b if prefer_new and new.get("sessionsComplete") else a if not prefer_new and old.get("sessionsComplete") else None)
    if complete is not None:
        # The newest check lists every date, so dates the organiser has dropped must go.
        result["sessions"]=complete
        result["date"]=complete[0]["date"]; result["endDate"]=complete[-1]["date"]
    elif a is not None and b is not None:
        sessions={session_key(s):s for s in a+b}
        # If a date has a timed listing, discard the less precise duplicate.
        timed={s["date"] for s in sessions.values() if s.get("startTime")}
        result["sessions"]=sorted((s for s in sessions.values() if s.get("startTime") or s["date"] not in timed),key=session_key)
        result["date"]=result["sessions"][0]["date"]; result["endDate"]=result["sessions"][-1]["date"]
        for k in ("startTime","endTime","openDays","scheduleUnverified"): result.pop(k,None)
    elif a is None and b is None and not prefer_new:
        result["date"]=old["date"]; result["endDate"]=old.get("endDate",old["date"])
    return result
def read_tuning(batches):
    """Andy's lasting changes to how picks are chosen. Small, bounded nudges: they can't override the venue limit or checks."""
    for b in batches:
        if b.get("worker")!="claude-requests" or not isinstance(b.get("tuning"),dict): continue
        t=b["tuning"]
        nudge=lambda v: max(-20,min(20,v)) if isinstance(v,(int,float)) and not isinstance(v,bool) else 0
        table=lambda name: {str(k):nudge(v) for k,v in t[name].items()} if isinstance(t.get(name),dict) else {}
        return {"categories":table("categories"),"areas":table("areas"),"free":nudge(t.get("free")),"family":nudge(t.get("family"))}
    return {"categories":{},"areas":{},"free":0,"family":0}

class Page(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.links=[]; self.objects=[]; self.script=None; self.blocks=[]; self.block=None
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=="a" and attrs.get("href"): self.links.append(attrs["href"])
        if tag=="script" and attrs.get("type","").lower()=="application/ld+json": self.script=[]
        if tag in ("h1","h2","h3","h4","p","time") and self.block is None: self.block=(tag,[])
    def handle_data(self,data):
        if self.script is not None: self.script.append(data)
        elif self.block is not None: self.block[1].append(data)
    def handle_endtag(self,tag):
        if self.block is not None and tag==self.block[0]:
            self.blocks.append((tag,clean_text(" ".join(self.block[1])))); self.block=None
        if tag=="script" and self.script is not None:
            try: self.objects.append(json.loads("".join(self.script)))
            except (ValueError,TypeError): pass
            self.script=None
def walk(x):
    if isinstance(x,list):
        for v in x: yield from walk(v)
    elif isinstance(x,dict):
        types=x.get("@type",[]); types=[types] if isinstance(types,str) else types
        if any(isinstance(t,str) and t.split("/")[-1].endswith("Event") and t.split("/")[-1] not in ("EventSeries","BroadcastEvent") for t in types): yield x
        for v in x.values():
            if isinstance(v,(dict,list)): yield from walk(v)
def parse_stamp(x):
    if not isinstance(x,str): raise ValueError("Missing timestamp")
    if len(x)==10: return day(x).isoformat(),None
    d=dt.datetime.fromisoformat(x.replace("Z","+00:00"))
    if d.tzinfo: d=d.astimezone(LONDON)
    return d.date().isoformat(),d.strftime("%H:%M")
def structured(raw,source,page_url,today,until):
    # Never infer dates from page text, nor admission or age from category.
    try:
        status=str(raw.get("eventStatus",""))
        if any(s in status for s in ("Cancelled","Postponed","Rescheduled","MovedOnline")): return None
        location=raw.get("location")
        if not isinstance(location,dict) or str(location.get("@type"))=="VirtualLocation": return None
        date,time=parse_stamp(raw.get("startDate"))
        end,finish=parse_stamp(raw.get("endDate") or raw["startDate"])
        if end!=date: return None # a date range is not evidence of individual sessions
        link=urljoin(page_url,raw.get("url") or page_url)
        if urlsplit(link).hostname!=urlsplit(page_url).hostname: return None
        if link.rstrip("/")==source["url"].rstrip("/"): return None # index isn't a detail page
        offers=raw.get("offers",[]); offers=[offers] if isinstance(offers,dict) else offers
        if offers and all(isinstance(o,dict) and str(o.get("availability","")).endswith("SoldOut") for o in offers): return None
        if not raw.get("name") or not raw.get("description"): return None
        e={"title":clean_text(raw["name"]),"date":date,"venue":source["venue"],"area":source["area"],"category":source["category"],"description":clean_text(raw["description"])[:360],"url":link,"sourceUrl":link,"verifiedAt":today.isoformat(),"origin":"structured","note":"Organiser event metadata; check age guidance and availability.","price":"Check organiser"}
        if time: e["startTime"]=time
        if finish and finish>str(time): e["endTime"]=finish
        if raw.get("isAccessibleForFree") is True: e["price"]="Free"
        return check(e,today,until)
    except (ValueError,TypeError,KeyError,AttributeError): return None
def plain_date(value):
    # Explicit year required, including abbreviated month names.
    value=re.sub(r"(\d)(?:st|nd|rd|th)\b",r"\1",value)
    for fmt in ("%d %B %Y","%d %b %Y"):
        try: return dt.datetime.strptime(value,fmt).date().isoformat()
        except ValueError: pass
    raise ValueError("unrecognised date")
def adapted(page,source,url,today,until):
    """Only known page patterns, never infer a show from an arbitrary dated paragraph."""
    host=urlsplit(url).hostname or ""
    if host not in ("www.creeksidecentre.org.uk","www.blackheathhalls.com"): return None
    if url.rstrip("/")==source["url"].rstrip("/"): return None
    headings=[i for i,(tag,value) in enumerate(page.blocks) if tag=="h1" and value]
    if len(headings)!=1: return None
    idx=headings[0]; title=page.blocks[idx][1]; surrounding=page.blocks[max(0,idx-5):idx+12]
    body=" ".join(v for _,v in surrounding)
    if re.search(r"sold out|cancelled|postponed|voucher",title+" "+body,re.I): return None
    date_pattern=r"(\d{1,2}(?:st|nd|rd|th)? [A-Za-z]{3,9} 20\d{2})"
    if host=="www.creeksidecentre.org.uk":
        m=re.search(r"\s+-\s+(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday) "+date_pattern+r"$", title)
        if not m: return None
        title=title[:m.start()].strip(); date=plain_date(m.group(1))
        times=re.search(r"(\d{1,2}:\d{2})\s*[-–]\s*(\d{1,2}:\d{2})",body)
        start=times.group(1).zfill(5) if times else None
        finish=times.group(2).zfill(5) if times else None
    else:
        matches=list(re.finditer(date_pattern+r",?\s+(\d{1,2})(?:[.:](\d{2}))?\s*(am|pm)",body,re.I))
        if len({m.group(0) for m in matches})!=1: return None
        m=matches[0]; date=plain_date(m.group(1))
        hour=int(m.group(2))%12+(12 if m.group(4).lower()=="pm" else 0)
        start=f"{hour:02}:{int(m.group(3) or 0):02}"; finish=None
    paragraphs=[v for tag,v in page.blocks[idx+1:idx+12] if tag=="p" and len(v)>70]
    if not paragraphs: return None
    e={"title":title,"date":date,"venue":source["venue"],"area":source["area"],"category":source["category"],"description":paragraphs[0][:300],"url":url,"sourceUrl":url,"verifiedAt":today.isoformat(),"origin":"structured","note":"Organiser event page; confirm age guidance, price and booking availability.","price":"Check organiser"}
    if start: e["startTime"]=start
    if finish: e["endTime"]=finish
    return check(e,today,until)
def crawl(source,today,until):
    report={"name":source["name"],"area":source["area"],"worker":source["worker"],"url":source["url"],"pages":0,"events":0,"status":"manual research"}
    if not source.get("crawl"): return [],report
    found=[]
    try:
        domain=urlsplit(source["url"]); robot=urllib.robotparser.RobotFileParser()
        req=urllib.request.Request(urlunsplit((domain.scheme,domain.netloc,"/robots.txt","","")),headers={"User-Agent":AGENT})
        try:
            with urllib.request.urlopen(req,timeout=8) as r: robot.parse(r.read(200000).decode("utf-8","replace").splitlines())
        except urllib.error.HTTPError as e:
            if e.code!=404: raise
            robot.parse([])
        def fetch(url):
            if not robot.can_fetch(AGENT,url): raise ValueError("robots denied")
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":AGENT}),timeout=10) as r:
                if urlsplit(r.geturl()).hostname!=domain.hostname: raise ValueError("redirected outside source")
                data=r.read(2_000_000).decode("utf-8","replace")
            parser=Page(); parser.feed(data); report["pages"]+=1
            before=len(found)
            for obj in parser.objects:
                for raw in walk(obj):
                    e=structured(raw,source,url,today,until)
                    if e: found.append(e)
            if len(found)==before:
                try:
                    candidate=adapted(parser,source,url,today,until)
                    if candidate: found.append(candidate)
                except (ValueError,TypeError): pass
            return parser
        first=fetch(source["url"])
        links=[]
        for href in first.links:
            u=urljoin(source["url"],href); p=urlsplit(u)
            if p.scheme=="https" and p.hostname==domain.hostname and re.search(r"/(?:events?|whats-on|exhibitions|shows|performances)/[^/]+",p.path) and not re.search(r"\.(?:jpg|pdf|png|svg)$",p.path,re.I):
                u=urlunsplit((p.scheme,p.netloc,p.path,p.query,""))
                if u not in links and u.rstrip("/")!=source["url"].rstrip("/"): links.append(u)
        for link in links[:12]:
            try: fetch(link)
            except Exception: report["detailErrors"]=report.get("detailErrors",0)+1
        report["status"]="parsed" if found else "no eligible structured events; editorial search needed"
    except Exception as e: report["status"]="fetch failed: "+type(e).__name__
    report["events"]=len(found); return found,report
WORKERS={"claude-hyperlocal":2,"claude-arts":2,"claude-auditor":8} # days before a missing run is reported
def withdrawn(batches):
    """Listings a researcher has found cancelled, wrong or sold out: {identity: date of that check}."""
    found={}
    for b in batches:
        for w in b.get("withdraw") or []:
            if isinstance(w,dict) and w.get("title") and w.get("venue") and w.get("reason"): found[identity(w)]=max(str(b.get("researchedAt","")),found.get(identity(w),""))
    return found
def research_health(batches,today):
    last={}; by={b.get("worker"):b["by"] for b in batches if b.get("by") in ("codex","claude")}
    for b in batches:
        try: last[b.get("worker")]=max(day(b["researchedAt"]),last.get(b.get("worker"),dt.date.min))
        except (KeyError,TypeError,ValueError): pass
    return [{"worker":w,"lastRun":last[w].isoformat() if w in last else None,"by":by.get(w,"claude"),"overdue":w not in last or (today-last[w]).days>limit} for w,limit in WORKERS.items()]
def all_sources(register,batches):
    """The register plus sources researchers have discovered. New ones are never crawled until reviewed."""
    sources=[dict(s) for s in register]; known={norm(s["name"]) for s in register}
    unresolved={norm(s["name"]):s for s in sources if not s.get("url")}
    for b in batches:
        for s in b.get("newSources") or []:
            if isinstance(s,dict) and s.get("name") and valid_url(s.get("url")) and s.get("area") and s.get("category") in CATEGORIES and norm(s["name"]) in unresolved:
                unresolved.pop(norm(s["name"]))["url"]=s["url"] # a researcher has found a named lead's official page
            elif isinstance(s,dict) and s.get("name") and valid_url(s.get("url")) and s.get("area") and s.get("category") in CATEGORIES and norm(s["name"]) not in known:
                known.add(norm(s["name"]))
                sources.append({"name":s["name"],"area":s["area"],"worker":s.get("worker","claude"),"category":s["category"],"url":s["url"],"crawl":False,"venue":s.get("venue",s["name"]),**({"specialism":str(s["specialism"])[:80]} if s.get("specialism") else {})})
    return sources
def all_venues(previous,fixed,batches):
    venues={**previous,**fixed}
    for name,v in previous.items():
        a,b=((x.get("hours") or {}).get("checkedAt","") for x in (v,venues[name]))
        if a>b: venues[name]={**venues[name],"hours":v["hours"]}
    for b in batches:
        for name,v in (b.get("venues") or {}).items():
            c=v.get("coordinates") if isinstance(v,dict) else None
            h=good_hours(v.get("hours")) if isinstance(v,dict) else None
            if h and name in venues and h["checkedAt"]>=str((venues[name].get("hours") or {}).get("checkedAt","")): venues[name]={**venues[name],"hours":h}
            if name not in venues and isinstance(c,list) and len(c)==2 and all(isinstance(x,(int,float)) for x in c) and 51.2<c[0]<51.8 and -0.6<c[1]<0.4 and v.get("address"): venues[name]={"coordinates":c,"address":v["address"],**({"hours":h} if h else {})}
    return venues
def broken_links(events):
    """Only a definite 'gone' counts: many venues block automated checks."""
    def gone(e):
        try:
            with urllib.request.urlopen(urllib.request.Request(e["url"],headers={"User-Agent":AGENT}),timeout=10): return None
        except urllib.error.HTTPError as error: return e if error.code in (404,410) else None
        except Exception: return None
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool: return [e for e in pool.map(gone,events) if e]
def compile_catalogue(today,previous,batches,crawled,coverage,fixed_venues=None,problems=(),check_links=False,ledger=None,archive=(),sources=()):
    until=today+dt.timedelta(days=20); records={}; rejected=0
    inputs=[("existing",previous.get("events",[]))]+[(b.get("worker","editorial"),b.get("events",[])) for b in batches]+[("crawler",crawled)]
    for label,items in inputs:
        for raw in items:
            e=check(own_hours(raw) if isinstance(raw,dict) else raw,today,until)
            if not e: rejected+=1; continue
            k=identity(e)
            if k in records: records[k]=merge(records[k],e)
            else: records[k]=e
    gone=withdrawn(batches)
    records={k:e for k,e in records.items() if not (k in gone and gone[k]>=e.get("verifiedAt",""))}
    events=sorted(records.values(),key=lambda e:(e["date"],e["title"]))
    broken=broken_links(events) if check_links else []
    oldkeys={identity(e) for e in previous.get("events",[]) if isinstance(e,dict) and "title" in e and "venue" in e}
    judge(events,read_scores(batches)); venues=all_venues(previous.get("venues",{}),fixed_venues or {},batches)
    unsure=apply_hours(events,venues,today,until)
    picks=rank(events,{e["id"] for e in broken},read_tuning(batches),today,venues); pickids={e["id"]:i+1 for i,e in enumerate(picks)}
    for e in events:
        e["editorRank"]=pickids.get(e["id"])
        if identity(e) not in oldkeys: e["addedAt"]=today.isoformat()
        e["newThisEdition"]=e.get("addedAt")==today.isoformat()
    quirky=sum(bool(e.get("hiddenGem")) for e in picks)
    memory=update(ledger or {},today,events,archive,sources,batches,coverage); measured=measures(memory,today,events,picks); remember(memory,today,measured)
    status={"updated":today.isoformat(),"windowEnd":until.isoformat(),"catalogueCount":len(events),"newCount":sum(e["newThisEdition"] for e in events),"filteredInputRecords":rejected,"top20Count":len(picks),"top20HiddenGems":quirky,"qualityTargetMet":len(picks)==20 and quirky>=10,"measures":measured,"areas":dict(Counter(e["area"] for e in events)),"categories":dict(Counter(e["category"] for e in events)),"health":research_health(batches,today),"batchProblems":list(problems),"brokenLinks":[{"title":e["title"],"url":e["url"]} for e in broken],"staleListings":[{"title":e["title"],"verifiedAt":e.get("verifiedAt")} for e in events if (e.get("verifiedAt") or "")<(today-dt.timedelta(days=21)).isoformat()],"hoursToCheck":unsure,"withdrawn":len(gone),"sources":coverage,"editorialBatches":[{"worker":b.get("worker"),"researchedAt":b.get("researchedAt"),"count":len(b.get("events",[])),"report":str(b.get("report") or "")[:600],"coverage":b.get("coverage",[])} for b in batches]}
    data={**previous,"venues":venues,"issue":today.strftime("%d %B %Y")+" · SE London Culture Scout","range":f"{today:%d %B %Y} – {until:%d %B %Y}","notice":f"Rolling 21-day catalogue compiled {today:%d %B}. {len(events)} unique productions; {quirky} hidden gems among {len(picks)} editor picks. Older entries retain their original verification dates. Check organiser for opening days, ticket availability and ages. Not every local source is machine-readable.","events":events,"editorPicks":[e["id"] for e in picks],"updatedAt":today.isoformat(),"compiledAt":dt.datetime.now(dt.timezone.utc).isoformat()}
    if ledger is not None: ledger.clear(); ledger.update(memory)
    return data,status
def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--date",type=day);parser.add_argument("--offline",action="store_true");args=parser.parse_args()
    today=args.date or dt.datetime.now(LONDON).date(); until=today+dt.timedelta(days=20)
    previous=read(ROOT/"events.json"); batches,problems=load_batches(ROOT/"scout/inbox")
    sources=all_sources(read(ROOT/"scout/sources.json")["sources"],batches); venue_file=ROOT/"scout/venues.json"; fixed=read(venue_file) if venue_file.exists() else {}; found=[]; coverage=[]
    if not args.offline:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            for items,report in pool.map(lambda s:crawl(s,today,until),sources):
                found.extend(items);coverage.append(report)
    else: coverage=[{"name":s["name"],"area":s["area"],"url":s["url"],"worker":s["worker"],"status":"not fetched (offline)","events":0} for s in sources]
    archive_path=ROOT/"research-archive.json"; ledger_path=ROOT/"scout/ledger.json"
    archive=read(archive_path) if archive_path.exists() else {"pastEvents":[]}
    ledger=read(ledger_path) if ledger_path.exists() else {}
    output,status=compile_catalogue(today,previous,batches,found,coverage,fixed,problems,check_links=not args.offline,ledger=ledger,archive=archive.get("pastEvents",[]),sources=sources)
    archive_entries={(norm(e.get("title","")),norm(e.get("venue","")),e.get("date")):e for e in archive.get("pastEvents",[])}
    for e in previous.get("events",[]):
        if e.get("date") and e.get("endDate",e["date"])<today.isoformat():
            archive_entries[(norm(e.get("title","")),norm(e.get("venue","")),e.get("date"))]=e
    archive["pastEvents"]=sorted(archive_entries.values(),key=lambda e:e.get("date",""),reverse=True)
    write(archive_path,archive)
    write(ROOT/"events.json",output);write(ROOT/"scout/status.json",status);write(ledger_path,ledger)
    from brief import briefs  # brief.py imports this file
    write(ROOT/"scout/briefs.json",briefs(today,output["events"],status,ledger,sources,batches))
    print(json.dumps({k:v for k,v in status.items() if k not in ("sources","editorialBatches")},indent=2))
if __name__=="__main__": main()
