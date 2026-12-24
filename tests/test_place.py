"""Where people are hired: money, dates and words. Arrangements for interviews. Telling many people no."""
import json, os, re, sys, unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_hire import Base as Shared, slurp
from demo import hire
import place

JOB = {"title": "Warehouse Lead", "place": "Leeds", "country": "GB", "about": "Food in, food out.", "do": ["Run the floor"], "pay": {"min": 26500, "max": 28000}, "status": "open", "apply_by": "2027-01-22",
       "musts": [{"key": "floor", "what": "Has run a warehouse floor"}, {"key": "crew", "what": "Has led volunteers"}], "plan": [{"name": "Visit", "stage": "interviews", "covers": ["floor", "crew"], "ask": ["Show us round your last floor."]}]}
WHO = ("Hannah Reid", "Ola Quist", "Sam Tran", "Mina Dahl", "Theo Blum", "Ivy Cole")


class Base(Shared):
    def start(self, *a, job=None):
        o = self.H("init", "--name", "Leeds Larder", "--team", "Ada Berg", "--team", "Odd Lie", "--apply", "jobs@larder.example", *a)
        return o + self.H("job", "-", "--by", "ada", data=dict(JOB, **job or {}))

    def fill(self):
        self.start("--timezone", "Europe/London")
        for n, w in enumerate(WHO):
            self.H("add", w, "--job", "warehouse", "--email", w.split()[0].lower() + "@x.example", "--on", f"2027-01-0{n + 1}", "--resume", self.f("cv.txt", f"{w}\nStacked shelves at a shop\n"), "--by", "ada")

    def cfg(self):
        return hire.load(os.path.join(self.d, "hiring.json"))

    def site(self):
        o = self.H("site")
        return o, slurp(os.path.join(self.d, "site", "warehouse-lead.html"))


class Money(Base):
    def test_from_the_time_zone(self):
        o = self.start("--timezone", "Europe/London")
        self.assertRegex(o, "Country: GB, going by the time zone")
        self.assertIn("Pay is shown in GBP", o)
        self.assertNotIn("CHECK pay", o)
        self.assertEqual((self.cfg()["country"], self.cfg()["currency"]), ("GB", "GBP"))
        o, h = self.site()
        for w in ("£26,500–£28,000 a year", '"currency": "GBP"', "Apply by 22 January", "Attach your CV", "CV%20is%20attached"):
            self.assertIn(w, h)
        for w in ("resume", "January 22", "$2"):
            self.assertNotIn(w, h)
        self.assertNotIn("CHECK", o)
        self.assertNotIn("US states", self.H("jobs", "warehouse"))

    def test_asked_or_told(self):
        self.assertRegex(self.start(job={"country": ""}), "(?s)TO DO: which country.*CHECK Pay is shown in US dollars only because")
        self.assertIn("Pay is shown in GBP", self.H("config", "country=united kingdom"))
        self.assertIn("£26,500", self.site()[1])
        self.assertIn("CHECK pay is shown in USD, and people in the United Kingdom are usually paid in GBP", self.H("config", "currency=usd"))
        self.assertRegex(self.site()[0], "CHECK Warehouse Lead: Pay is in USD")
        self.assertIn("$26,500", self.site()[1])
        self.no("two letters", "config", "country=Atlantis")
        self.no("two letters", "job", "-", "--id", "warehouse", "--by", "ada", data={"country": "ZQ"})

    def test_american(self):
        o = self.start("--timezone", "America/New_York", job={"country": "US", "place": "Akron, Ohio", "pay": None})
        self.assertNotIn("Pay is shown", o)
        self.assertRegex(o, "Several US states require one")
        h = self.site()[1]
        self.assertIn("Apply by January 22", h)
        self.assertIn("Attach your resume", h)

    def test_one_job_elsewhere(self):
        self.assertRegex(self.start("--country", "GB", job={"country": "IE", "place": "Cork"}), "CHECK Pay for this one is in EUR, because the job is in Ireland")
        self.assertIn('"currency": "EUR"', self.site()[1])
        self.assertRegex(self.H("job", "-", "--id", "warehouse", "--by", "ada", data={"pay": {"min": 30000, "currency": "GBP"}}), "CHECK Pay is in GBP, and people in Ireland")
        self.assertIn("£30,000", self.site()[1])
        self.no("three letters", "job", "-", "--id", "warehouse", "--by", "ada", data={"pay": {"min": 1, "currency": "pounds"}})
        self.H("add", "Liv Moe", "--job", "warehouse", "--by", "ada")
        self.assertIn("£31,000", self.H("offer", "liv", "--pay", "31000", "--early", "we have to move", "--by", "ada"))

    def test_old_folder(self):
        self.start("--country", "GB")
        c = self.cfg()
        c.pop("country")
        c.update(currency="USD", timezone="Europe/London")
        hire.put(os.path.join(self.d, "hiring.json"), json.dumps(c))
        self.assertIn("CHECK Pay is in USD", self.H("jobs", "warehouse"))

    def test_countries(self):
        for z, c in (("Europe/Belfast", "GB"), ("US/Eastern", "US"), ("Asia/Calcutta", "IN"), ("Europe/Stockholm", "SE"), ("Etc/UTC", ""), ("", "")):
            self.assertEqual(place.of_zone(z), c, z)
        self.assertTrue(all(re.fullmatch("[A-Z]{3}", m) for c, (m, _, _) in place.book().items() if c not in ("AQ", "GS")))
        self.assertTrue(place.EU | place.UNSURE | place.RESUME <= set(place.book()))


class Dates(Base):
    def read(self, c, s):
        place.COUNTRY = c
        try:
            return str(hire.day(s))
        except hire.Oops as e:
            return str(e)

    def test_commands(self):
        for c, s, want in (("GB", "20/01/2027", "2027-01-20"), ("GB", "04/05/2027", "2027-05-04"), ("DE", "4.5.2027", "2027-05-04"), ("US", "04/05/2027", "2027-04-05"), ("US", "20/01/2027", "month comes first.*2027-01-20"),
                           ("", "20/01/2027", "2027-01-20"), ("", "04/05/2027", "could be 4 May or 5 April"), ("CA", "01/20/2027", "2027-01-20"), ("CA", "01/02/2027", "could be"), ("GB", "01/20/2027", "not a date"),
                           ("GB", "20 January 2027", "2027-01-20"), ("GB", "January 20, 2027", "2027-01-20"), ("GB", "31/02/2027", "not a date"), ("GB", "3rd Sept 2027", "2027-09-03"), ("GB", "20/01/27", "not a date"), ("GB", "soon", "not a date")):
            self.assertRegex(self.read(c, s), want, (c, s))

    def test_booking(self):
        self.fill()
        self.assertIn("2027-01-20 13:00", self.H("interview", "ola", "--name", "Visit", "--with", "ada", "--at", "20/01/2027 13:00", "--by", "ada"))
        self.no("not a date", "interview", "sam", "--name", "Visit", "--with", "ada", "--at", "20/13/2027 13:00", "--by", "ada")

    def test_deadline_is_shown(self):
        long = "Hello, and thank you so much for having me in last week, it was lovely to meet everyone and see the floor. "
        for w in ("I have another offer I need to answer by Friday", "I must let them know by 22 January", "The other place wants to hear before noon tomorrow", "My answer there is due 20/01/2027", "They need an answer by close of play", "I have to reply by the end of the week", "It lapses on the 22nd"):
            o = place.short(long + w + ". It would be good to hear where things stand with you, and I hope all is well there.")
            self.assertIn(w.split()[-1], o, o)
            self.assertLess(len(o), 125, o)
        self.assertEqual(place.short("I may march on. " * 9)[-3:], "...")
        self.assertTrue(place.short("I may march on, sent by email. " * 9).startswith("I may"))
        self.assertEqual(place.short("Friday is fine"), "Friday is fine")
        self.fill()
        self.H("note", "ola", long + "I need to answer another offer by Friday 22 January, if that helps you to plan.", "--kind", "received", "--by", "ada")
        self.assertIn("by Friday 22 January", self.H("today"))

    def test_forget(self):
        self.fill()
        self.no("tribunal(?!.*US federal)", "forget", "ola", "--by", "ada")
        self.H("config", "country=US")
        self.H("job", "-", "--id", "warehouse", "--by", "ada", data={"country": "US"})
        self.no("US federal rules", "forget", "ola", "--by", "ada")


class Adjust(Base):
    ASK = "BSL interpreter; contact by email, not phone"

    def test_where_it_shows(self):
        self.fill()
        self.assertIn(self.ASK, self.H("adjust", "hannah", self.ASK, "--by", "ada"))
        self.assertNotIn(self.ASK, self.H("today"))
        o = self.H("interview", "hannah", "--name", "Visit", "--with", "odd", "--at", "2027-01-20 13:00", "--by", "ada")
        self.assertIn("ARRANGE for Hannah Reid: " + self.ASK, o)
        self.assertIn("Arrangements: " + self.ASK, self.H("kit", "hannah-reid-visit"))
        self.assertRegex(self.H("today"), "Not arranged yet, for Visit, 2027-01-20 13:00")
        out = os.path.join(self.t, "live")
        self.H("live", "out", out)
        self.assertIn(self.ASK, "".join(slurp(os.path.join(out, f)) for f in os.listdir(out)))
        self.H("adjust", "hannah", "--done", "--by", "ada")
        self.assertNotIn("BSL", self.H("today"))
        self.assertIn("ARRANGE", self.H("interview", "--id", "hannah-reid-visit", "--at", "2027-01-19 10:00", "--by", "ada"))
        self.assertIn("Not arranged yet", self.H("today"))
        self.H("adjust", "hannah", "--done", "--by", "ada")
        os.environ["HIRE_NOW"] = "2027-01-18T09:00:00"
        self.assertIn("Arranged, for Visit", self.H("today"))
        page = os.path.join(self.t, "v.html")
        os.environ["HIRE_NOW"] = "2027-01-20T09:00:00"
        self.H("today")
        os.environ["HIRE_NOW"] = "2027-01-21T09:00:00"
        self.assertNotIn("BSL", self.H("today") + self.H("kit", "hannah-reid-visit"))
        self.H("card", "hannah-reid-visit", "-", "--by", "odd", data={"ratings": {k: {"score": 2, "why": "Had not run a floor of that size"} for k in ("floor", "crew")}, "call": "no"})
        self.H("view", page)
        for a in (("compare", "warehouse"), ("debrief", "hannah", "--by", "ada"), ("show", "hannah"), ("read", "hannah"), ("history", "hannah"), ("again", "warehouse"),
                  ("close", "hannah", "--as", "rejected", "--must", "floor", "--why", "Had not run a floor of that size", "--by", "ada")):
            self.assertNotIn("BSL", self.H(*a), a)
        self.assertNotIn("BSL interp", slurp(page))
        self.assertIn(self.ASK, self.H("adjust", "hannah"))
        self.H("forget", "hannah", "--yes", "--why", "asked and checked", "--by", "ada")
        self.assertNotIn("BSL", "".join(self.all_logs().values()))

    def test_never_why(self):
        self.fill()
        for w, say in (("She is deaf, book BSL", "BSL interpreter"), ("wheelchair access", "step-free"), ("extra time because of dyslexia", "large print"), ("autistic, so a quiet room", "one interviewer at a time"), ("a break for her insulin", "break half way"), ("not during prayers", "between 10:00"), ("she's pregnant", "break")):
            self.no("never why.*Like this:.*" + say, "adjust", "hannah", w, "--by", "ada")
        for w in (self.ASK, "Step-free room, hearing loop", "Questions in large print the day before; a quiet room", "Guide dog comes too; water bowl", "Captions on MS Teams, camera on"):
            self.H("adjust", "hannah", w, "--by", "ada")
        self.H("adjust", "hannah", "--clear", "--by", "ada")
        self.assertIn("Nothing is written down", self.H("adjust", "hannah"))
        self.no("nothing is written down", "adjust", "hannah", "--done", "--by", "ada")
        self.H("undo", "--by", "ada")
        self.assertIn("Captions", self.H("adjust", "hannah"))


class Many(Base):
    def setUp(self):
        super().setUp()
        self.fill()

    def test_filled(self):
        self.no("isn't filled or closed", "close-all", "warehouse", "--filled", "--by", "ada")
        self.H("interview", "ola", "--name", "Visit", "--with", "ada", "--at", "2027-01-20 13:00", "--by", "ada")
        self.H("note", "sam", "I want to complain about how I was spoken to", "--kind", "call", "--by", "ada")
        self.H("note", "mina", "Any news?", "--kind", "received", "--by", "ada")
        self.H("offer", "theo", "--pay", "27000", "--sent", "today", "--reply-by", "+3d", "--early", "only one left", "--by", "ada")
        self.H("status", "warehouse", "filled", "--by", "ada")
        was = self.all_logs()
        o = self.H("close-all", "warehouse", "--filled", "--by", "ada")
        self.assertEqual(was, self.all_logs())
        self.assertRegex(o, "(?s)2 people would be turned down.*Hannah Reid, new, applied 2027-01-01: The job was filled or closed.*Ivy Cole.*LEFT OUT.*Ola Quist has an interview ahead.*Sam Tran.*may have complained.*Mina Dahl wrote on.*Theo Blum has an offer out.*NOBODY HAS READ.*Hannah Reid, Ivy Cole.*--yes")
        o = self.H("close-all", "warehouse", "--filled", "--yes", "--by", "ada")
        told = re.search("told (.+)", o)[1].split()
        self.assertEqual(len(told), 2)
        self.assertRegex(self.H("today"), r"Owed an answer \(2\)")
        self.H("told", *told, "--by", "ada")
        self.H("undo", "--by", "ada")
        self.H("undo", "--by", "ada")
        self.assertIn("2 people would be", self.H("close-all", "warehouse", "--filled", "--by", "ada"))

    def file(self, *rows):
        return self.f("no.json", json.dumps([dict(zip(("who", "must", "why", "read_by"), r)) for r in rows]))

    def test_own_reasons(self):
        good = ("hannah", "floor", "Stacked shelves, and has not run a floor", "Ada"), ("ivy", "crew", "Has not led anyone yet, by her own words", "Ada")
        for rows, w in (((("hannah", "floor", "not a culture fit", "Ada"), good[1]), "can't be kept as a reason"), ((("hannah", "zz", "Has not run a floor", "Ada"),), "not a must"), ((("hannah", "floor"),), "read"), ((("hannah", "floor", "", "Ada"),), "needs a reason")):
            o = self.H("close-all", "warehouse", self.file(*rows), "--by", "ada")
            self.assertRegex(o, "(?s)CAN'T BE KEPT AS WRITTEN.*Hannah Reid: .*" + w)
            self.assertNotIn("run it again with --yes", o)
            self.no("Nobody was turned down", "close-all", "warehouse", self.file(*rows), "--yes", "--by", "ada")
        self.no("twice", "close-all", "warehouse", self.file(good[0], good[0]), "--by", "ada")
        self.no("either --filled", "close-all", "warehouse", "--by", "ada")
        self.no("either --filled", "close-all", "warehouse", self.file(*good), "--filled", "--by", "ada")
        self.no("a line for each", "close-all", "warehouse", self.f("no.json", '[{"who": 1}]'), "--by", "ada")
        same = [(w, "floor", "Has not run a floor", "Ada") for w in ("sam", "theo")]
        self.assertIn("CHECK the same words for more than one person. Is that truly each one's own reason?: Sam Tran, Theo Blum", self.H("close-all", "warehouse", self.file(*same), "--by", "ada"))
        o = self.H("close-all", "warehouse", self.file(*good), "--yes", "--by", "ada")
        self.assertEqual((o.count("READ THEM AGAIN"), o.count("ONLY THE PAPERS")), (1, 1))
        self.assertRegex(self.H("show", "ivy"), r"rejected.*\n  Closed .*led anyone yet, by her own words \[crew\]")
        self.no("closed", "close-all", "warehouse", self.file(*good), "--by", "ada")


if __name__ == "__main__":
    unittest.main()
