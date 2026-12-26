import datetime as dt, unittest
from brief import SPECIALISMS, area_order, auditor_focus, brief, source_order, specialism
from editorial import is_gem, rank, read_scores
from learning import find_source, update
from test_update_events import D, event
from update_events import all_sources, compile_catalogue
WHY="Wade along the bed of the creek at low tide."
def points(o=4,r=4,l=4,**kw): return {"title":"Curious show","venue":"Local Theatre","originality":o,"culture":3,"rarity":r,"local":l,"teens":2,"why":WHY,**kw}
def batch(worker="claude-arts",when="2026-12-25",**kw): return {"worker":worker,"researchedAt":when,"coverage":[],"events":[],**kw}
def source(name,area="Peckham",**kw): return {"name":name,"area":area,"worker":"x","category":"Art","url":"","crawl":False,"venue":name,**kw}
class TestLearning(unittest.TestCase):
    def test_badge_must_be_earned(self):
        for score,badge in (([],False),([points()],True),([points(why="")],False),([points(o=3)],False),([points(r=2,l=2)],False),([points(o=9)],False)):
            result,_=compile_catalogue(D,{"events":[event(hiddenGem=True)]},[batch(scores=score)],[],[])
            self.assertEqual(result["events"][0]["hiddenGem"],badge,score)
    def test_auditor_overrules_later_researcher(self):
        got=read_scores([batch("claude-auditor","2026-12-21",scores=[points(o=2)]),batch(when="2026-12-25",scores=[points(o=5)])])
        self.assertFalse(is_gem(next(iter(got.values()))))
    def test_original_beats_routine_and_famous_can_still_win(self):
        s={"culture":3,"rarity":3,"local":3,"teens":1,"why":""}
        a={**event(),"id":"a","linkStatus":"details","editorial":{**s,"originality":2}}
        b={**event(),"id":"b","venue":"National Maritime Museum","linkStatus":"details","editorial":{**s,"originality":5}}
        self.assertEqual(rank([a,b])[0]["id"],"b")
    def test_ledger_counts_sources_and_repeats_safely(self):
        sources=[source("Local Theatre"),source("Quiet Hall")]
        research=batch(scores=[points()],events=[event(verifiedAt="2026-12-25",foundBy="discovery")],coverage=[{"source":"Quiet Hall","outcome":"failed"}],
            searches=[{"query":"Puppets in Catford","area":"Catford","found":1}],lessons=[{"id":"x","why":"No source","change":"Add it","status":"trying"}])
        ledger={}
        for _ in range(2):
            _,status=compile_catalogue(D,{"events":[]},[research],[],[],ledger=ledger,sources=sources)
            s=ledger["sources"]
            self.assertEqual((s["Local Theatre"]["verified"],s["Local Theatre"]["distinctive"],s["Quiet Hall"]["lastFailed"]),(1,1,"2026-12-25"))
            self.assertEqual((len(ledger["events"]),len(ledger["searches"]),ledger["areas"]["Catford"],ledger["lessons"]["x"]["status"]),(1,1,"2026-12-25","trying"))
            self.assertEqual((status["measures"]["foundByDiscovery"],status["measures"]["quirkyPicks"],status["measures"]["updateDaysThisWeek"]),(1.0,1,1))
        self.assertEqual(update(ledger,D,[],[],sources,[],[])["events"],ledger["events"])
    def test_audit_recall_and_catches(self):
        ledger={}; bench=[{"title":"A","present":True},{"title":"B","venue":"Quiet Hall","present":False,"reason":"wrong search"}]
        _,status=compile_catalogue(D,{"events":[]},[batch("claude-auditor",audit={"benchmark":bench,"checked":10,"errors":1})],[],[],ledger=ledger,sources=[source("Quiet Hall")])
        self.assertEqual((status["measures"]["estimatedRecall"],status["measures"]["auditErrorRate"],ledger["sources"]["Quiet Hall"]["auditCatches"]),(.5,.1,1))
    def test_malformed_parts_do_not_stop_publishing(self):
        bad=batch(coverage=["x",{"source":None},{"source":" "},{"source":"."}],searches="no",lessons=[3],scores=[None,{"title":"x"}],audit=[],focus="x")
        compile_catalogue(D,{"events":[event()]},[bad,{**bad,"worker":"claude-auditor","audit":{"benchmark":[{"title":1}],"checked":"ten"}}],[],[],ledger={},sources=[source("Hall")])
    def test_lead_gets_its_address_and_shared_hosts_match_nothing(self):
        new={"name":"Quiet Hall","area":"Peckham","category":"Art","url":"https://hall.example/"}
        merged=all_sources([source("Quiet Hall")],[batch(newSources=[new])])
        self.assertEqual([(s["name"],s["url"]) for s in merged],[("Quiet Hall","https://hall.example/")])
        self.assertEqual(find_source(merged,url="https://www.hall.example/show"),"Quiet Hall")
        self.assertIsNone(find_source([source("One",url="https://www.eventbrite.co.uk/o/1")],url="https://www.eventbrite.co.uk/e/2"))
    def test_every_specialism_twice_in_eight_days(self):
        for worker in ("hyperlocal","arts"):
            for start in range(8):
                turns=[specialism(worker,D+dt.timedelta(days=start+i)) for i in range(8)]
                for name,(w,_,_) in SPECIALISMS.items():
                    if w==worker: self.assertGreaterEqual(turns.count(name),2)
    def test_brief_favours_weak_areas_and_good_sources(self):
        focus=auditor_focus([],D); events=[event() for _ in range(5)]
        self.assertNotIn("Brockley",area_order(events,{"areas":{"Brockley":"2026-12-25"}},focus,D)[:17])
        seen={"lastSearched":"2026-12-15"}
        order=source_order([source("Plain"),source("Gold"),source("Caught")],{"sources":{"Plain":seen,"Gold":{**seen,"distinctive":4},"Caught":{**seen,"auditCatches":4}}},{"Art"},[],focus,D)
        self.assertEqual([s["name"] for s in order],["Caught","Gold","Plain"])
        makers=next(D+dt.timedelta(days=i) for i in range(3) if "makers" in specialism("arts",D+dt.timedelta(days=i)))
        self.assertEqual(brief("arts",makers,events,{},{},[source("Hall")],[])["harvestThese"][0]["name"],"Hall")
    def test_auditor_focus_lapses(self):
        b=[batch("claude-auditor","2026-12-14",focus={"areas":["Catford"]})]
        self.assertEqual((auditor_focus(b,dt.date(2026,12,24))["areas"],auditor_focus(b,D)["areas"]),(["Catford"],[]))
if __name__=="__main__":unittest.main()
