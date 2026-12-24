"""Where one piece meets another: what only shows once joining, forms, work samples, complaints, offers and erasing are used together."""
import json, os, re, shutil, sys, unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_hire import hire, slurp
from test_inbox import CV
from test_reach import AI, KEEP, Q1, QS, Reach as Shared

HEADS = ["Submission ID", "Submitted at", "Full name", "Email", "Phone", "Job", Q1, AI, KEEP]
SAMPLE = {"task": "A made-up shop is out of flour at 4 am. What do you do? AI tools are fine.", "covers": ["early"], "minutes": 45, "days": 5, "who": ["Ada Berg", "Odd Lie"]}
SUE = "Your manager asked me about my kids last time, and I have spoken to a lawyer about it."
YES = ("--agreed", "Ruth Adler, today", "--by", "ada")
FOUND = [{"must": "bread", "shown": "yes", "quote": "Baked rye for Fram bakery"}, {"must": "early", "shown": "no"}]


class Seams(Shared):
    def row(self, i, name, mail, words, no_ai="", keep="", job="Baker", phone=""):
        return [i, "2027-01-12 09:00:00", name, mail, phone, job, words, no_ai, keep]

    def auto(self, *rows):
        return self.H("inbox", self.csv(HEADS, *rows), "--auto", "--by", "ada")

    def b(self):
        return hire.Book(self.d)

    def judged(self, who="liv"):
        """A work sample that Ada has judged and Odd hasn't. Returns its code."""
        self.H("job", "-", "--id", "baker", "--by", "ada", data={"sample": SAMPLE})
        self.H("sample", who, "--by", "ada")
        self.H("sample", who, "--back", self.f("w.txt", "Liv Moe here. I would ring the mill first, then the shop next door."), "--by", "ada")
        c = self.b().code(self.b().app(who))
        self.H("card", c + "-ada-berg", "-", "--by", "ada", data=self.card("Rang nobody and waited", 1))
        return c

    def card(self, why="Rang the mill first and said why", n=4):
        return {"ratings": {"early": {"score": n, "why": why}}, "call": "yes"}

    # -------- a complaint, however it comes

    def test_a_complaint_on_a_form(self):
        self.ask()
        o = self.auto(self.row("a", "Eva Ro", "eva@x.example", SUE), self.row("b", "Per Vik", "per@x.example", "Rye, for Fram."))
        self.assertRegex(o, r"Filed \(1\)\n  Per Vik(.|\n)*Eva Ro, new today: what they wrote may hold a complaint")
        self.assertNotIn("lawyer", o)
        L = self.plan()
        L[0]["do"] = "file"
        with open(os.path.join(self.d, ".mail", "plan.json"), "w") as f:
            json.dump(L, f)
        self.assertRegex(self.H("inbox", "--save", "--by", "ada"), "may hold a complaint.*note eva-ro")

    def test_a_complaint_in_a_first_mail(self):
        for n, more in (("Eva Ro", ""), ("Per Vik", " I want the job of baker all the same, since I have baked bread for shops for many years and like the hours that nobody else likes.")):
            self.mail(f"{n} <{n[:3]}@x.example>", "Application: Baker", SUE + more, ("cv.txt", CV.format(n, "")))
        self.assertRegex(self.H("inbox", self.m, "--auto", "--by", "ada"), r"sort out \(2\)\n.*may hold a complaint.*\n.*may hold a complaint")

    def test_whoever_judges_isnt_told_who_complained(self):
        c = self.judged()
        self.H("team", "add", "Una Fy")
        self.H("note", "liv", SUE, "--kind", "received", "--by", "ada")
        for a in (["card", c + "-odd-lie", "-"], ["interview", "--id", c + "-odd-lie", "--with", "Una Fy"], ["found", c, "-", "--sample"]):
            self.no(f"nothing about {c} can be saved", *a, "--by", "odd", data=self.card() if a[0] == "card" else [{"must": "early", "shown": "yes", "quote": "I would ring the mill first"}])
        self.H("card", c + "-odd-lie", "-", "--by", "odd", "--agreed", "Ruth Adler, today", data=self.card())
        self.no("Liv Moe complained", "move", "liv", "offer", "--by", "ada", "--early", "we must")

    def test_a_complaint_after_being_asked_back(self):
        self.H("close", "liv", "--as", "rejected", "--must", "early", "--why", "Has never worked before six", "--read-by", "ada", "--by", "ada")
        self.H("told", "liv", "--by", "ada")
        self.H("job", "-", "--by", "ada", data={"title": "Clerk", "status": "draft", "musts": [{"key": "till", "what": "Has run a till"}]})
        self.assertNotIn("complained", self.H("again", "clerk", "--asked", "liv", "Would you like to hear about this one?", "--by", "ada"))
        self.H("note", "liv", SUE, "--kind", "received", "--by", "ada")
        o = self.H("today")
        self.assertIn("A complaint, before anything else (1)", o)
        self.assertNotIn("Wrote to you", o)
        self.assertIn("CHECK they complained on", self.H("again", "clerk", "--asked", "liv", "And this one?", "--by", "ada"))

    # -------- a code is not a way to the name

    def test_nothing_turns_a_code_into_a_name(self):
        c = self.judged()
        for a in (["complaint", c], ["keep", c, "--no", "--how", "by mail"], ["move", c, "offer"], ["times", c], ["sample", c], ["told", "liv", c], ["reopen", c], ["offer", c, "--pay", "1"], ["interview", c, "--name", "Bake", "--at", "+1d 10:00"],
                  ["close", c, "--as", "withdrew"], ["close-all", "baker", "-"], ["show", c]):
            self.no("still being judged without the name", *a, *(["--by", "odd"] if a[0] not in ("show", "times") else []), data=[{"who": c, "must": "early", "why": "Rang nobody and waited there"}])
        o = self.H("find", "ring the mill")
        self.assertRegex(o, "0 people matched\nWork samples that are still being judged weren't searched: 1")
        for a in (["read", c, "--sample"], ["kit", c + "-odd-lie"], ["recap", "--by", "odd"], ["history"], ["today"]):
            self.assertNotIn("Rang nobody", self.H(*a))
        self.H("card", c + "-odd-lie", "-", "--by", "odd", data=self.card())
        self.assertIn("Liv Moe, in work-1", self.H("find", "ring the mill"))
        self.assertIn("Liv Moe", self.H("show", c))

    # -------- what comes in after the papers were read

    def test_answers_after_the_papers_were_read(self):
        self.ask()
        self.H("found", "liv", "-", "--by", "ada", data=FOUND)
        self.assertIn("Nothing left", self.H("read", "--next", "baker"))
        self.auto(self.row("a", "Liv Moe", "liv@x.example", "Rye. Every shift began at three in the morning."))
        o = self.H("today")
        self.assertIn("CHECK Baker: something came in from 1 person after their papers were read", o)
        self.assertNotIn("musts have changed", o)
        self.assertRegex(self.H("compare", "baker"), "NOT READ YET: answers-1")
        self.no("answers-1 came in after", "close", "liv", "--as", "rejected", "--must", "early", "--why", "Has never worked before six", "--by", "ada")
        self.assertRegex(self.H("read", "--next", "baker"), "answers-1 has come in since. Look only for: bread, early")
        self.H("found", "liv", "-", "--by", "ada", data=[FOUND[0], {"must": "early", "shown": "yes", "quote": "Every shift began at three in the morning"}])
        self.assertIn("Nothing left", self.H("read", "--next", "baker"))
        self.assertNotIn("NOT READ YET", self.H("show", "liv"))

    def test_a_work_sample_is_not_a_late_paper(self):
        self.H("found", "liv", "-", "--by", "ada", data=FOUND)
        self.judged()
        self.assertIn("Nothing left", self.H("read", "--next", "baker"))

    # -------- one person, two records

    def test_same_name_on_a_form(self):
        self.ask()
        self.assertRegex(self.form(HEADS, self.row("a", "Liv Moe", "other@y.example", "Rye"))[0], "ASK Liv Moe.*the same person as liv-moe: set same_as, or someone_else to true")

    def two(self):
        self.H("add", "Liv B Moe", "--job", "baker", "--email", "lb@y.example", "--phone", "+47 555 010 1234", "--resume", self.f("c.txt", "Liv B Moe\nBaked wheat for Lund bakery.\n"), "--by", "odd")

    def test_parted_after_one_was_read_from_the_other(self):
        self.two()
        self.H("same", "liv-moe", "liv-b-moe", "--by", "ada")
        i = [e["id"] for e in self.b().events if e["do"] == "same"][0]
        self.H("found", "liv-moe--baker", "-", "--by", "ada", data=[{"must": "bread", "shown": "yes", "quote": "Baked wheat for Lund bakery"}, FOUND[1]])
        self.no("rests on that:.*papers read", "undo", i, "--by", "ada")
        self.H("undo", "--by", "ada")
        self.H("undo", i, "--by", "ada")
        self.assertEqual(sorted(self.b().people), ["liv-b-moe", "liv-moe"])

    def test_joined_on_two_computers(self):
        self.two()
        L = {}
        copy = os.path.join(self.t, "copy")
        shutil.copytree(self.d, copy)
        for by, (p, q) in (("ada", ("liv-moe", "liv-b-moe")), ("odd", ("liv-b-moe", "liv-moe"))):
            shutil.rmtree(self.d)
            shutil.copytree(copy, self.d)
            self.H("same", p, q, "--by", by)
            L[by] = slurp(next(os.path.join(self.d, "log", f) for f in os.listdir(os.path.join(self.d, "log")) if f.startswith(by)))
        for by, words in L.items():
            with open(os.path.join(self.d, "log", {"ada": "ada-berg", "odd": "odd-lie"}[by] + ".jsonl"), "w", encoding="utf-8") as f:
                f.write(words)
        b = self.b()
        self.assertEqual((len(b.people), len(b.lost), len(b.apps)), (1, 0, 2))
        self.assertNotIn("no longer fit", self.H("today"))

    def test_erased_with_everything(self):
        self.ask()
        self.two()
        self.H("add", "Tor Lie", "--job", "baker", "--by", "ada")
        self.H("note", "tor", "Ring (555) 010-1234 for a reference", "--by", "odd")
        self.H("adjust", "liv-b-moe", "step-free room near the entrance", "--by", "ada")
        self.H("offer", "liv-b-moe", "--pay", "400000", "--early", "we must", "--sent", "today", "--reply-by", "+7d", "--by", "ada")
        self.H("offer", "liv-b-moe", "--pay", "410000", "--by", "ada")
        self.H("same", "liv-moe", "liv-b-moe", "--by", "odd")
        self.judged("liv-moe--baker")
        self.H("form", "baker")
        self.H("config", "site=https://x.example")
        self.H("site")
        self.H("view", os.path.join(self.d, "page.html"))
        self.H("live", "out", os.path.join(self.d, "live"))
        self.H("inbox", self.csv(HEADS, self.row("a", "Liv Moe", "third@z.example", "Rye", phone="555 010 1234")))
        old = slurp(os.path.join(self.d, "log", "odd-lie.jsonl"))
        o = self.H("forget", "liv-moe", "--why", "she asked and we checked", "--yes", "--by", "ada")
        self.assertRegex(o, r'CHECK "\(555\) 010-1234" is still mentioned.*Tor Lie: a note')
        self.assertIn("page.html", o)
        self.H("forget", "--words", "(555) 010-1234", "--yes", "--by", "ada")

        def left():
            F = {os.path.relpath(os.path.join(d, f), self.d): os.path.join(d, f) for d, _, F in os.walk(self.d) for f in F if f != ".lock"}
            return [(w, f) for f, p in F.items() for w in ("liv moe", "liv b moe", "liv-", "010-1234", "010 1234", "liv@", "lb@", "third@") if w in f.lower() + slurp(p).lower()]
        self.assertEqual(left(), [])
        with open(os.path.join(self.d, "log", "odd-lie.jsonl"), "w", encoding="utf-8") as f:
            f.write(old)
        self.assertIn("forget --clean", self.H("today"))
        self.assertEqual(sorted(self.b().people), ["tor-lie"])
        self.H("forget", "--clean", "--by", "ada")
        self.H("forget", "--words", "(555) 010-1234", "--yes", "--by", "ada")
        self.assertEqual(left(), [])

    # -------- money

    def test_an_offer_stays_in_its_own_money(self):
        self.ask()
        self.H("offer", "liv", "--pay", "410000", "--early", "we must", "--sent", "today", "--reply-by", "+7d", "--by", "ada")
        self.ask(pay={"min": 40000, "currency": "EUR"})
        self.assertIn("NOK 410,000 a year, sent", self.H("show", "liv"))
        self.assertIn("offer: NOK 410,000", self.H("history"))
        p = os.path.join(self.t, "o.csv")
        self.H("export", p)
        self.assertIn("410000.0,NOK,", slurp(p))
        self.H("view", p)
        self.assertIn('"cur": "NOK"', slurp(p))
        o = self.H("offer", "liv", "--pay", "41000", "--by", "ada")
        self.assertRegex(o, "€41,000 a year, not marked(.|\n)*The one before: NOK 410,000")


for t in [t for t in dir(Shared) if t.startswith("test_")]:  # those run in their own files
    setattr(Seams, t, None)
del Shared, t

if __name__ == "__main__":
    unittest.main()
