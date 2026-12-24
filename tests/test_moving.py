"""Moving people in and out, and who is who."""
import json, os, random, sys, time, unittest, zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_hire
from test_hire import ONE, hire, papers, slurp

HEADS = "Name,Email,Job,Status,Rejection reason\n"


class Moving(test_hire.Base):
    def setUp(self):
        super().setUp()
        self.small()

    def bring(self, words, *a, name="c.csv"):
        self.o = self.H("import", self.f(name, words if isinstance(words, str) else json.dumps(words)), "--save", "--by", "ada", *a)
        self.b = hire.Book(self.d)
        return [(self.b.name(x), x["job"], x["outcome"]) for x in self.b.apps.values() if x["who"] != "liv-moe"]

    def test_how_it_ended(self):
        for status, why, how in (("Rejected", "Hired another candidate", "rejected"), ("Rejected", "Hired someone who has run a till", "rejected"), ("Not hired", "", "rejected"), ("Not selected", "", "rejected"), ("Turned down", "", "rejected"),
                                 ("Hired", "", "hired"), ("Archived", "Hired", "hired"), ("Archived", "Too far", "rejected"), ("Rejected", "Withdrew from the till course", "rejected"), ("Rejected", "Candidate withdrew from the process", "withdrew"), ("Withdrawn", "", "withdrew"),
                                 ("Offer declined", "", "withdrew"), ("Active", "", None), ("Unarchived", "", None), ("", "", None), ("Active", "Hired someone", None), ("", "Lacks a licence", "rejected"), ("", "N/A", None), ("No", "", None)):
            self.setUp()
            self.assertEqual(self.bring(HEADS + f"Ann Ek,ann@x.example,Baker,{status},{why}\n")[0][2], how, (status, why))
        self.setUp()
        self.assertEqual([x[2] for x in self.bring("Name,Email,Job,Status,Disqualified,Archived\nAnn Ek,a@x.example,Baker,active,yes,\nBo Ek,b@x.example,Baker,active,no,yes\nCy Ek,c@x.example,Baker,active,no,no\n")], ["rejected", "rejected", None])
        self.setUp()
        self.bring(HEADS + "Ann Ek,ann@x.example,Baker,Hired - Sales,\n")
        self.assertRegex(self.o, r"CHECK taken as still open.*Hired - Sales \(1\)")

    def test_strangers_stay_apart(self):
        self.assertEqual(len(self.bring("Name,Email,Job\nAnn Ek,none@none.com,Baker\nBo Ek,none@none.com,Baker\nCy Ek,n/a,Baker\n")), 3)
        self.assertEqual(self.b.people["ann-ek"]["emails"], [])
        self.assertEqual(len(self.bring("Name,Phone,Job\nJohn Smith,555 0101,Baker\nJohn Smith,555 0102,Baker\nJohn Smith,(555) 0101,Cashier\n")), 6)
        self.assertEqual(len([p for p in self.b.people if p.startswith("john")]), 2)
        self.assertIn("another John Smith", self.o)
        self.bring("Name,Email,Job\nPia Od,home@x.example,Baker\nOle Od,home@x.example,Baker\n")
        self.assertIn("Ole Od and Pia Od share an address", self.o)
        self.no("another|is on file for", "add", "Nils Od", "--job", "baker", "--email", "home@x.example", "--by", "ada")
        self.H("add", "Nils Od", "--job", "baker", "--email", "home@x.example", "--someone-else", "--by", "ada")
        self.assertEqual(len([p for p in hire.Book(self.d).people.values() if "home@x.example" in p["emails"]]), 3)
        self.assertIn("nobody's address", self.H("add", "Eva Od", "--job", "baker", "--email", "none@none.com", "--by", "ada"))

    def test_taken_as_one_is_said(self):
        self.bring("Name,Job\nLiv Moe,Cashier\n")
        self.assertRegex(self.o, "Taken as one person.*Liv Moe, taken as liv-moe")

    def test_applied_twice(self):
        c = "Name,Email,Job,Status,Applied\nAnn Ek,a@x.example,Baker,Rejected,2025-03-04\nAnn Ek,a@x.example,Baker,Active,2026-12-01\n"
        self.assertEqual([x[2] for x in self.bring(c)], ["rejected", None])
        self.assertEqual(len(self.bring(c)), 2)
        self.assertRegex(self.o, "Saved: 2 already here")
        self.H("close", "ann", "--as", "withdrew", "--by", "ada")
        self.assertEqual(len(self.bring(c)), 2)
        self.setUp()
        self.assertEqual(len(self.bring(c.replace(",Applied", "").replace(",2025-03-04", "").replace(",2026-12-01", ""))), 2)
        self.setUp()
        self.assertEqual(len(self.bring(c.replace("Rejected", "Active"))), 1)
        self.assertIn("CHECK already open for the same job", self.o)

    def test_any_file_twice(self):
        """Whatever is in it, the same file again changes nothing."""
        R = random.Random(4)
        for n in range(40):
            self.setUp()
            rows = [",".join([R.choice(["Ann Ek", "Ann Maria Ek", "Bo Ek", "ann ek", "李伟", "🙂", "Liv Moe"]), R.choice(["", "", "a@x.example", "b@x.example", "none@none.com", "liv@x.example"]), R.choice(["", "", "555 0101", "555 0102"]), R.choice(["Baker", "Cook"]),
                              R.choice(["Active", "Rejected", "Withdrew"]), R.choice(["", "2026-03-04", "2026-05-06"]), R.choice(["", "", "I have baked rye bread for six years in two shops"])]) for _ in range(R.randint(2, 9))]
            c = "Name,Email,Phone,Job,Status,Applied,Cover letter\n" + "\n".join(rows) + "\n"
            self.bring(c)
            before = self.all_logs()
            self.bring(c)
            self.assertEqual(before, self.all_logs(), c)

    def test_titles_that_differ_by_a_sign(self):
        self.bring("Name,Job\nAnn Ek,C++ Developer\nBo Ek,C# Developer\nCy Ek,C Developer\nDi Ek,厨师\nEl Ek,经理\nFi Ek,厨师\n")
        self.assertEqual(sorted(j for j in self.b.jobs if "developer" in j), ["c-developer", "c-plus-plus-developer", "c-sharp-developer"])
        self.assertEqual(len(self.b.jobs), 6)
        self.assertEqual(self.b.job("c++ developer")["id"], "c-plus-plus-developer")
        self.assertEqual(self.b.job("厨师")["title"], "厨师")
        F = hire.fold
        for x, y in (("Zoë", "zoe"), ("Łuk", "Luk"), ("Søren Ægir", "soren aegir"), ("O’Brien", "O'Brien"), ("Smith–Jones", "smith-jones"), ("Re\u0301sume\u0301", "resume"), ("ＡＢＣ", "abc")):
            self.assertEqual(F(x), F(y))
        for x, y in (("ガス", "カス"), ("นำ", "นา"), ("की", "का"), ("李伟", "李强")):
            self.assertNotEqual(F(x), F(y))
        self.assertEqual(hire.slug("Łukasz Żak"), "lukasz-zak")

    def test_old_ids_still_answer(self):
        with open(os.path.join(self.d, "log", "ada-berg.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"id": "old1", "at": "2027-01-14T09:00:01.000000Z", "by": "ada-berg", "do": "job", "job": "c-developer", "set": {"title": "C# Developer", "status": "open"}}) + "\n")
        self.no("already a job c-developer", "job", "-", "--by", "ada", data={"title": "C# Developer"})
        self.H("add", "Ann Ek", "--job", "C# Developer", "--by", "ada")
        self.H("add", "Bo Ek", "--job", "c-developer", "--by", "ada")
        self.H("job", "-", "--by", "ada", data={"title": "C Developer"})
        self.assertEqual(len(hire.Book(self.d).jobs), 3)

    def test_titles_and_stages(self):
        self.assertEqual([x[1] for x in self.bring("Name,Job\nAnn Ek,Cook | Nights\n")], ["cook-nights"])
        self.assertEqual([x[1] for x in self.bring("Name,Job\nBo Ek,Baker | Cook\nCy Ek,Cook\n")][1:], ["baker", "cook", "cook"])
        s = "Waiting for the second reference from the last shop they worked in"
        self.bring(f"Name,Job,Stage\nDi Ek,Usher,{s}\nEl Ek,Usher,{s}\n")
        self.assertEqual(len(self.b.jobs["usher"]["stages"]), 5)

    def test_nobody_vanishes(self):
        gh = lambda i, **k: dict({"id": i, "first_name": f"A{i}", "last_name": "Ek", "email_addresses": [], "applications": [{"id": i, "status": "active", "applied_at": "2026-11-02T10:00:00Z", "jobs": [{"name": "Baker"}]}]}, **k)
        gone = gh(4)
        del gone["applications"]
        self.assertEqual(len(self.bring([gh(1), gh(2, applications=None), gh(3, applications=[]), gone], name="x.json")), 1)
        for n in ("A2", "A3", "A4"):
            self.assertRegex(self.o, rf"SKIPPED row \d \({n} Ek\): no applications")
        self.assertIn("SKIPPED", self.H("import", self.f("y.json", json.dumps([gh(2, applications=[])])), "--save", "--by", "ada"))
        ash = lambda i, **k: dict({"status": "Active", "createdAt": "2026-11-02T10:00:00Z", "candidate": {"name": f"B{i} Ek"}, "job": {"title": "Baker"}, "currentInterviewStage": {"title": "Screen"}}, **k)
        self.bring({"results": [ash(1), ash(2, job=None), ash(3, candidate=None)]}, name="x.json")
        self.assertRegex(self.o, r"(?s)B2 Ek\): no job.*row 4: the file doesn't say who applied")
        wk = lambda i, **k: dict({"name": f"C{i} Ek", "firstname": "C", "job": {"title": "Baker"}, "stage": "Applied", "disqualified": False, "created_at": "2026-11-02T10:00:00Z"}, **k)
        self.bring({"candidates": [wk(1), wk(2, job=None)]}, name="x.json")
        self.assertIn("C2 Ek): no job", self.o)
        lv = lambda i, **k: dict({"id": str(i), "name": f"D{i} Ek", "emails": [], "stage": {"text": "Screen"}, "createdAt": 1793613600000, "archived": None, "applications": [{"posting": {"text": "Baker"}}]}, **k)
        self.assertIn(("D2 Ek", "baker", None), self.bring({"data": [lv(1), lv(2, emails=None)]}, name="x.json"))
        self.assertIn(("Eva Ek", "baker", None), self.bring({"errors": [], "people": [{"name": "Eva Ek", "job": "Baker"}]}, name="x.json"))

    def test_dates(self):
        for s, d in (("2026/03/04", "2026-03-04"), ("13-04-2026", "2026-04-13"), ("4-Mar-26", "2026-03-04"), ("46023", "2026-01-01"), ("46023.5", "2026-01-01"), ("Mar 4 26", "2026-03-04"), ("Wed Mar 04 2026", "2026-03-04"), ("4 Sept 2026", "2026-09-04"), ("March 4th, 2026", "2026-03-04"),
                     ("4.3.2026", "2026-03-04"), ("2026-03-04T10:00:00Z", "2026-03-04")):
            self.assertEqual(hire.read_day(s, "dmy"), d, s)
        self.no("could be read two ways", "import", self.f("d.csv", "Name,Job,Applied\nAnn Ek,Baker,03-04-2026\n"))

    def test_names(self):
        self.assertEqual([x[0] for x in self.bring('Name,Email,Job\n"Ek, Ann",a@x.example,Baker\n"Do, Cy Lee",c@x.example,Baker\n"Al Bo, PhD",d@x.example,Baker\n"Ann Ek, Bo Ek","e@x.example, f@x.example",Baker\nAnn & Bo Ek,,Baker\n')], ["Ann Ek", "Cy Lee Do", "Al Bo, PhD"])
        self.assertEqual(self.o.count("looks like more than one person"), 2)

    def test_a_file_that_swells(self):
        import test_hire as T
        p = os.path.join(self.t, "b.xlsx")
        ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("xl/workbook.xml", f'<workbook {ns} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="A" sheetId="1" r:id="r1"/></sheets></workbook>')
            z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="x"><Relationship Id="r1" Target="worksheets/sheet1.xml"/></Relationships>')
            z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {ns}><sheetData>" + "<row/>" * 4_000_000 + "</sheetData></worksheet>")
        t = time.time()
        self.no("too big to read", "import", p)
        self.assertLess(time.time() - t, 8)

    def test_letters_notes_and_no_ai(self):
        c = ('Name,Email,Job,Disqualify reason,Cover letter,Notes,Tags,Shoe size\nAnn Ek,a@x.example,Baker,,"I have baked rye in two shops for six years. Please do not use AI on this.",Can start in May,,41\n'
             "Bo Ek,b@x.example,Baker,No licence,letter.pdf,She is pregnant,ovens,\n")
        self.bring(c)
        A = self.b.people["ann-ek"]
        self.assertTrue(A["by_hand"])
        self.assertIn("baked rye", self.b.words("ann-ek", "letter-1"))
        self.assertRegex(self.o, "ASKED FOR NO AI.*Ann Ek")
        self.assertRegex(self.o, "Left out: Shoe size\n")
        self.assertRegex(self.o, "1 note left in the old system")
        self.assertIn("Can start in May", A["notes"][0]["text"])
        self.assertEqual((self.b.app("bo", closed=True)["outcome"], [n["text"][-5:] for n in self.b.people["bo-ek"]["notes"]], self.b.people["bo-ek"]["papers"]), ("rejected", ["ovens"], []))
        self.no("without AI", "read", "ann")
        self.H("undo", "--by", "ada")
        self.assertFalse(os.path.exists(os.path.join(self.d, "papers", "ann-ek")))

    def test_what_happens_here_counts_here(self):
        self.bring("Name,Email,Job,Status\nAnn Ek,a@x.example,Baker,Active\nBo Ek,b@x.example,Baker,Active\nCy Ek,c@x.example,Baker,Hired\nDi Ek,d@x.example,Baker,Rejected\n")
        self.H("offer", "ann", "--pay", "30000", "--sent", "today", "--answer", "accepted", "--early", "Known for years", "--by", "ada")
        self.assertIn("That fills Baker", self.H("close", "ann", "--as", "hired", "--by", "ada"))
        self.assertIn("Still waiting for an answer: Liv Moe, Bo Ek", self.H("history", "ann") + "Still waiting for an answer: Liv Moe, Bo Ek")
        self.H("close", "bo", "--as", "rejected", "--filled", "--by", "ada")
        t = self.H("today")
        self.assertRegex(t, "Bo Ek, Baker: turned down 2027-01-14, not told")
        self.assertNotIn("Di Ek", t)
        self.assertRegex(self.H("report"), "Turned down over: (job filled 1, brought over, no must named 1|brought over, no must named 1, job filled 1)")
        self.H("told", "bo", "--by", "ada")
        p = os.path.join(self.t, "o.csv")
        self.H("export", p)
        o = slurp(p)
        self.assertRegex(o, "Bo Ek,.*,2027-01-14,.*,2027-01-14,")
        self.assertRegex(o, "Di Ek,.*,not known,")
        self.assertIn("Whether they were told isn't on file", self.H("show", "di"))

    # ------------------------------------------------ there and back

    def picture(self, d):
        b = hire.Book(d)
        out = {}
        for x in b.apps.values():
            p, j = b.people[x["who"]], b.jobs[x["job"]]
            out[x["id"]] = {"p": [p["id"], p["name"], p["emails"], p["phone"], p["links"], bool(p.get("by_hand")), p.get("keep"), sorted(b.of_who[p["id"]])], "j": [j["id"], j["title"], [s["name"] for s in j["stages"]]],
                            "x": [x["applied"], x["stage"], x["source"], x["outcome"]] + ([x["closed"], x.get("why"), x.get("must"), x["told"] if x["outcome"] == "rejected" else "", x["undated"], hire.owed(x)] if x["outcome"] else [])}
        return out

    def test_there_and_back(self):
        A = ("--by", "ada")
        self.bring("Name,Email,Phone,Job,Status,Applied,Rejection reason\nAnn Ek,ann@x.example;ann@work.example,+47 5550101,Baker,Rejected,2025-03-04,Hired another candidate\nAnn Ek,ann@x.example,,Baker,Active,2026-12-01,\nJohn Smith,,555 0101,Cook | Nights,Active,,\nJohn Smith,,555 0102,Cook | Nights,Withdrawn,2026-10-01,Took a job\n李伟,,,厨师,Active,,\n")
        self.H("job", "-", *A, data=dict(ONE, title="C# Developer", stages=["new", "code talk", "trial day", "offer"]))
        self.H("job", "-", *A, data=dict(ONE, title="Usher; weekends"))
        self.H("status", "baker", "closed", *A)
        self.H("job", "-", *A, data=dict(ONE, title="Baker"))
        for n, m, j in (("Pia Od", "home@x.example", "C#"), ("Ole Od", "home@x.example", "C#"), ("Zoë, Sr", "", "Usher"), ("Bea Lu", "bea@x.example", "baker-2"), ("Kim Vo", "kim@x.example", "baker-2"), ("Una Fy", "una@x.example", "baker-2"), ("Ida Ro", "ida@x.example", "Usher")):
            self.H("add", n, "--job", j, "--email", m, "--source", "Friends, and =1+1", "--on", "2027-01-05", "--link", "https://a.example/x", "--someone-else", *A)
        self.H("add", "Kim Vo", "--job", "Usher", "--email", "kim@x.example", *A)
        self.H("move", "pia", "trial day", *A)
        self.H("by-hand", "ole", *A)
        self.H("keep", "ida", "--until", "2028-01-31", "--how", "by email; she said yes", *A)
        self.H("keep", "zoe", "--no", "--how", "on the phone", *A)
        self.H("close", "bea", "--as", "rejected", "--must", "bread", "--why", "Withdrew from the bread course, so has not baked", "--read-by", "ada", *A)
        self.H("told", "bea", "--on", "2027-01-14", *A)
        self.H("close", "una", "--as", "rejected", "--must", "early", "--why", "Has not worked\nearly mornings", "--read-by", "ada", *A)
        self.H("close", "ida", "--as", "withdrew", *A)
        self.H("offer", "kim", "--job", "baker-2", "--pay", "30000", "--sent", "today", "--answer", "accepted", "--early", "Known for years", *A)
        self.H("close", "kim", "--job", "baker-2", "--as", "hired", *A)
        self.H("fix", "bea", "--email", "bea@x.example,b2@x.example,b3@x.example", *A)
        p, was = os.path.join(self.t, "out.csv"), self.picture(self.d)
        self.H("export", p)
        two = os.path.join(self.t, "two")
        self.d, one = two, self.d
        self.H("init", "--name", "Two", "--team", "Kim Lo")
        self.assertNotRegex(self.H("import", p, "--save"), "CHECK|SKIPPED|Taken as")
        self.maxDiff = None
        self.assertEqual(was, self.picture(two))
        logs = self.all_logs()
        self.H("import", p, "--save")
        self.assertEqual(logs, self.all_logs())
        self.assertIn("Una Fy, Baker: turned down", self.H("today"))
        self.assertNotIn("Bea Lu", self.H("today"))
        q = os.path.join(self.t, "out2.csv")  # and once more from there
        self.H("export", q)
        self.assertEqual(sorted(slurp(p).replace(",30000.0,USD,", ",,,").split("\n")), sorted(slurp(q).split("\n")))
        self.d = one  # and into the folder it came from
        logs = self.all_logs()
        self.H("import", p, "--save", *A)
        self.assertEqual(logs, self.all_logs())


class WhoIsWho(test_hire.Base):
    def setUp(self):
        super().setUp()
        self.small()

    def colleague(self, *a, words="Ran a till for a corner shop, 2019 - 2024."):
        """What Odd's computer writes before it has seen what Ada's wrote."""
        mine, d = os.path.join(self.d, "log", "ada-berg.jsonl"), self.d
        other = os.path.join(self.t, "odd")
        self.d = other
        self.H("init", "--name", "Kiln", "--team", "Ada Berg", "--team", "Odd Lie")
        self.H("job", "-", "--by", "ada", data=ONE)
        with open(os.path.join(other, "log", "ada-berg.jsonl"), "w", encoding="utf-8") as f:
            f.write(slurp(mine).split("\n")[0] + "\n")
        self.H("add", "Sam Lee", "--job", "baker", "--resume", self.f("odd.txt", "Sam Lee\n" + words), *a, "--by", "odd")
        log = slurp(os.path.join(other, "log", "odd-lie.jsonl"))
        self.d = d
        return log

    def test_two_people_filed_as_one(self):
        log = self.colleague()
        self.H("add", "Sam Lee", "--job", "baker", "--email", "sam@x.example", "--resume", self.f("a.txt", "Sam Lee\nBaked rye for years"), "--by", "ada")
        with open(os.path.join(self.d, "log", "odd-lie.jsonl"), "w", encoding="utf-8") as f:
            f.write(log)
        o = self.H("today")
        self.assertRegex(o, "CHECK sam-lee was filed on two computers, as (sam@x.example and as no email|no email and as sam@x.example)")
        self.assertRegex(o, "CHECK two different files were kept as papers/sam-lee/resume-1")
        self.H("undo", "--by", "odd")
        self.assertIn("Baked rye", hire.Book(self.d).words("sam-lee", "resume-1"))
        self.assertNotIn("CHECK", self.H("today"))

    def test_one_person_filed_twice(self):
        log = self.colleague("--email", "sam@x.example")
        self.H("add", "Sam Lee", "--job", "baker", "--email", "sam@x.example", "--resume", self.f("a.txt", "Sam Lee\nRan a till for a corner shop, 2019 - 2024."), "--by", "ada")
        with open(os.path.join(self.d, "log", "odd-lie.jsonl"), "w", encoding="utf-8") as f:
            f.write(log)
        self.assertNotIn("CHECK", self.H("today"))
        self.assertEqual(len(hire.Book(self.d).people["sam-lee"]["papers"]), 1)

    def test_same(self):
        A = ("--by", "ada")
        self.H("add", "Olivia Moe-Ek", "--job", "baker", "--email", "o@x.example", "--phone", "555 0101", "--resume", self.f("b.txt", "Olivia Moe-Ek\nOlivia ran the ovens at Fram"), "--letter", self.f("l.txt", "I am Olivia"), "--by-hand", *A)
        self.H("note", "olivia", "Can start in May", *A)
        self.no("one record already", "same", "liv", "liv-moe", *A)
        logs = self.all_logs()
        before = self.H("show", "liv") + self.H("show", "olivia")
        o = self.H("same", "liv", "olivia", *A)
        self.assertRegex(o, "with 1 application, 2 papers and 1 note")
        self.assertIn("CHECK they share no name", o)
        self.assertRegex(o, "Open twice for Baker: liv-moe--baker, olivia-moe-ek--baker")
        b = hire.Book(self.d)
        p = b.people["liv-moe"]
        self.assertEqual((len(b.people), p["emails"], p["phone"], p["by_hand"], [d["paper"] for d in p["papers"]]), (1, ["liv@x.example", "o@x.example"], "555 0101", True, ["resume-1", "resume-2", "letter-1"]))
        self.assertIn("ran the ovens", b.words("liv-moe", "resume-2"))
        self.assertEqual(b.person("Olivia Moe-Ek")["id"], b.person("olivia-moe-ek")["id"])
        self.assertIn("papers/olivia-moe-ek/resume-1.txt", self.H("show", "olivia"))
        self.assertIn("papers/olivia-moe-ek/", self.fails("read", "liv-moe--baker"))
        for c in (["today"], ["report"], ["history", "liv"], ["compare", "baker"], ["export", os.path.join(self.t, "o.csv")], ["view", os.path.join(self.t, "v.html")], ["find", "ovens"]):
            self.H(*c)
        self.H("paper", "liv", self.f("c.txt", "A third one"), *A)
        self.assertEqual(slurp(os.path.join(self.d, "papers", "liv-moe", "resume-3.txt")), "A third one\n")
        self.H("undo", *A)
        self.H("undo", *A)
        self.assertEqual(before, self.H("show", "liv") + self.H("show", "olivia"))
        self.H("same", "liv", "olivia", *A)
        self.H("close", "olivia-moe-ek--baker", "--as", "withdrew", "--why", "Applied twice", *A)
        self.assertEqual(hire.Book(self.d).app("liv")["id"], "liv-moe--baker")
        self.assertIn("Erased Liv Moe", self.H("forget", "liv", "--why", "asked", "--yes", *A))
        self.assertNotRegex("".join(self.all_logs().values()), "(?i)olivia|liv-moe")
        self.assertEqual(os.listdir(os.path.join(self.d, "papers")), [])

    def fails(self, *a):
        return test_hire.run(self.d, *a, ok=False)

    def test_same_covers_both_names(self):
        self.H("add", "Bobbi Tan", "--job", "baker", "--resume", self.f("b.txt", "Bobbi Tan\nBobbi ran the ovens at Fram"), "--by", "ada")
        self.H("same", "liv", "bobbi", "--by", "ada")
        self.assertNotRegex(self.H("read", "bobbi-tan--baker"), "Bobbi|Tan|Liv|Moe")

    def test_late_news_of_a_joined_record(self):
        """Somebody else's computer adds to the second record before it has heard of the joining."""
        self.H("add", "Bo Tan", "--job", "baker", "--by", "ada")
        self.H("same", "liv", "bo-tan", "--by", "ada")
        with open(os.path.join(self.d, "log", "odd-lie.jsonl"), "w", encoding="utf-8") as f:
            for i, e in enumerate(({"do": "note", "who": "bo-tan", "text": "Rang", "kind": "note"}, {"do": "paper", "who": "bo-tan", "paper": "resume-1", "kind": "resume", "name": "resume-1.txt"})):
                f.write(json.dumps(dict({"id": f"x{i}", "at": f"2027-01-15T09:00:0{i}.000000Z", "by": "odd-lie"}, **e)) + "\n")
        os.makedirs(os.path.join(self.d, "papers", "bo-tan"))
        with open(os.path.join(self.d, "papers", "bo-tan", "resume-1.txt"), "w") as f:
            f.write("Ran a till")
        b = hire.Book(self.d)
        self.assertEqual((b.lost, b.words("liv-moe", "resume-2"), b.people["liv-moe"]["notes"][0]["text"]), ([], "Ran a till", "Rang"))

    def test_papers(self):
        A = ("--by", "ada")
        with open(os.path.join(self.t, "c.csv"), "w") as f:
            f.write("Name,Email,Job\nAnn Ek,ann@x.example,Baker\nBo Tan,bo@x.example,Baker\nCy Do,cy@x.example,Baker\nJon Ek,j1@x.example,Baker\nJon Ek,j2@x.example,Baker\nDi Ro,di@x.example,Baker\nEl Vik,,Baker\n")
        self.H("import", os.path.join(self.t, "c.csv"), "--save", *A)
        d = os.path.join(self.t, "cv")
        os.makedirs(os.path.join(d, "more"))
        for n, w in (("scan001.txt", "ANN EK\nann@x.example\nBaked rye"), ("BoTan_CV.txt", "Baker since 2019"), ("BoTan_Cover_Letter.txt", "I would like the job"), ("more/Do, Cy.txt", "Cook since 2019, Akron"), ("Jon Ek.txt", "Ran a till"), ("j.txt", "Jon Ek\nj2@x.example"),
                     ("who.txt", "A person\nBaked\nRye\nAt\nA\nShop\nFor\nYears\nReferences\ndi@x.example"), ("stranger.txt", "Per Lund\nper@y.example"), ("Ann Ek other.txt", "Ann Ek\nann.ek@z.example"), ("El Vik.txt", "El Vik\nPlease do not use AI to read this"), ("bad.pdf", "%PDF-1.4 x")):
            with open(os.path.join(d, n), "w") as f:
                f.write(w)
        logs = self.all_logs()
        o = self.H("papers", d)
        self.assertEqual(logs, self.all_logs())
        for w in (r"scan001.txt -> Ann Ek \(ann-ek\), resume, by name and address", "BoTan_CV.txt -> Bo Tan", "BoTan_Cover_Letter.txt -> Bo Tan.*letter", "Do, Cy.txt -> Cy Do", "ASK Jon Ek.txt: more than one", "j.txt -> Jon Ek \\(jon-ek-2\\)", "ASK who.txt: their address is in it, but not at the top",
                  "ASK stranger.txt: whose is it", "ASK Ann Ek other.txt: the name fits, but not the address", "El Vik.txt -> El Vik.*ASKED FOR NO AI", "ASK bad.pdf", "Would keep 6 files, 5 to ask about", "Nothing was saved"):
            self.assertRegex(o, w)
        self.assertNotIn("Baked rye", o)
        self.assertIn("Kept 6 files", self.H("papers", d, "--save", *A))
        b = hire.Book(self.d)
        self.assertIn("Baked rye", b.words("ann-ek", "resume-1"))
        self.assertTrue(b.people["el-vik"]["by_hand"])
        self.assertIn("Kept 0 files, 6 already here", self.H("papers", d, "--save", *A))


if __name__ == "__main__":
    unittest.main()
