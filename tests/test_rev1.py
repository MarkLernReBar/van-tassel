"""What a second pair of eyes found in work samples and past candidates."""
import glob, json, os, shutil, sys, unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_again, test_sample
from test_hire import hire, run, slurp
from test_sample import JOB, WORK, card
import again


def apart(t, *turns):
    """Each turn happens on its own copy of the folder. Then the copies meet."""
    logs, home = {}, t.d
    for n, f in enumerate(turns):
        t.d = f"{home}-{n}"
        shutil.copytree(home, t.d)
        f()
        for p in glob.glob(os.path.join(t.d, "log", "*.jsonl")):
            L = logs.setdefault(os.path.basename(p), [])
            L += [l for l in slurp(p).splitlines() if l not in L]
        for p in glob.glob(os.path.join(t.d, "papers", "*", "*")):
            shutil.copyfile(p, os.path.join(home, os.path.relpath(p, t.d)))
    t.d = home
    for f, L in logs.items():
        with open(os.path.join(home, "log", f), "w", encoding="utf-8") as h:
            h.write("\n".join(L) + "\n")


class Samples(test_sample.Sample):
    def everything(self):
        self.H("view", os.path.join(self.t, "v.html"))
        self.H("live", "out", os.path.join(self.t, "out"))
        return self.H("today") + self.H("show", "liv") + self.H("history")

    def test_called_off_here_and_handed_in_there(self):
        for first, then in ((10, 11), (11, 10)):
            with self.subTest(first=first):
                self.setUp()
                self.H("sample", "liv", "--by", "ada")
                apart(self, lambda: (self.day(14, f"{first}:00"), self.H("sample", "liv", "--cancel", "--by", "odd")), lambda: (self.day(14, f"{then}:00"), self.back()))
                self.assertIn("Work samples to judge (2)", self.everything())
                self.assertIn("ring the mill", self.H("kit", f"{self.c}-odd-lie"))

    def test_undone_here_and_handed_in_there(self):
        self.H("sample", "liv", "--by", "ada")
        apart(self, lambda: self.H("undo", "--by", "ada"), lambda: (self.day(14, "11:00"), self.H("sample", "liv", "--back", self.f("a.txt", WORK), "--by", "odd")))
        o = self.everything()
        self.assertIn("no longer fit", o)
        self.assertNotIn("to judge", o)

    def test_handed_in_twice(self):
        self.H("sample", "liv", "--by", "ada")
        apart(self, self.back, lambda: (self.day(14, "11:00"), self.H("sample", "liv", "--back", self.f("a.txt", WORK), "--by", "odd")))
        self.assertEqual(self.H("kit", f"{self.c}-odd-lie").count("=== work-1"), 1)
        self.H("undo", "--by", "odd")
        self.assertIn("ring the mill", self.H("kit", f"{self.c}-odd-lie"))  # the file is still wanted

    def test_a_scorecard_outlives_a_change_of_judge(self):
        self.H("sample", "liv", "--by", "ada")
        self.back()
        i = f"{self.c}-odd-lie"
        for h, g in ((10, 11), (11, 10)):
            with self.subTest(card=h):
                self.setUp()
                self.H("sample", "liv", "--by", "ada")
                self.back()
                apart(self, lambda: (self.day(14, f"{h}:00"), self.H("card", i, "-", data=card(2, "no"))), lambda: (self.day(14, f"{g}:00"), self.H("interview", "--id", i, "--cancel", "--by", "ada")))
                self.H("card", f"{self.c}-ada-berg", "-", "--by", "ada", data=card(4))
                self.assertIn("Odd Lie on the work sample: 2", self.H("debrief", "liv", "--by", "ada"))

    def test_a_code_gives_no_name(self):
        self.H("sample", "liv", "--by", "ada")
        self.back()
        for a in (("show", self.c), ("read", self.c, "--open"), ("read", self.c, "--sample", "--open"), ("read", "--next", "baker", "--sample", "--open")):
            self.no("without the name", *a)
            self.assertNotRegex(run(self.d, *a, ok=False), "Liv|liv-moe")
        self.H("card", f"{self.c}-odd-lie", "-", data=card(3))
        self.assertNotRegex(run(self.d, "debrief", self.c, "--by", "ada", ok=False), "Liv|liv-moe")
        self.H("sample", "tor", "--by", "ada")
        self.back("tor")
        self.H("interview", "--id", f"{self.app('tor')[1]}-odd-lie", "--cancel", "--by", "ada")
        self.assertNotRegex(self.H("undo", "--by", "ada"), "Tor|tor-dahl")
        self.no("isn't booked", "interview", "tor", "--name", "work sample", "--with", "odd", "--covers", "early", "--at", "today 8:00", "--by", "ada")
        self.H("card", f"{self.c}-ada-berg", "-", "--by", "ada", data=card(3))
        self.assertIn("Liv Moe", self.H("show", self.c))

    def test_no_ai_and_no_name(self):
        self.H("by-hand", "liv", "--by", "ada")
        for a in (("read", self.c), ("found", self.c, "-", "--by", "ada")):
            self.assertNotRegex(run(self.d, *a, data=[], ok=False), "Liv|liv-moe")

    def test_no_date_joins_a_name_to_a_code(self):
        self.change(pay=80)
        self.H("sample", "liv", "--by", "ada")
        self.day(18)
        self.back()
        for l in (self.H("today") + self.H("show", "liv")).splitlines():
            self.assertFalse("2027-01-18" in l and self.c not in l, l)

    def test_paid_after_it_was_called_off(self):
        self.change(pay=80)
        self.H("sample", "liv", "--by", "ada")
        self.assertIn("still owed", self.H("sample", "liv", "--cancel", "--by", "ada"))
        self.H("sample", "liv", "--paid", "today", "--by", "ada")
        self.H("sample", "tor", "--by", "ada")
        self.H("sample", "tor", "--paid", "today", "--by", "ada")
        self.assertNotIn("still owed", self.H("sample", "tor", "--cancel", "--by", "ada"))

    def test_a_must_dropped_while_they_were_out(self):
        self.H("sample", "liv", "--by", "ada")
        self.back()
        self.H("close", "liv", "--as", "withdrew", "--by", "ada")
        self.H("job", "-", "--id", "baker", "--by", "ada", data={"musts": [JOB["musts"][0]], "sample": None})
        self.H("reopen", "liv", "--by", "ada")
        self.H("card", f"{self.c}-odd-lie", "-", data=card(3, key="bread"))  # it asked for a must that can no longer be given

    def test_compare_says_who_had_another_version(self):
        for w in ("liv", "tor"):
            self.H("sample", w, "--by", "ada")
            self.back(w)
            c = self.app(w)[1]
            self.H("found", c, "-", "--sample", "--by", "ada", data=[{"must": "early", "shown": "no"}])
            for t in ("ada-berg", "odd-lie"):
                self.H("card", f"{c}-{t}", "-", data=card(3))
            if w == "liv":
                self.change(minutes=60)
        self.assertRegex(self.H("compare", "baker"), r"Liv Moe(.|\n)*earlier version of the work sample. Changed since: how long it takes\n\nTor(?!(.|\n)*earlier version)")


class Past(test_again.Again):
    def test_the_last_word_counts(self):
        self.past("Mia Dahl", "Led a crew\n")
        self.at("2027-01-20")
        yes = lambda: (self.at("2027-01-22"), self.H("keep", "mia", "--until", "2028-06-01", "--on", "2027-01-15", "--how", "by email", "--by", "ada"))
        apart(self, lambda: self.H("keep", "mia", "--no", "--how", "by phone", "--by", "odd"), yes)  # an old yes, written down late
        self.assertIn("1 asked to be left alone", self.H("again", "night"))
        self.no("something later", "keep", "mia", "--until", "2028-06-01", "--on", "2027-01-15", "--how", "by email", "--by", "ada")
        self.assertIn("Agreed on 2027-01-22", self.H("keep", "mia", "--until", "2028-06-01", "--how", "by email", "--by", "ada"))

    def test_erased_and_back_again(self):
        self.past("Mia Dahl", "Led a crew\n")
        self.H("keep", "mia", "--no", "--how", "by phone", "--by", "ada")
        self.H("forget", "mia", "--why", "asked", "--yes", "--by", "ada")
        self.past("Mia Dahl", "Led a crew\n")
        self.assertIn("Nothing on file says whether", self.H("again", "night"))

    def test_a_yes_that_ran_out(self):
        self.past("Mia Dahl", "Led a crew\n")
        self.H("keep", "mia", "--until", "2027-02-01", "--how", "by email", "--by", "ada")
        self.at("2027-03-01")
        self.assertIn("Ask again", self.H("again", "night"))
        self.assertIn("CHECK they haven't said", self.H("again", "night", "--asked", "mia", "Would you like to hear more?", "--by", "ada"))

    def test_words_that_only_look_alike(self):
        for a, b in (("car", "care"), ("customs", "customer"), ("former", "forms"), ("later", "late"), ("plane", "plan")):
            self.assertNotEqual(again.stem(a), again.stem(b))
        self.assertEqual(again.stem("cars"), again.stem("car"))
        self.assertEqual(again.telling("Starts at once and stays"), [])

    def test_a_must_with_nothing_to_search_for(self):
        self.past("Mia Dahl", "Go for years\n")
        self.H("job", "-", "--id", "night-lead", "--by", "ada", data={"musts": [{"key": "go", "what": "Can do R or Go"}, {"key": "crew", "what": "Has led a crew"}]})
        o = self.H("again", "night")
        self.assertIn("no word in that to search for", o)
        self.assertIn("No words on file about: crew. That", o)


for c in (Samples, Past):  # only what is new here
    for n in dir(c):
        if n.startswith("test_") and n not in vars(c):
            setattr(c, n, None)
del c

if __name__ == "__main__":
    unittest.main()
