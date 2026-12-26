import datetime as dt, json, tempfile, unittest
from pathlib import Path
from publish_inbox import problem
from update_events import all_sources, all_venues, compile_catalogue, load_batches, rank, read_tuning, research_health
from test_update_events import D, event
NAME="scout/inbox/claude-arts.json"
def batch(**kw): return {"worker":"claude-arts","researchedAt":"2026-12-26","coverage":["x"],"events":[],**kw}
class TestClaudeResearch(unittest.TestCase):
    def test_complete_sessions_drop_old_dates_whichever_order(self):
        old=event(verifiedAt="2026-12-20",sessions=[{"date":"2027-01-02"},{"date":"2027-01-03"}])
        new=event("2027-01-02",verifiedAt="2026-12-26",sessionsComplete=True,sessions=[{"date":"2027-01-02","startTime":"19:30"}])
        for first,second in ((old,new),(new,old)):
            result,_=compile_catalogue(D,{"events":[first]},[{"events":[second]}],[],[])
            self.assertEqual(result["events"][0]["sessions"],[{"date":"2027-01-02","startTime":"19:30"}])
    def test_withdrawn_until_checked_again(self):
        w={"title":"Curious show","venue":"Local Theatre","reason":"cancelled"}
        for verified,count in (("2026-12-20",0),("2026-12-27",1)):
            result,_=compile_catalogue(D,{"events":[event(verifiedAt=verified)]},[batch(withdraw=[w])],[],[])
            self.assertEqual(len(result["events"]),count)
    def test_bad_file_does_not_stop_the_rest(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder,"a.json").write_text("{oops"); Path(folder,"b.json").write_text(json.dumps(batch()))
            batches,problems=load_batches(Path(folder))
        self.assertEqual((len(batches),problems[0]["file"]),(1,"a.json"))
    def test_overdue(self):
        health={h["worker"]:h["overdue"] for h in research_health([batch()],dt.date(2026,12,29))}
        self.assertTrue(health["claude-arts"]); self.assertTrue(health["claude-auditor"])
        self.assertFalse(research_health([batch()],dt.date(2026,12,28))[1]["overdue"])
    def test_sources_and_venues(self):
        s={"name":"New","area":"Peckham","category":"Art","url":"https://example.com"}
        merged=all_sources([],[batch(newSources=[s,s,{**s,"name":"Bad","url":"http://x"}])])
        self.assertEqual([(x["name"],x["crawl"]) for x in merged],[("New",False)])
        v=all_venues({},{},[batch(venues={"Hall":{"coordinates":[51.4,-0.05],"address":"Hall"},"Paris":{"coordinates":[48.8,2.3],"address":"Paris"}})])
        self.assertEqual(list(v),["Hall"])
    def test_broken_link_not_picked(self):
        e={**event(),"id":"x","linkStatus":"details"}
        self.assertEqual((len(rank([e])),len(rank([e],{"x"}))),(1,0))
    def test_tuning_nudges_within_limits(self):
        art={**event(),"id":"a","category":"Art","linkStatus":"details"}
        comedy={**event(),"id":"c","category":"Comedy","venue":"Upstairs","linkStatus":"details"}
        self.assertEqual(rank([art,comedy])[0]["id"],"c")
        t=read_tuning([{"worker":"claude-requests","tuning":{"categories":{"Art":999},"free":"lots"}}])
        self.assertEqual((t["categories"]["Art"],t["free"]),(20,0))
        self.assertEqual(rank([art,comedy],(),t)[0]["id"],"a")
        self.assertEqual(read_tuning([batch(tuning={"free":9})])["free"],0)
    def test_publisher_refuses(self):
        self.assertIsNone(problem(NAME,json.dumps(batch())))
        self.assertTrue(problem("scout/inbox/seed.json",json.dumps(batch())))
        self.assertTrue(problem("scout/inbox/claude-hyperlocal.json",json.dumps(batch())))
        self.assertTrue(problem(NAME,"{oops"))
        self.assertTrue(problem(NAME,json.dumps(batch(events=[{"title":"T","verifiedAt":"2026-12-26","url":"http://x","sourceUrl":"http://x"}]))))
if __name__=="__main__":unittest.main()
