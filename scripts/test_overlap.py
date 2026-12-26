import contextlib, io, json, subprocess, tempfile, unittest
from pathlib import Path
from unittest import mock
import publish_inbox
from publish_inbox import MARK, combine_batches
from test_claude_research import batch
from test_update_events import D, event
from update_events import compile_catalogue
NAME="scout/inbox/claude-requests.json"
def show(title,**kw): return {**event(verifiedAt="2026-12-26"),"title":title,**kw}
def requests(*events,**kw): return {**batch(events=list(events)),"worker":"claude-requests",**kw}
titles=lambda b: sorted(e["title"] for e in b["events"])
class TestCombine(unittest.TestCase):
    def test_both_sides_kept(self):
        base=requests(show("Old"),show("Gone"),report="before",preferences=[{"since":"x","wish":"Comedy"}])
        ours=requests(show("Old",price="£5"),show("Gone"),show("A"),report="A ran",preferences=base["preferences"]+[{"since":"y","wish":"Jazz"}])
        theirs=requests(show("Old",note="Closed Monday"),show("B"),report="B ran",preferences=base["preferences"],tuning={"free":5})
        got=combine_batches(base,ours,theirs)
        self.assertEqual(titles(got),["A","B","Old"])
        old=next(e for e in got["events"] if e["title"]=="Old")
        self.assertEqual((old["price"],old["note"],got["report"],len(got["preferences"]),got["tuning"]),("£5","Closed Monday","A ran B ran",2,{"free":5}))
    def test_same_detail_newer_push_wins_and_updates_beat_deletions(self):
        base=requests(show("Old",price="£1"))
        self.assertEqual(combine_batches(base,requests(show("Old",price="£2")),requests(show("Old",price="£3")))["events"][0]["price"],"£3")
        self.assertEqual(titles(combine_batches(base,requests(show("Old",price="£2")),requests(show("New")))),["New","Old"])
class TestPublisher(unittest.TestCase):
    """Real git branches, as the workflow meets them."""
    def setUp(self):
        folder=tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup); self.root=Path(folder.name)
        patch=mock.patch.object(publish_inbox,"ROOT",self.root); patch.start(); self.addCleanup(patch.stop)
        self.git("init","-q","-b","main"); self.git("config","user.email","t@example.com"); self.git("config","user.name","T"); self.git("config","commit.gpgsign","false")
        self.save(requests(show("Old"))); 
    def git(self,*a): return subprocess.run(["git",*a],cwd=self.root,check=True,capture_output=True,text=True).stdout.strip()
    def save(self,data,message="x"):
        path=self.root/NAME; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(data)); self.git("add","-A"); self.git("commit","-qm",message); return self.git("rev-parse","HEAD")
    def push(self,branch,data,start="main"):
        self.git("checkout","-q",*(["-b",branch,start] if start else [branch])); sha=self.save(data); self.git("checkout","-q","main"); return sha
    def publish(self,sha):
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()): self.assertEqual(publish_inbox.main(sha),0)
        self.git("add","-A"); self.git("commit","-q","--allow-empty","-m","Publish","-m",MARK+sha); return json.loads((self.root/NAME).read_text())
    def test_overlapping_runs_both_survive(self):
        a=self.push("a",requests(show("Old"),show("A"))); b=self.push("b",requests(show("Old"),show("B")))
        self.publish(a); self.assertEqual(titles(self.publish(b)),["A","B","Old"])
        self.assertEqual(titles(self.publish(a)),["A","B","Old"])
    def test_a_run_can_still_correct_itself(self):
        a=self.push("a",requests(show("Old"),show("Mistake"))); b=self.push("b",requests(show("Old"),show("B")))
        self.publish(a); self.publish(b)
        again=self.push("a",requests(show("Old"),show("A")),start=None)
        self.assertEqual(titles(self.publish(again)),["A","B","Old"])
    def test_untouched_file_on_a_branch_changes_nothing(self):
        self.git("checkout","-qb","other"); (self.root/"x").write_text("x"); self.git("add","-A"); self.git("commit","-qm","x"); other=self.git("rev-parse","HEAD"); self.git("checkout","-q","main")
        self.publish(self.push("a",requests(show("A")))); self.assertEqual(titles(self.publish(other)),["A"])
class TestHours(unittest.TestCase):
    def run_of(self,venue_hours=None,previous=None,**kw):
        e=event("2026-12-10",endDate="2027-02-01",verifiedAt="2026-12-25",linkStatus="details",**kw)
        venues={"Local Theatre":{"coordinates":[51.4,-0.05],"address":"x",**({"hours":{"checkedAt":"2026-12-25",**venue_hours}} if venue_hours else {})}}
        data,status=compile_catalogue(D,previous or {"events":[]},[] if previous else [batch(events=[e])],[],[],venues)
        return data,data["events"][0],status
    def test_venue_hours_apply_and_can_change(self):
        data,e,status=self.run_of({"openDays":[0,2,3],"closedDates":["2026-12-26"],"extraOpenDates":["2026-12-28"]})
        self.assertEqual((e["openDays"],e["closedDates"],e["extraOpenDates"],status["hoursToCheck"]),([0,2,3],["2026-12-25","2026-12-26"],["2026-12-28"],[]))
        _,e,_=self.run_of({"openDays":[5]},data)
        self.assertEqual((e["openDays"],e["closedDates"],"extraOpenDates" in e),([5],["2026-12-25"],False))
    def test_event_hours_beat_the_venue(self):
        _,e,_=self.run_of({"openDays":[1],"closedDates":["2026-12-26"]},openDays=[6],extraOpenDates=["2026-12-26"])
        self.assertEqual((e["openDays"],e["closedDates"]),([6],["2026-12-25"]))
    def test_long_run_without_days_is_unconfirmed_until_known(self):
        data,e,status=self.run_of()
        self.assertTrue(e["scheduleUnverified"]); self.assertEqual((e["editorRank"],len(status["hoursToCheck"])),(None,1))
        _,e,_=self.run_of({"openDays":[2]},data); self.assertNotIn("scheduleUnverified",e)
    def test_researcher_can_record_hours_for_a_known_venue(self):
        b=batch(events=[event("2026-12-10",endDate="2027-02-01")],venues={"Local Theatre":{"hours":{"openDays":[3],"closedDates":["nonsense"],"checkedAt":"2026-12-26"}}})
        fixed={"Local Theatre":{"coordinates":[51.4,-0.05],"address":"x","hours":{"openDays":[1],"checkedAt":"2026-12-01"}}}
        data,_=compile_catalogue(D,{"events":[]},[b],[],[],fixed); self.assertEqual(data["events"][0]["openDays"],[3])
        data,_=compile_catalogue(D,data,[],[],[],fixed); self.assertEqual(data["events"][0]["openDays"],[3])
if __name__=="__main__":unittest.main()
