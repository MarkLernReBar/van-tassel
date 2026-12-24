"""Days, offers and their versions, the diary, musts and stages that change half way, the numbers, and "where were we?"."""
import json, os, sys, unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_hire
from test_hire import ONE, hire

ADA, ODD = ("--by", "ada"), ("--by", "odd")
CARD = lambda s=3, *K, call="yes": {"ratings": {k: {"score": s, "why": "Shaped forty loaves by hand in an hour"} for k in K or ("bread", "early")}, "call": call}
BREAD, EARLY = ONE["musts"]
TILL = {"key": "till", "what": "Has run a till"}


class Record(test_hire.Base):
    def setUp(self):
        super().setUp()
        self.small()

    def at(self, t):
        os.environ["HIRE_NOW"] = t + "T09:00:00" if len(t) == 10 else t

    def book(self):
        return hire.Book(self.d)

    def liv(self):
        return self.book().apps["liv-moe--baker"]

    def job(self, by=ADA, **s):
        return self.H("job", "-", "--id", "baker", *by, data=s)

    def add(self, name, *a):
        return self.H("add", name, "--job", "baker", "--resume", self.f("r.txt", f"{name}\nBaked rye.\nMade 6 a day.\nRan the till.\n"), *a, *ADA)

    def read(self, who="liv", q="Baked rye"):
        self.H("found", who, "-", *ADA, data=[{"must": "bread", "shown": "yes", "quote": q}, {"must": "early", "shown": "no"}])

    def offer(self, *a):
        return self.H("offer", "liv", *a, "--early", "Known for years", *ADA)

    # offers

    def test_offers_keep_every_version(self):
        self.H("note", "liv", "Could you do a bit more?", "--kind", "received", *ADA)
        self.offer("--pay", "42", "--unit", "HOUR")
        self.assertIn("not marked as sent", self.H("today"))
        self.assertIn("Could you do a bit more", self.H("today"))
        self.offer("--sent", "today", "--reply-by", "+5d")
        self.assertNotIn("Could you do a bit more", self.H("today"))
        self.H("note", "liv", "Can we talk about pay?", "--kind", "received", *ADA)
        self.assertIn("They asked for: $46 and Fridays off", (self.offer("--asked", "$46 and Fridays off"), self.H("today"))[1])
        o = self.offer("--pay", "44")
        self.assertRegex(o, r"\$44 an hour, not marked as sent(.|\n)*offer 2\. The one before: \$42 an hour, sent 2027-01-14.*asked for: \$46")
        self.assertIn("Can we talk about pay?", self.H("today"))
        self.assertRegex(self.H("today"), "a new offer is written down and not marked as sent")
        self.offer("--sent", "today")
        self.assertEqual(self.liv()["wrote"], None)
        self.offer("--answer", "declined")
        self.assertRegex(self.H("today"), "said no on 2027-01-14. Close it, or make another offer")
        self.offer("--pay", "48", "--sent", "today", "--reply-by", "+3d")
        self.assertRegex(self.H("today"), "Liv Moe, Baker: answer due in 3 days")
        self.assertRegex(self.H("show", "liv"), r"Offer 1: \$42 (.|\n)*Offer 2: \$44 .*declined(.|\n)*Offer 3: \$48")
        self.assertRegex(self.H("history", "liv"), r"new offer: \$48 an hour, sent 2027-01-14")

    def test_a_second_offer_at_the_same_pay(self):
        self.offer("--pay", "42", "--sent", "today", "--reply-by", "+5d")
        self.offer("--answer", "declined")
        self.at("2027-01-15")
        self.no("by when", "offer", "liv", "--sent", "today", *ADA)
        self.offer("--sent", "today", "--reply-by", "+4d")
        self.assertIn("answer due in 4 days", self.H("today"))
        self.offer("--answer", "accepted")
        self.offer("--start", "2027-02-01")  # settled afterwards: still the same yes
        self.assertEqual((self.liv()["offer"]["answer"], len(self.liv()["offers"])), ("accepted", 1))
        self.H("close", "liv", "--as", "hired", *ADA)

    def test_hired_only_on_a_yes(self):
        self.offer("--pay", "42")
        self.no(r"nothing here says Liv Moe accepted.*\$42 a year, not marked as sent", "close", "liv", "--as", "hired", *ADA)
        self.offer("--sent", "today", "--reply-by", "+5d")
        self.no("nothing here says", "close", "liv", "--as", "hired", *ADA)
        self.no("an amount of money", "offer", "liv", "--pay", "nan", *ADA)
        self.no("an amount of money", "offer", "liv", "--pay", "inf", *ADA)
        self.no("can't be in the future", "offer", "liv", "--sent", "tomorrow", *ADA)
        self.no("they can't answer by", "offer", "liv", "--reply-by", "2026-01-20", *ADA)

    # messages

    def test_an_earlier_note_answers_nothing(self):
        self.H("note", "liv", "Is the job still open?", "--kind", "received", *ADA)
        self.assertIn("after that", self.H("note", "liv", "We have your application", "--kind", "sent", "--on", "2027-01-12", *ADA))
        self.assertIn("still open?", self.H("today"))
        self.H("note", "liv", "Yes it is", "--kind", "sent", *ADA)
        self.assertNotIn("still open?", self.H("today"))

    def test_a_complaint_after_a_no_stays_until_answered(self):
        self.read()
        self.H("close", "liv", "--as", "rejected", "--must", "early", "--why", "Has never opened a bakery at three", *ADA)
        self.H("told", "liv", *ADA)
        self.H("note", "liv", "I think this was unfair", "--kind", "received", *ADA)
        self.at("2027-03-14")
        self.assertRegex(self.H("today"), "turned down and told, and wrote on 2027-01-14: \"I think this was unfair")
        self.H("note", "liv", "Let us talk", "--kind", "sent", *ADA)
        self.assertNotIn("unfair", self.H("today"))

    # interviews

    def test_cancelled_is_cancelled(self):
        self.H("interview", "liv", "--name", "Bake", "--with", "odd", "--at", "2027-01-13 10:00", *ADA)
        self.H("interview", "--id", "liv-moe-bake", "--cancel", *ADA)
        self.no("was cancelled. Book it again", "interview", "--id", "liv-moe-bake", "--at", "2027-01-15 10:00", *ADA)
        self.no("was cancelled", "card", "liv-moe-bake", "-", data=CARD())
        self.no("was cancelled", "kit", "liv-moe-bake")
        self.assertIn("Bake cancelled", self.H("history"))
        self.assertIn("Bake booked with Odd Lie, 2027-01-13 10:00", self.H("history"))

    def test_the_diary(self):
        self.add("Per Dahl")
        go = lambda who, at, *a: ("interview", who, "--name", "Bake", "--at", at, *a, *ADA)
        self.H(*go("liv", "2027-01-18 13:00", "--with", "odd"))
        self.assertIn("overlaps: Odd Lie has Bake at 2027-01-18 13:00", self.H(*go("per", "2027-01-18 13:30", "--with", "odd")))
        self.assertNotIn("CHECK it overlaps", self.H(*go("liv", "2027-01-18 13:00", "--with", "ada")))  # two people, one interview
        self.H("interview", "--id", "liv-moe-bake-2", "--cancel", *ADA)
        self.assertIn("overlaps: Liv Moe has Bake", self.H("interview", "liv", "--name", "Chat", "--covers", "early", "--with", "ada", "--at", "2027-01-18 13:15", *ADA))
        self.no("already has Bake", "interview", "--id", "per-dahl-bake", "--at", "2027-01-18 13:00", *ADA)
        o = self.H("interview", "--id", "per-dahl-bake", "--at", "2027-01-16 03:00", "--minutes", "30", *ADA)
        self.assertRegex(o, "is a Saturday(.|\n)*03:00 is an odd hour")
        self.assertIn("Is the year right", self.H("interview", "--id", "per-dahl-bake", "--at", "2028-01-18 10:00", *ADA))
        self.no("5 to 480", "interview", "--id", "per-dahl-bake", "--minutes", "-3", *ADA)

    def test_all_in_but_not_all(self):
        self.job(plan=[{"name": "Call", "stage": "screen", "who": "Ada", "covers": ["early"]}, {"name": "Bake", "stage": "interviews", "who": "Odd", "covers": ["bread"]}])
        self.add("Per Dahl")
        for w in ("liv", "per"):
            self.H("move", w, "interviews", *ADA)
            self.H("interview", w, "--name", "Bake", "--at", "2027-01-14 08:00" if w == "liv" else "2027-01-14 07:00", *ADA)
        self.H("interview", "per", "--name", "Call", "--at", "2027-01-13 08:00", *ADA)
        self.H("card", "per-dahl-call", "-", data=CARD(3, "early"), *ADA)
        self.assertIn("All scorecards are in, but Call was never booked, and nobody has tested early. Next", self.H("card", "liv-moe-bake", "-", data=CARD(3, "bread"), *ODD))
        self.assertIn("every scorecard is in, but Call was never booked", self.H("today"))
        self.assertIn("CHECK they never had Call, which 1 other for this job had", self.H("debrief", "liv", *ADA))

    # stages

    def test_a_stage_that_went(self):
        self.job(stages=["new", "screen", "trial", "offer"], by=ODD)
        self.H("move", "liv", "trial", *ADA)
        e = next(e["id"] for e in reversed(self.book().events) if e["do"] == "job")
        self.no("would be left in 'trial'", "undo", e, *ADA)
        self.H("close", "liv", "--as", "withdrew", *ADA)
        c = self.book().events[-1]["id"]
        self.job(stages=["new", "screen", "offer"])
        self.no("To bring them back: reopen", "undo", c, *ADA)
        self.assertIn("is back in new. They were in trial", self.H("reopen", "liv", *ADA))
        self.assertIn("1 new", self.H("jobs"))

    # musts

    def test_a_must_that_went(self):
        self.job(plan=[])
        self.H("interview", "liv", "--name", "Bake", "--with", "odd", "--covers", "bread,early", "--at", "2027-01-13 10:00", *ADA)
        self.assertRegex(self.job(musts=[BREAD, TILL]), "BOOKED: Bake with Odd Lie for Liv Moe no longer tests early")
        self.assertIn("early is no longer a must", self.H("card", "liv-moe-bake", "-", data=CARD(), *ODD))
        self.H("card", "liv-moe-bake", "-", data=CARD(3, "bread"), *ODD)

    def test_the_plan_follows_the_musts(self):
        self.job(musts=[BREAD, TILL])
        self.assertEqual(self.book().jobs["baker"]["plan"][0]["covers"], ["bread"])
        self.no("only tests bread, which would no longer", "job", "-", "--id", "baker", *ADA, data={"musts": [TILL]})

    def test_a_new_must(self):
        self.read()
        self.assertRegex(self.job(musts=[BREAD, EARLY, TILL]), "READ BEFORE till WAS ON THE LIST: Liv Moe\n.*read --next baker")
        self.assertIn("till: NOT LOOKED FOR YET", self.H("compare", "baker"))
        self.assertIn("Not read for till", self.H("today"))
        o = self.H("read", "--next", "baker")
        self.assertIn("Look only for: till", o)
        self.assertNotIn("bread:", o)
        self.no("nobody has looked at Liv Moe for till", "close", "liv", "--as", "rejected", "--must", "till", "--why", "Has never run a till", *ADA)
        self.H("found", "liv", "-", *ADA, data=[{"must": "till", "shown": "no"}])
        self.assertEqual({k: o["shown"] for k, o in self.liv()["found"].items()}, {"bread": "yes", "early": "no", "till": "no"})
        self.assertIn("Nothing left", self.H("read", "--next", "baker"))

    def test_a_must_in_other_words(self):
        self.read()
        self.H("interview", "liv", "--name", "Bake", "--with", "odd", "--at", "2027-01-13 10:00", *ADA)
        self.H("card", "liv-moe-bake", "-", data=CARD(2), *ODD)
        self.assertNotIn("EARLIER", self.job(musts=[dict(BREAD, what="Has baked for a  shop."), EARLY]))
        self.assertIn("EARLIER WORDS FOR bread: Liv Moe", self.job(musts=[dict(BREAD, what="Has baked 200 loaves a night"), EARLY]))
        self.assertIn('FOUND WHEN IT SAID "Has baked for a', self.H("compare", "baker"))
        self.assertIn('SCORED WHEN IT SAID "Has baked for a', self.H("debrief", "liv", *ADA))
        no = ("close", "liv", "--as", "rejected", "--must", "bread", "--why", "Was slow at shaping the loaves", *ADA)
        self.no('is from when it said', *no)
        self.H("found", "liv", "-", *ADA, data=[{"must": "bread", "shown": "partly", "quote": "Baked rye"}])
        self.H(*no)

    def test_a_no_with_its_words(self):
        self.add("Per Dahl")
        self.H("found", "per", "-", *ADA, data=[{"must": "bread", "shown": "no", "quote": "Made 6 a day"}, {"must": "early", "shown": "no"}])
        self.assertIn('bread: the papers say otherwise, "Made 6 a day"', self.H("compare", "baker"))
        self.no("word for word", "found", "per", "-", *ADA, data=[{"must": "bread", "shown": "no", "quote": "Made it up"}, {"must": "early", "shown": "no"}])

    # days

    def test_days_that_cannot_be(self):
        self.no("is not a date", "note", "liv", "x y z", "--on", "+99999999d", *ADA)
        self.no("in the future", "close", "liv", "--as", "withdrew", "--on", "2027-02-01", *ADA)
        self.no("they applied on 2027-01-14", "close", "liv", "--as", "withdrew", "--on", "2020-01-14", *ADA)
        self.no("in the future", "note", "liv", "They rang", "--kind", "call", "--on", "tomorrow", *ADA)
        self.assertIn("Is the year right?", self.add("Per Dahl", "--on", "2017-01-10"))

    def test_the_day_stays_the_day(self):
        self.H("move", "liv", "screen", *ADA)
        if hire.zone("Asia/Tokyo"):
            self.H("config", "timezone=Asia/Tokyo")
        self.assertEqual(self.liv()["since"], "2027-01-14")
        self.assertEqual({e["day"] for e in self.book().events}, {"2027-01-14"})

    def test_a_clock_that_ran_ahead(self):
        self.at("2027-06-01")
        self.H("move", "liv", "screen", *ODD)
        self.at("2027-01-14")
        self.H("note", "liv", "All good here", *ADA)
        self.assertRegex(self.H("today"), "CHECK 1 change by Odd Lie is dated 2027-06-01, which hasn't come yet")

    # numbers

    def test_closed_time_is_not_waiting_time(self):
        self.H("move", "liv", "screen", *ADA)
        self.at("2027-01-16")
        self.H("close", "liv", "--as", "withdrew", *ADA)
        self.at("2027-05-16")
        self.H("reopen", "liv", *ADA)
        self.at("2027-05-18")
        self.H("move", "liv", "interviews", *ADA)
        b = self.book()
        self.assertEqual([r for r in hire.numbers(b, ["baker"], "0000")["stages"] if r[0] == "screen"][0][2:4], [4, 1])

    def test_the_report(self):
        self.H("job", "-", *ADA, data=dict(ONE, title="Cook", stages=["new", "trial", "offer"]))
        self.H("add", "Per Dahl", "--job", "cook", "--on", "2026-11-02", "--source", "Indeed", *ADA)
        self.H("move", "liv", "interviews", *ADA)
        self.assertIn("screen: 1 got this far, 1 of them by going past it", self.H("report", "baker"))
        self.H("close", "per", "--as", "withdrew", "--on", "2027-01-12", *ADA)
        self.assertRegex(self.H("report", "cook", "--since", "2027-01-10"), "0 applied, 0 turned down, 1 withdrew, 0 hired. 1 of those 1 had applied before it")
        self.no("since 2027-01-13", "report", "cook", "--since", "2027-01-13")
        o = self.H("report", "--by-month", "--by-source")
        self.assertRegex(o, "2026-11: 1, 0, 0, 0\n  2027-01: 1, 0, 1, 0")
        self.assertIn("Indeed: new 1", o)
        self.assertEqual(hire.record.all_stages(self.book(), ["baker", "cook"]), (["new", "trial", "screen", "interviews", "offer"], False))

    # smaller

    def test_same_name_twice(self):
        self.H("add", "Liv Moe", "--job", "baker", "--someone-else", *ADA)
        self.assertRegex(self.H("today"), r"Liv Moe \(liv-moe\), (.|\n)*Liv Moe \(liv-moe-2\), ")

    def test_an_old_undo_asks(self):
        self.H("move", "liv", "screen", *ODD)
        self.at("2027-02-01")
        self.no("18 days ago: .*to screen. If that is what should go: undo", "undo", *ODD)
        self.H("undo", self.book().events[-1]["id"], *ODD)

    def test_nobody_and_nothing_left_behind(self):
        self.no("nobody on the hiring team is called '\\?'", "note", "liv", "Hello there you", "--by", "?")
        p = self.f("w.txt", "words")
        self.no("nobody on the hiring", "paper", "liv", p, "--by", "nobody")
        self.no("could|can't|no file|No such", "add", "Per Dahl", "--job", "baker", "--resume", p, "--letter", "/none", *ADA)
        self.assertEqual((os.listdir(os.path.join(self.d, "papers")), sorted(os.listdir(os.path.join(self.d, "papers", "liv-moe")))), (["liv-moe"], ["resume-1.txt"]))
        self.H("job", "-", *ADA, data={"title": "Cook"})
        self.no("Still to write: a few words about the job", "status", "cook", "open", *ADA)

    def test_recap(self):
        self.assertIn("nothing here before today", self.H("recap", *ADA))
        self.at("2027-01-20")
        self.add("Per Dahl")
        self.H("interview", "liv", "--name", "Bake", "--with", "ada", "--at", "2027-01-20 08:00", *ODD)
        self.H("card", "liv-moe-bake", "-", data=CARD(1, call="no"), *ADA)
        self.H("note", "liv", "Any news for me?", "--kind", "received", *ODD)
        self.H("note", "liv", "He seemed slow to me", *ODD)
        o = self.H("recap", *ADA)
        self.assertIn("Ada Berg last did something on 2027-01-14: Liv Moe, applied for baker. Since then", o)
        for w in ("Applied (1)\n  Per Dahl, Baker", 'Liv Moe, 2027-01-20: "Any news for me?"', "Scorecards in (1)\n  Ada Berg on Liv Moe", "Also: 1 note\n", "Waiting now:\nWrote to you"):
            self.assertIn(w, o)
        for w in ("forty loaves", "seemed slow", "hire: no"):
            self.assertNotIn(w, o)
        self.at("2027-01-25")
        self.assertIn("nothing new", self.H("recap", *ODD))

    def test_older_logs_read_as_before(self):
        p = os.path.join(self.d, "log", "ada-berg.jsonl")
        self.offer("--pay", "42", "--sent", "today", "--reply-by", "+5d")
        with open(p, encoding="utf-8") as f:
            L = [json.loads(l) for l in f]
        with open(p, "w", encoding="utf-8") as f:
            f.write("".join(json.dumps({k: v for k, v in e.items() if k != "day"}) + "\n" for e in L))
        self.assertIn("answer due in 5 days", self.H("today"))


if __name__ == "__main__":
    unittest.main()
