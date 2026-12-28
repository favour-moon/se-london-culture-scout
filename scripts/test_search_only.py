import datetime as dt, unittest
from brief import briefs
from publish_inbox import MARK
import publish_inbox
from test_overlap import TestPublisher as Repo, requests, show, titles
from update_events import research_health
D=dt.date(2026,12,28)
class TestAdds(Repo):
    """Codex sends only what it found. The publisher adds it to the published file."""
    def adds(self,*events,**kw): return requests(*events,adds=True,by="codex",researchedAt="2026-12-28",**kw)
    def test_adding_loses_nothing(self):
        self.save(requests(show("Old",date="2027-01-05",price="£5"),show("Over",date="2026-12-20"),preferences=[{"wish":"Jazz"}],venues={"Hall":{"address":"x"}},audit={"checked":1}))
        got=self.publish(self.push("a",self.adds(show("New",date="2027-01-06"),{"title":"Old","venue":show("Old")["venue"],"note":"Now free","verifiedAt":"2026-12-28","url":"https://example.com/a","sourceUrl":"https://example.com/a"},venues={"Hall":{"hours":{"openDays":[1]}}})))
        self.assertEqual(titles(got),["New","Old"]); old=next(e for e in got["events"] if e["title"]=="Old")
        self.assertEqual((old["price"],old["note"],got["preferences"],got["venues"]["Hall"]),("£5","Now free",[{"wish":"Jazz"}],{"address":"x","hours":{"openDays":[1]}}))
        self.assertNotIn("adds",got); self.assertNotIn("audit",got); self.assertEqual(got["by"],"codex")
    def test_relisting_cancels_a_withdrawal(self):
        venue=show("Old")["venue"]; self.save(requests(withdraw=[{"title":"Old","venue":venue,"reason":"sold out"},{"title":"Dead","venue":venue,"reason":"cancelled"}]))
        got=self.publish(self.push("a",self.adds(show("Old",date="2027-01-05")))); self.assertEqual([w["title"] for w in got["withdraw"]],["Dead"])
class TestBriefs(unittest.TestCase):
    def test_never_visited_sources_come_up_every_day(self):
        source=lambda i:{"name":f"S{i}","area":"Catford","url":"","category":"Film"}
        got=briefs(D,[],{},{"sources":{"S0":{"lastSearched":"2026-12-27","distinctive":0}}},[source(i) for i in range(30)],[])["days"]
        self.assertEqual(sorted(got),["2026-12-28","2026-12-29","2026-12-30","2026-12-31"])
        for day in got.values():
            names=[s["name"] for s in day["hyperlocal"]["neverVisited"]]; self.assertEqual(len(names),3); self.assertNotIn("S0",names)
    def test_who_ran_it(self):
        got=research_health([{"worker":"claude-arts","researchedAt":"2026-12-28","by":"codex"}],D)
        self.assertEqual([h["by"] for h in got],["claude","codex","claude"])
del Repo
if __name__=="__main__":unittest.main()
