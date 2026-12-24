"""What tripped up a first customer: a small firm with a messy spreadsheet, and their first hire."""
import base64, json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_hire
from test_hire import ONE, hire


class Owner(test_hire.Base):
    def setUp(self):
        super().setUp()
        self.small()

    def bring(self, words, *a):
        return self.H("import", self.f("c.csv", words), "--by", "ada", *a)

    def test_headings_people_use(self):
        o = self.bring("Name,Position,Date,Where from\nAnn Ek,Plumber,3/14/25,Facebook\nBo Ek,Plumber,Jan 2026,walk in\n", "--save")
        self.assertNotIn("SKIPPED", o)
        self.assertNotIn("no column says when", o)
        x = {b["who"]: b for b in hire.Book(self.d).apps.values()}
        self.assertEqual((x["ann-ek"]["applied"], x["ann-ek"]["source"], x["bo-ek"]["applied"]), ("2025-03-14", "Facebook", "2026-01-01"))

    def test_says_when_no_day_and_which_jobs(self):
        o = self.bring("Name,Position,Spoke\nAnn Ek,Plumber,3/14/25\nBo Ek,Plumbr,3/14/25\n")
        self.assertRegex(o, r"CHECK no column says when they applied.*--map")
        self.assertRegex(o, r"The new jobs: Plumber, Plumbr\. Two names")
        self.assertNotIn("The new jobs", self.bring("Name,Position,Date\nAnn Ek,Plumber,3/14/25\n"))

    def test_a_no_in_the_status_is_asked_about(self):
        o = self.bring("Name,Email,Position,Status,Date\nAnn Ek,ann@x.example,Plumber,no,3/14/25\nBo Ek,bo@x.example,Plumber,new,3/14/25\n")
        self.assertRegex(o, r"CHECK taken as still open.*: no \(1\)")
        self.assertNotIn("CHECK taken", self.bring("Name,Email,Position,Rejected,Date\nAnn Ek,ann@x.example,Plumber,no,3/14/25\n"))

    def test_one_phone_number(self):
        o = self.bring("Name,Phone,Email,Position,Date\nJoe Pruss,330.555.0103,,Plumber,1/15/26\nJOE PRUSS,330-555-0103,joe@x.example,Plumber,1/20/26\n", "--save")
        self.assertRegex(o, "Taken as one person.*one phone number")
        self.assertEqual([p["emails"] for i, p in hire.Book(self.d).people.items() if i.startswith("joe")], [["joe@x.example"]])
        o = self.bring("Name,Phone,Email,Position,Date\nSam Od,330 555 0104,a@x.example,Plumber,1/15/26\nSam Od,330 555 0104,b@x.example,Plumber,1/20/26\n")
        self.assertRegex(o, "CHECK kept as separate people.*one phone number")

    def test_the_way_out_a_job_offers_is_there(self):
        j = dict(ONE, title="Dispatcher", musts=[{"key": "calls", "what": "Has sorted urgent calls", "good": "No heat with a baby in the house goes first"}], plan=[], about="x y z", do=["Answer"])
        j["sample"] = {"task": "Sort these eight calls", "covers": ["calls"], "minutes": 30, "good": {"calls": "A home with a baby goes first"}, "who": ["Ada Berg"]}
        self.no("--about-the-work", "job", "-", "--by", "ada", data=j)
        self.assertIn("Added dispatcher", self.H("job", "-", "--by", "ada", "--about-the-work", data=j))

    def test_told_means_the_one_who_was_not_told(self):
        self.H("job", "-", "--by", "ada", data=dict(ONE, title="Cashier"))
        self.H("close", "liv-moe", "--as", "withdrew", "--by", "ada")
        self.H("add", "Liv Moe", "--job", "cashier", "--email", "liv@x.example", "--by", "ada")
        self.H("status", "cashier", "filled", "--by", "ada")
        o = self.H("close", "liv-moe--cashier", "--as", "rejected", "--filled", "--by", "ada")
        self.assertNotIn("READ IT AGAIN", o)
        self.assertIn("haven't been told", o)
        self.assertIn("Told: Liv Moe", self.H("told", "liv-moe", "--by", "ada"))

    def test_checked_with_a_lawyer_is_what_was_asked(self):
        for why in ("Her lawyer wrote to us", "She asked, and will be suing. Checked with our lawyer"):
            self.no("reason to keep everything", "forget", "liv-moe", "--why", why, "--yes", "--by", "ada")
        self.assertIn("Erased", self.H("forget", "liv-moe", "--why", "Asked by email, checked with our lawyer", "--yes", "--by", "ada"))
        self.assertRegex(self.H("history"), r"ada-berg: someone erased")

    def test_an_earlier_deadline_stays_in_sight(self):
        for w in ("I have another offer and need to answer by January 18.", "Just checking again."):
            self.H("note", "liv-moe", w, "--kind", "received", "--by", "ada")
        self.assertIn("answer by January 18", self.H("today"))
        self.H("note", "liv-moe", "Can we talk on Friday?", "--kind", "sent", "--by", "ada")
        self.H("note", "liv-moe", "Friday is fine.", "--kind", "received", "--by", "ada")
        self.assertNotIn("January 18", self.H("today"))


class OwnerMail(test_hire.Base):
    def look(self, *L):
        self.small()
        with open(os.path.join(self.t, "m.json"), "w") as f:
            json.dump([dict({"id": str(n), "date": "2027-01-12T09:00:00Z", "subject": "Application for Baker", "attachments": [{"filename": "resume." + ("pdf" if raw.startswith(b"%PDF") else "txt"), "contentBytes": base64.b64encode(raw).decode()}]},
                            sender=who, plaintextBody=body, **k) for n, (who, body, raw, k) in enumerate(L)], f)
        self.H("inbox", f.name)
        with open(os.path.join(self.d, ".mail", "plan.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_what_they_need_is_not_lost(self):
        cv = b"Baked a loaf or two for a shop"
        self.look(("Ann Ek <ann@x.example>", "I would like to apply for the Baker job. If we meet, please book an ASL interpreter, and email me rather than phoning.", cv, {}),
                  ("Bo Od <bo@x.example>", "I would like to apply for the Baker job. I worked beside an interpreter for years, and fitted a ramp.", cv, {}))
        self.H("inbox", "--save", "--by", "ada")
        o = self.H("today")
        self.assertRegex(o, "Ann Ek.*no answer kept.*interpreter")
        self.assertNotRegex(o, "Bo Od.*no answer kept")

    def test_an_agency_before_its_resume(self):
        scan = b"%PDF-1.4 a scan of some paper, no words"
        a, b = self.look(("Sky Lo <sky@agency.example>", "We represent three bakers. Our fee is 20% of first year salary.", scan, {}), ("Ann Ek <ann@x.example>", "I would like to apply for the job.", scan, {}))
        self.assertIn("agency", a["why"])
        self.assertIn("resume_text", b["why"])
        self.assertNotIn("--text", b["why"])


if __name__ == "__main__":
    unittest.main()
