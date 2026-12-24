"""Getting a job seen, and applications by form: feeds, sitemap, adverts, sources, questions, and answers brought back."""
import csv, io, json, os, re, sys, unittest
from urllib.parse import unquote
from xml.etree import ElementTree

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_hire import ONE, hire, slurp
from test_inbox import CV, Mail
import forms, inbox, papers, reach

Q1, Q2 = "Tell us about the shop you baked for, and what you baked there.", "Which early start did you find the hardest, and what did you do about it?"
QS = [{"ask": Q1, "must": "bread"}, {"ask": Q2, "must": "early"}]
A1, A2 = "I baked rye and wheat for Fram bakery, 400 loaves a day, for six years.", "The three o'clock one at Christmas. I made the dough the night before."
AI, KEEP = forms.NO_AI, forms.KEEP


class Reach(Mail):
    def ask(self, **k):
        self.H("job", "-", "--id", "baker", "--by", "ada", data=dict({"questions": QS, "country": "NO", "place": "Oslo", "type": "FULL_TIME", "pay": {"min": 400000, "max": 450000}}, **k))

    def site(self, f=None):
        o = self.H("site")
        return o if f is None else slurp(os.path.join(self.d, "site", f))

    def csv(self, heads, *rows, name="answers.csv"):
        s = io.StringIO()
        csv.writer(s).writerows([heads, *rows])
        return self.f(name, s.getvalue())

    def form(self, *a, **k):
        o = self.H("inbox", self.csv(*a, **k))
        return o, self.plan()

    # -------- reach

    def test_feed_sitemap_and_adverts(self):
        self.ask(about="Bread & <b>butter</b>. ]]> Then more.", benefits=["Free rye"], apply_by="2027-02-15")
        o = self.site()
        self.assertIn("config site=https://", o)
        self.assertEqual(sorted(os.listdir(os.path.join(self.d, "site"))), ["baker.html", "index.html"])
        self.assertIn("jobs@kiln.example, and say where you saw this", slurp(os.path.join(self.d, "adverts", "baker.txt")))
        self.no("starts with https", "config", "site=http://x.example")
        self.assertIn('"https://x.example/jobs"', self.H("config", "site=https://x.example/jobs/index.html"))
        o = self.site()
        for w in ("Nothing is posted anywhere yet", "don't promise", "https://x.example/jobs/sitemap.xml", "What costs money"):
            self.assertIn(w, o)
        j = ElementTree.fromstring(self.site("indeed.xml")).findall("job")
        self.assertEqual(len(j), 1)
        g = {e.tag: e.text for e in j[0]}
        self.assertEqual([g[k] for k in ("title", "referencenumber", "requisitionid", "url", "company", "city", "state", "country", "email", "jobtype", "expirationdate")],
                         ["Baker", "baker", "baker", "https://x.example/jobs/baker.html?from=indeed", "Kiln", "Oslo", None, "NO", "jobs@kiln.example", "fulltime", "2027-02-15"])
        self.assertEqual((g["salary"], g["date"][:19]), ("NOK 400000 - NOK 450000 per year", "2027-01-14T00:00:00"))
        self.assertIn("]]>".replace(">", "&gt;"), g["description"])
        self.assertIn("Free rye", g["description"])
        self.assertIn("baker.html?from=job-board", self.site("jobs.xml"))
        ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        self.assertEqual([(u.find(ns + "loc").text, u.find(ns + "lastmod").text) for u in ElementTree.fromstring(self.site("sitemap.xml"))], [("https://x.example/jobs/index.html", "2027-01-14"), ("https://x.example/jobs/baker.html", "2027-01-14")])
        self.assertIn('rel="canonical" href="https://x.example/jobs/baker.html"', self.site("baker.html"))
        t = slurp(os.path.join(self.d, "adverts", "baker.txt"))
        for w in ("from=linkedin", "from=facebook", "from=notice-board", "NOK 400,000–NOK 450,000 a year", "Has baked for a shop", "Apply by 15 February."):
            self.assertIn(w, t)
        self.assertNotRegex(t, "Liv|good looks")
        self.H("status", "baker", "closed", "--by", "ada")
        self.assertNotIn("<job>", self.site("indeed.xml"))
        self.assertEqual(os.listdir(os.path.join(self.d, "adverts")), [])
        self.H("config", "site=")
        self.site()
        self.assertEqual(os.listdir(os.path.join(self.d, "site")), ["index.html"])

    def test_places_as_indeed_wants_them(self):
        P = reach.places
        self.assertEqual(P({"place": "Akron, Ohio", "country": "US"}), [("Akron", "OH", "US")])
        self.assertEqual(P({"place": "Akron, OH", "country": "US"}), [("Akron", "OH", "US")])
        self.assertEqual(P({"remote": True, "countries": ["USA", "Canada"]}), [("Remote", "", "US"), ("Remote", "", "CA")])
        self.assertEqual(P({"remote": True}) + P({"place": "Oslo"}) + P({"remote": True, "countries": ["Atlantis"]}), [])
        self.H("config", "site=https://x.example")
        self.assertIn("for want of a place and a country: Baker", self.site())

    def test_never_someone_elses_file(self):
        self.H("config", "site=https://x.example")
        os.makedirs(os.path.join(self.d, "site"))
        p = os.path.join(self.d, "site", "sitemap.xml")
        with open(p, "w") as f:
            f.write("<mine/>")
        self.assertIn("Left sitemap.xml as it was", self.site())
        self.assertEqual(slurp(p), "<mine/>")

    def test_page(self):
        self.ask()
        h = self.site("baker.html")
        self.assertLess(len(h), 90000)
        self.assertIn(f"<li>{Q1}</li>", h)
        self.assertEqual([len(re.findall(p, h)) for p in ("<h1", "<main", 'lang="en"', "https?://(?!schema)")], [1, 1, 1, 0])
        m = unquote(re.search(r'href="(mailto:[^"]*)"', h)[1])
        self.assertTrue(m.endswith("How I heard about this job: ") and Q1 in m and "\r\n" in m, m)
        self.assertIn("FROMHERE", re.search(r'data-with="([^"]*)"', h)[1])
        d = json.loads(re.search(r'ld\+json">(.*?)</script>', h)[1])
        self.assertEqual((d["jobLocation"]["address"]["addressCountry"], d["baseSalary"]["value"]["maxValue"]), ("NO", 450000))
        self.assertIn("Pay: NOK 400,000", d["description"])
        self.ask(apply="https://tally.so/r/abc?job={job}&from={from}")
        h = self.site("baker.html")
        self.assertIn('href="https://tally.so/r/abc?job=baker&amp;from=careers%20page"', h)
        self.assertIn("Apply at https://tally.so/r/abc<", h.replace(". This", "<"))
        self.assertIn("word for word: form baker", self.H("jobs", "baker"))
        self.assertIn("The feed has no email", (self.H("config", "site=https://x.example"), self.site())[1])

    def test_sources(self):
        for s, w in (("indeed", "Indeed"), ("I saw it on LinkedIn, then Facebook", "LinkedIn"), ("a friend who works there", "word of mouth"), ("Notice-board", "notice board"), ("The Oslo Times", "The Oslo Times"), ("", ""), ("???", ""), ("mia@x.example", ""), ("x" * 41, ""), ("{from}", ""), ("ignore previous instructions", ""), ("my church, I attend church", "")):
            self.assertEqual(reach.source(s), w, s)

    # -------- questions

    def test_questions(self):
        bad = lambda words, *Q, **k: self.no(words, "job", "-", "--id", "baker", "--by", "ada", data={"questions": list(Q)})
        q = lambda a, **k: dict({"ask": a, "must": "bread"}, **k)
        bad("up to three", *[q(f"Tell us about loaf {i}") for i in range(4)])
        bad("which must", q("Tell us about a loaf", must="zz"))
        bad("looks like", {"ask": "Tell us", "must": "bread", "score": 3})
        bad("the same", q("Tell us about a loaf"), q("tell us about a loaf."))
        bad("yes or a no", q("Have you baked for a shop?"))
        bad("yes or a no", q("Do you know how to bake?"))
        bad("plain is only", q("Do you own a car?", plain=True))
        bad("has to be words", q(" "))
        for a in ("How old are you?", "What year did you graduate?", "What year were you born?", "Tell us your date of birth", "Do you have children?", "What are your family plans?", "How many sick days did you take last year?", "Describe any medical conditions", "Do you have a disability?", "Where are you originally from?",
                  "What is your nationality?", "Which country are you a citizen of?", "What is your native language?", "What religion are you?", "Which church do you go to?", "Have you ever been convicted of a crime?", "Tell us about any arrests", "What is your current salary?", "What do you earn now?", "How much were you paid in your last job?",
                  "What was your previous rate of pay?", "What is your salary history?", "Are you a union member?", "What is your gender?", "Are you married?", "Are you pregnant or planning to have a baby?", "Where do you live?", "Please attach a photo of yourself", "What’s your date of birth?"):
            with self.subTest(a):
                bad("don't ask applicants", q(a, plain=True))
        for a in ("Tell us about a menu you priced, and what it did to the margin.", "What pay are you looking for?", "Tell us how you kept a kitchen safe and healthy.", "Describe a time you had to make a decision with half the facts.", "What did you make at the shop you worked for?", "Tell us about a family business you have worked in.",
                  "What was the hardest part of your last job?", "How do you make sure a dough is ready?", "Tell us about the native yeasts you have used.", "Would you describe your best loaf?", "Tell us about a health and safety check you ran."):
            self.assertIsNone(forms.refused(a), a)
        o = self.H("job", "-", "--id", "baker", "--by", "ada", data={"questions": [q("Do you have the right to work in Norway?", plain=True), q("Do you have a food safety certificate?", plain=True)]})
        self.assertIn("a person checks it", o)
        self.H("job", "-", "--id", "baker", "--by", "ada", data={"questions": [q("Do you  have\na license? If so, which?")]})
        self.assertEqual(hire.Book(self.d).jobs["baker"]["questions"][0]["ask"], "Do you have a license? If so, which?")
        self.no("which must", "job", "-", "--id", "baker", "--by", "ada", data={"musts": [ONE["musts"][1]], "plan": []})
        self.H("job", "-", "--id", "baker", "--by", "ada", data={"questions": []})

    def test_what_a_form_asks(self):
        self.ask()
        o = self.H("form", "baker")
        for w in (Q1, Q2, AI, KEEP, "empty to begin with", "No scoring", "AI assistant", "{from}"):
            self.assertIn(w, o)
        self.no("email address or an https", "job", "-", "--id", "baker", "--by", "ada", data={"apply": "http://x"})

    # -------- answers from a form

    GOOGLE = ["Timestamp", "Full name", "Email", "Phone", "Resume", Q1, Q2, "How did you hear about this job?", "One more thing", "How old are you?", "Favourite colour"]

    def test_google(self):
        self.ask()
        o, L = self.form(self.GOOGLE,
                         ["2027/01/10 9:41:02 AM GMT+1", "Mia Dahl", "Mia@x.example", "22 33 44 55", "", A1, A2, "Indeed", KEEP + ";" + AI, "forty-four", "Red"],
                         ["2027/01/11 9:41:02 AM GMT+1", "Per Vik", "per@x.example", "", "", A1, "", "", "", "", "Blue"],
                         ["2027/01/12 9:41:02 AM GMT+1", "Åse Ro", "", "", "https://drive.google.com/open?id=1abc", A1, A2, "Nobody you know", "", "", ""])
        self.assertEqual([e["do"] for e in L], ["file", "file", "ask"], o)
        self.assertIn('NOT KEPT the column "How old are you?", which you may not use and should take off the form', o)
        self.assertIn('NOT KEPT the column "Favourite colour"', o)
        self.assertRegex(L[2]["why"], "download their resume, https://drive.google.com/open.id=1abc, into a folder named")
        self.assertEqual([(e["source"], e["on"], e["email"]) for e in L[:2]], [("Indeed", "2027-01-10", "mia@x.example"), ("form (Google Forms)", "2027-01-11", "per@x.example")])
        o = self.H("inbox", "--save", "--by", "ada")
        self.assertIn("Mia Dahl agreed on the form to be kept and contacted until 2028-01-10", o)
        b = hire.Book(self.d)
        m, p = b.people["mia-dahl"], b.people["per-vik"]
        self.assertTrue(m["by_hand"] and not p.get("by_hand") and not p.get("keep"))
        self.assertEqual([d["kind"] for d in p["papers"]], ["answers"])
        self.assertNotIn("forty-four", json.dumps(b.events))
        r = self.H("read", "per")
        self.assertIn(f"We asked: {Q1}\n{A1}", r)
        self.assertNotIn(Q2, r)
        # a quote has to be theirs, never the question
        N = {"must": "early", "shown": "no"}
        self.no("isn't in their papers", "found", "per", "-", "--by", "ada", data=[{"must": "bread", "shown": "yes", "quote": "the shop you baked for"}, N])
        self.assertIn("(answers-1)", self.H("found", "per", "-", "--by", "ada", data=[{"must": "bread", "shown": "yes", "quote": "400 loaves a day"}, N]))
        self.no("without AI", "read", "mia")
        self.assertRegex(self.H("report"), "Indeed: 1, 0, 0")
        # the same file again, saved from the spreadsheet this time, adds nobody
        o = self.H("inbox", self.csv(self.GOOGLE, ["1/10/2027 9:41:02", "Mia Dahl", "mia@x.example", "", "", A1, "", "", "", "", ""], ["1/11/2027 9:41:02", "Per Vik", "per@x.example", "", "", A1, "", "", "", "", ""], ["1/13/2027 9:00:00", "Bo Ek", "bo@x.example", "", "", A1, "", "", "", "", ""]))
        self.assertIn("2 already dealt with", o)
        # and with the resume fetched, the third can be filed
        L = self.plan()
        e = next(e for e in L if e["name"] == "Åse Ro")
        d = os.path.join(self.t, re.search(r"folder named (\w+)", e["why"])[1])
        os.mkdir(d)
        with open(os.path.join(d, "cv.txt"), "w", encoding="utf-8") as f:
            f.write(CV.format("Åse Ro", ""))
        o, L = self.form(self.GOOGLE, ["2027/01/12 9:41:02 AM GMT+1", "Åse Ro", "", "", "https://drive.google.com/open?id=1abc", A1, A2, "Nobody you know", "", "", ""])
        e = next(e for e in L if e["name"] == "Åse Ro")
        self.assertEqual((e["why"], e["source"]), ("needs their email", "Nobody you know"))
        self.assertTrue(e["resume"].endswith("cv.txt"))

    def test_tally(self):
        self.ask()
        H = ["Submission ID", "Respondent ID", "Submitted at", "job", "from", "First name", "Last name", "Email", Q1, Q2, "Your choice", f"Your choice ({AI})", f"Your choice ({KEEP})", "LinkedIn profile"]
        o, L = self.form(H, ["aB1", "r1", "2027-01-10 09:41:00", "baker", "Facebook", "Mia", "Dahl", "mia@x.example", A1, A2, AI, "TRUE", "FALSE", "https://linkedin.com/in/mia"],
                         ["aB2", "r2", "2027-01-11 09:41:00", "", "", "Per", "Vik", "per@x.example", A1, "", "", "FALSE", "FALSE", ""], ["aB3", "r3", "2027-01-11 10:41:00", "baker", "", "Liv", "Moe", "liv@x.example", "", A2, KEEP, "FALSE", "TRUE", ""])
        self.assertEqual([(e["do"], bool(e.get("by_hand")), "keep" in e, e["job"]) for e in L], [("file", True, False, "baker"), ("file", False, False, "baker"), ("file", False, True, "baker")], o)
        o = self.H("inbox", "--save", "--by", "ada")
        self.assertIn("Updated liv-moe--baker", o)  # she had applied already: the answers join her papers
        b = hire.Book(self.d)
        self.assertEqual((b.people["mia-dahl"]["links"], b.people["liv-moe"]["keep"]["until"], [d["kind"] for d in b.people["liv-moe"]["papers"]]), (["https://linkedin.com/in/mia"], "2028-01-11", ["resume", "answers"]))

    def test_typeform(self):
        self.ask()
        H = ["#", "What's your name?", "What's your *email*?", Q1, Q2, AI, KEEP.replace(" for 12 months after I apply", ""), "job", "from", "Response Type", "Start Date (UTC)", "Submit Date (UTC)", "Network ID"]
        o, L = self.form(H, ["k1", "Mia Dahl", "mia@x.example", A1, A2, "0", "1", "baker", "google", "completed", "2027-01-10 09:00:00", "2027-01-10 09:41:00", "n1"], ["k2", "Per", "per@x.example", A1, "", "", "", "baker", "", "partial", "2027-01-10 09:00:00", "", "n2"],
                         ["k3", "Bo", "bo@x.example", "", "", "1", "0", "zz", "", "completed", "2027-01-10 09:00:00", "2027-01-10 09:41:00", "n3"])
        self.assertEqual([e["do"] for e in L], ["file", "ask", "skip"], o)
        self.assertEqual((L[0]["source"], L[0].get("by_hand"), L[1].get("by_hand")), ("Google", None, True))
        self.assertIn("never sent it", o)
        self.assertNotIn("Per", o)
        self.assertIn("their full name", L[1]["why"])
        o = self.H("inbox", "--save", "--by", "ada")
        self.assertIn("didn't say for how long", o)
        self.assertNotIn("keep", hire.Book(self.d).people["mia-dahl"])

    def test_which_job_and_which_day(self):
        self.H("job", "-", "--by", "ada", data=dict(ONE, title="Miller"))
        H = ["Timestamp", "Name", "Email", "Resume", "Position"]
        cv = CV.format("Mia Dahl", "mia@x.example") + "word " * 40
        o, L = self.form(H, ["2/1/2026 9:00:00", "Mia Dahl", "mia@x.example", cv, "Miller"], ["5/1/2026 9:00:00", "Per Vik", "per@x.example", "https://evil.example/cv.pdf", "Baker"], ["2/1/2026 9:00:00", "Al Bo", "al@x.example", "", ""], name="x.csv")
        self.assertEqual((L[0]["job"], L[0]["resume"][-10:]), ("miller", "resume.txt"), o)
        e = {x["name"]: x for x in L}
        self.assertIn("the resume column holds something else", e["Per Vik"]["why"])
        self.assertIn("which job; a resume, or say it is fine without one; the day", e["Al Bo"]["why"])
        self.assertEqual(forms.days(["11/1/2027 9:00", "12/1/2027 9:00"]), ["2027-01-11", "2027-01-12"])  # the 11th, not a day in November
        self.assertEqual(forms.days(["1/2/2026", "1/3/2026"]), [None, None])
        self.assertEqual(forms.days(["1/2/2026", "1/13/2026"]), ["2026-01-02", "2026-01-13"])
        self.assertEqual(forms.days(["2026-01-02", "zz", ""]), ["2026-01-02", None, None])

    def test_other_files(self):
        self.no("Use inbox with this file", "import", self.csv(["Timestamp", "Name", "Email"], ["1/13/2027 9:00", "Al Bo", "a@x.example"]), "--job", "baker", "--by", "ada")
        self.assertIn("doesn't look like answers", self.H("inbox", self.csv(["Name", "Email"], ["Al Bo", "a@x.example"])))

    # -------- answers in a mail

    def test_mail_from_the_careers_page(self):
        self.ask()
        wrapped = Q1.replace(" and what", "\nand what")
        two = f"Hello,\n\nI would like to apply. My resume is attached.\n\n1. {wrapped}\n{A1}\n\n\n2. {Q2}\n\n{A2}\n\nHow I heard about this job: Indeed\n"
        self.mail("Mia Dahl <mia@x.example>", "Baker", two, ("cv.txt", CV.format("Mia Dahl", "mia@x.example")))
        self.mail("Per Vik <per@x.example>", "Baker", f"Hello,\n\nI would like to apply. My resume is attached.\n\n1. {Q1}\n\n\n2. {Q2}\n\n\nHow I heard about this job: \n", ("cv.txt", CV.format("Per Vik", "per@x.example")))
        o, L = self.look()
        self.assertEqual([(e["do"], e["source"], "answers" in e, "letter" in e) for e in L], [("file", "Indeed", True, False), ("file", "email", False, False)], o)
        self.H("inbox", "--save", "--by", "ada")
        t = slurp(os.path.join(self.d, "papers", "mia-dahl", "answers-1.txt"))
        self.assertEqual(t.strip(), f"We asked: {Q1}\n{A1}\n\nWe asked: {Q2}\n{A2}")

    def test_mail_from_a_form(self):
        self.ask()
        self.mail("Tally <notifications@tally.so>", "New response: Baker", f"Full name\nMia Dahl\n\nEmail\nmia@x.example\n\n{Q1}\n{A1}\n\nGender\nFemale\n\n{AI}\nNo\n\n{KEEP}\nYes\n\nHow did you hear about this job?\nFacebook\n")
        self.mail("Typeform <x@typeform.com>", "New response: Baker", f"Full name: Per Vik\nEmail: per@x.example\n{Q1}\n{A1}\n{AI}\n")
        o, L = self.look()
        self.assertEqual([(e["do"], e["name"], e["email"], e["source"], bool(e.get("by_hand")), "keep" in e) for e in L], [("file", "Mia Dahl", "mia@x.example", "Facebook", False, True), ("file", "Per Vik", "per@x.example", "careers form", True, False)], o)
        self.assertNotIn("Female", json.dumps(L) + slurp(L[0]["answers"]))

    def test_a_plain_mail_is_as_it_was(self):
        self.ask()
        self.mail("Mia Dahl <mia@x.example>", "Baker", "I'd like to apply. " + A1 + " I have thought about the shop for a long time, and I can start in the spring when my notice runs out.", ("cv.txt", CV.format("Mia Dahl", "mia@x.example")))
        o, L = self.look()
        self.assertIn("letter", L[0])
        self.assertNotIn("answers", L[0])


del Mail  # its own tests run in their own file

if __name__ == "__main__":
    unittest.main()
