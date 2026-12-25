import datetime as dt
import unittest
from update_events import check,compile_catalogue,structured,rank,Page,adapted
D=dt.date(2026,12,25); E=D+dt.timedelta(days=20)
def event(date="2027-01-02",**kw):
    return dict(title="Curious show",venue="Local Theatre",area="Brockley",category="Theatre",date=date,url="https://example.com/show",sourceUrl="https://example.com/show",description="An unusual performance.",**kw)
class TestCompiler(unittest.TestCase):
    def test_expired_and_future(self):
        self.assertIsNone(check(event("2026-12-24"),D,E))
        self.assertIsNone(check(event("2027-01-15"),D,E))
        self.assertIsNotNone(check(event("2027-01-14"),D,E))
    def test_sessions_and_old_id(self):
        a=event("2027-01-02",id="saved-id",startTime="14:00",imageKind="event",imageUrl="https://example.com/p.jpg")
        b=event("2027-01-05",startTime="19:00",verifiedAt="2026-12-25")
        result,status=compile_catalogue(D,{"events":[a]},[{"events":[b]}],[],[])
        self.assertEqual(len(result["events"]),1)
        p=result["events"][0];self.assertEqual(p["id"],"saved-id")
        self.assertEqual(p["imageKind"],"event")
        self.assertEqual([x["date"] for x in p["sessions"]],["2027-01-02","2027-01-05"])
    def test_session_pruning(self):
        e=event("2026-12-24",endDate="2027-01-04",sessions=[{"date":"2026-12-24"},{"date":"2027-01-04","startTime":"19:30"}])
        self.assertEqual(check(e,D,E)["sessions"],[{"date":"2027-01-04","startTime":"19:30"}])
    def test_no_pad_or_venue_concentration(self):
        a=[check({**event(),"title":str(i),"hiddenGem":True},D,E) for i in range(10)]
        self.assertEqual(len(rank(a)),2)
    def test_structured_no_soldout_or_multiday_guess(self):
        s=dict(url="https://example.com/events",venue="Local Theatre",area="Brockley",category="Theatre")
        x=dict(name="Show",description="An event",startDate="2027-01-02T18:00:00Z",location={"@type":"Place"},url="https://example.com/show")
        self.assertIsNotNone(structured(x,s,x["url"],D,E))
        self.assertIsNone(structured({**x,"endDate":"2027-01-05"},s,x["url"],D,E))
        self.assertIsNone(structured({**x,"offers":{"availability":"https://schema.org/SoldOut"}},s,x["url"],D,E))
    def test_creekside_adapter(self):
        p=Page();p.feed("<h1>Creekside Low Tide Walk - Friday 1st January 2027</h1><h4>Friday 1 January | 11:30 - 13:30</h4><p>Explore the river bed in waders with knowledgeable guides and learn about local wildlife.</p>")
        s=dict(url="https://www.creeksidecentre.org.uk/events/",venue="Creekside Discovery Centre",area="Deptford",category="Oddities")
        e=adapted(p,s,s["url"]+"walk/",D,E)
        self.assertEqual(e["date"],"2027-01-01");self.assertEqual(e["startTime"],"11:30")
    def test_cancelled(self):
        self.assertIsNone(check(event(availability="cancelled"),D,E))
if __name__=="__main__":unittest.main()
