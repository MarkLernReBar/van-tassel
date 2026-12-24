"""Finding interview times. Every calendar here is made up, in the shapes Google and Microsoft publish."""
import json, os, sys, unittest
from datetime import datetime, timedelta

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_hire
from test_hire import hire, run
import times

NY = "America/New_York"
at = lambda d, h, off="-05:00": {"dateTime": f"{d}T{h}:00{off}"}
ev = lambda d, a, b, off="-05:00", **k: dict({"status": "confirmed", "start": at(d, a, off), "end": at(d, b, off)}, **k)
graph = lambda d, a, b, z="Eastern Standard Time", **k: dict({"showAs": "busy", "isAllDay": False, "isCancelled": False, "type": "singleInstance", "start": {"dateTime": f"{d}T{a}:00.0000000", "timeZone": z}, "end": {"dateTime": f"{d}T{b}:00.0000000", "timeZone": z}}, **k)
REST = [ev(f"2027-01-{d}", "18:00", "19:00") for d in range(14, 30)]  # out of hours: only shows the list goes on to the end


class Times(test_hire.Base):
    now = "2027-01-14T09:00:00"  # a Thursday

    def setUp(self):
        super().setUp()
        os.environ["HIRE_NOW"] = self.now
        self.H("init", "--name", "Copper", "--team", "Dana Whitlock <dana@c.example>", "--team", "Priya Nair <priya@c.example>", "--team", "Marcus Bell <marcus@c.example>", "--team", "Sam Ito", "--timezone", NY)
        self.H("job", "-", "--by", "dana", data=test_hire.JOB)
        self.H("add", "Renata Oduya", "--job", "dispatch", "--email", "r@x.example", "--by", "dana")
        self.H("move", "renata", "interviews", "--by", "dana")
        self.dir = os.path.join(self.t, "cal")
        os.makedirs(self.dir)

    def cal(self, **k):
        for n, d in k.items():
            with open(os.path.join(self.dir, n + ".json"), "w", encoding="utf-8") as f:
                json.dump(d, f)

    def T(self, *a, **k):
        return self.H("times", "renata", "--busy", self.dir, *a, **k)

    def desk(self, *a, **k):
        return self.T("--name", "Desk exercise", *a, **k)

    def offered(self, o):
        """Every first line of a choice, as "Mon 18 Jan 13:00"."""
        L = o.split("\n")
        return [f"{L[i].split('. ')[1]} {L[i + 1].split()[0]}" for i in range(len(L) - 1) if L[i][:2] in ("1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.", "9.", "10") and ". " in L[i]]

    def only(self, busy, day="2027-01-19", *a):
        """Which hours of one day are still offered to somebody with this calendar."""
        self.cal(priya=busy)
        o = run(self.d, "times", "renata", "--busy", self.dir, "--name", "Desk exercise", "--from", day, "--to", day, "--most", "10", *a)
        return [x[-5:] for x in self.offered(o)] if "Nothing fits" not in o else []

    # -- what it offers

    def test_plan_defaults_and_booking(self):
        self.cal(priya={"items": REST})
        before = self.all_logs()
        o = self.desk()
        self.assertEqual(before, self.all_logs())
        self.assertIn("Desk exercise (60 minutes, Priya Nair)", o)
        self.assertEqual(self.offered(o), ["Fri 15 Jan 09:00", "Mon 18 Jan 12:00", "Tue 19 Jan 09:00"])  # three days, morning and afternoon
        self.assertIn("Friday 15 January, 9:00 am to 10:00 am; Monday 18 January, 12:00 pm to 1:00 pm", o)
        line = next(l.strip() for l in o.split("\n") if l.startswith("  interview "))
        import shlex
        self.assertIn("2027-01-15 09:00", self.H(*shlex.split(line), "--by", "dana"))
        self.assertNotIn("Fri 15 Jan 09:00", self.offered(self.T("--name", "First call", "--with", "priya", "--most", "10")))  # what is booked here counts
        self.assertIn("interview --id renata-oduya-desk-exercise --at", self.desk())  # looking again is for moving it

    def test_what_to_fetch(self):
        o = self.H("times", "renata")
        for w in ("priya-nair.json: priya@c.example", "marcus-bell.json", "from 2027-01-15 to 2027-01-29"):
            self.assertIn(w, o)
        self.assertNotIn("dana", o)

    def test_soon_and_weekends(self):
        self.cal(priya={"items": []})
        for now, first in (("2027-01-14T15:20:00", "Fri 15 Jan 16:00"), ("2027-01-15T15:20:00", "Mon 18 Jan 16:00"), ("2027-01-16T11:00:00", "Tue 19 Jan 09:00")):
            os.environ["HIRE_NOW"] = now
            self.assertEqual(self.offered(self.desk("--from", "2027-01-14", "--most", "1"))[0], first)
        self.no("full working day", "times", "renata", "--busy", self.dir, "--to", "2027-01-15")
        self.assertFalse(any(x[:3] in ("Sat", "Sun") for x in self.offered(self.desk("--most", "10"))))

    def test_run_in_any_order(self):
        # Priya can only do the afternoon of the 19th, Marcus only that morning, so the plan's order has to turn round
        self.cal(priya={"items": [ev(f"2027-01-{d}", "08:00", "18:00") for d in (15, 18, 20, 21, 22, 25, 26, 27, 28)] + [ev("2027-01-19", "08:00", "11:00")]},
                 marcus={"items": [ev("2027-01-19", "11:00", "18:00")]})
        o = self.T()
        self.assertEqual(self.offered(o), ["Tue 19 Jan 10:00"])
        self.assertRegex(o, r"10:00 to 10:45 Leading people, Marcus Bell\n   11:00 to 12:00 Desk exercise, Priya Nair")
        self.assertIn("2 conversations one after another", o)
        self.assertEqual(o.count("  interview renata"), 2)

    def test_run_that_cannot_be(self):
        self.cal(priya={"items": [ev("2027-01-19", "08:00", "18:00")]}, marcus={"items": [ev("2027-01-20", "08:00", "18:00")]})
        o = self.T("--from", "2027-01-19", "--to", "2027-01-20")
        self.assertIn("Nothing fits", o)
        self.assertIn("fit one after another", o)

    def test_panel(self):
        self.cal(all={"kind": "calendar#freeBusy", "timeMin": "2027-01-14T00:00:00Z", "timeMax": "2027-01-20T00:00:00Z", "calendars": {
            "dana@c.example": {"busy": [{"start": "2027-01-18T14:00:00Z", "end": "2027-01-18T20:00:00Z"}]}, "priya@c.example": {"busy": [{"start": "2027-01-18T20:30:00Z", "end": "2027-01-18T22:00:00Z"}]}}})
        o = self.desk("--with", "dana,priya", "--minutes", "30", "--from", "2027-01-18", "--to", "2027-01-18", "--most", "9")
        self.assertEqual(self.offered(o), ["Mon 18 Jan 15:00"])
        import shlex
        for l in [l for l in o.split("\n") if l.startswith("  interview ")]:
            self.H(*shlex.split(l), "--by", "dana")
        self.assertEqual(sorted(v["who"] for v in hire.Book(self.d).ivs.values()), ["dana-whitlock", "priya-nair"])
        self.assertIn("only asked for up to", self.desk("--with", "dana,priya"))
        self.assertTrue(all(x[:3] in ("Fri", "Mon", "Tue") for x in self.offered(self.desk("--with", "dana,priya", "--most", "9"))))

    # -- calendars

    def test_missing_is_not_free(self):
        self.cal(marcus={"items": REST})
        o = self.T()
        self.assertRegex(o, "CHECK no calendar for Priya Nair.*not the same as free")
        self.assertNotIn("For the message", o)
        self.assertNotIn("  interview ", o)
        self.no("no calendar for Priya Nair", "times", "renata", "--name", "Desk exercise", "--busy", self.dir)
        os.remove(os.path.join(self.dir, "marcus.json"))
        for bad, why in (({"calendars": {"priya@c.example": {"errors": [{"domain": "global", "reason": "notFound"}], "busy": []}}}, "isn't shared with you"), ({"value": [{"scheduleId": "priya@c.example", "error": {"message": "x"}}]}, "couldn't look it up"),
                         ({"items": REST, "nextPageToken": "abc"}, "another page"), ({"value": [{"scheduleId": "priya@c.example", "availabilityView": "0022"}]}, "only a summary"), ({"calendars": {"p.nair@old.example": {"busy": []}, "q@old.example": {"busy": []}}}, "nobody on the team: p.nair@old.example")):
            self.cal(all=bad) if "calendars" in bad or "scheduleId" in str(bad) else self.cal(priya=bad)
            self.no(why, "times", "renata", "--name", "Desk exercise", "--busy", self.dir)
            for f in os.listdir(self.dir):
                os.remove(os.path.join(self.dir, f))
        self.cal(priya={"items": REST, "nextPageToken": "abc"}, priya_2={"items": REST})
        self.assertEqual(len(self.offered(self.desk())), 3)

    def test_shapes_it_does_not_know(self):
        for d, why in (({}, "shape I know"), ([1], "shape I know"), ({"suggestedTimeSlots": []}, "shape I know"), ("not found", "not a calendar"), ({"items": [3]}, "shape I know")):
            self.cal(priya=d)
            self.no(why, "times", "renata", "--name", "Desk exercise", "--busy", self.dir)
        self.cal(priya={"items": [ev("2027-01-19", "09:00", "10:00", attendees=[{"email": "marcus@c.example", "self": True}])]})
        self.no("Marcus Bell's", "times", "renata", "--name", "Desk exercise", "--busy", self.dir)
        os.rename(os.path.join(self.dir, "priya.json"), os.path.join(self.dir, "calendar1.json"))
        self.cal(calendar2={"items": REST})
        self.no("whose calendar calendar2 is", "times", "renata", "--busy", self.dir)
        self.no("No such file|no file", "times", "renata", "--busy", os.path.join(self.t, "nope"))

    def test_google_events(self):
        me = lambda r: [{"email": "priya@c.example", "self": True, "responseStatus": r}, {"email": "dana@c.example", "responseStatus": "accepted"}]
        D = "2027-01-19"
        self.assertEqual(len(self.only({"items": []})), 4)
        for k in ({"transparency": "transparent"}, {"availability": "AVAILABILITY_FREE"}, {"attendees": me("declined")}, {"eventType": "workingLocation"}, {"eventType": "WORKING_LOCATION"}, {"eventType": "birthday"}, {"status": "cancelled"}):
            self.assertEqual(self.only({"items": [ev(D, "08:00", "18:00", **k)]}), self.only({"items": []}), k)
        for k in ({}, {"attendees": me("accepted")}, {"eventType": "outOfOffice"}, {"availability": "AVAILABILITY_BUSY"}):
            self.assertEqual(self.only({"events": [ev(D, "08:00", "18:00", **k)]}), [], k)
        for k in ({"status": "tentative"}, {"attendees": me("needsAction")}, {"attendees": me("tentative")}, {"eventType": "FOCUS_TIME"}):
            self.cal(priya={"events": [ev(D, "08:00", "18:00", **k)]})
            o = self.desk("--from", D, "--to", D)
            self.assertIn("Ask Priya Nair", o, k)
            self.assertNotIn("For the message", o)
        self.assertEqual(self.only({"events": [ev(D, "09:00", "12:00"), ev(D, "13:00", "17:00", recurringEventId="abc")]}), ["12:00"])

    def test_all_day(self):
        whole = lambda a, b, **k: {"items": [dict({"start": {"date": a}, "end": {"date": b}}, **k)]}
        self.assertEqual(self.only(whole("2027-01-19", "2027-01-20")), [])
        self.assertTrue(self.only(whole("2027-01-18", "2027-01-19")))  # the end is the day after
        self.assertTrue(self.only(whole("2027-01-19", "2027-01-20", transparency="transparent")))
        self.assertIn("whole of Tue 19 Jan", self.cal(priya=whole("2027-01-18", "2027-01-23")) or self.desk("--from", "2027-01-19", "--to", "2027-01-19"))
        out = {"value": [graph("2027-01-19", "00:00", "00:00", "UTC", isAllDay=True, showAs="oof", end={"dateTime": "2027-01-20T00:00:00.0000000", "timeZone": "UTC"})]}
        self.assertEqual(self.only(out), [])
        self.assertEqual(len(self.only(out, "2027-01-18")), 4)  # midnight in London isn't seven in the evening here
        self.assertEqual(len(self.only(out, "2027-01-20")), 4)

    def test_outlook(self):
        D = "2027-01-19"
        E = lambda *L: {"value": list(L)}
        self.assertEqual(self.only(E(graph(D, "14:00", "17:00", "UTC"), graph(D, "13:00", "17:00"))), ["12:00"])
        for k in ({"showAs": "free"}, {"showAs": "workingElsewhere"}, {"isCancelled": True}, {"responseStatus": {"response": "declined"}}):
            self.assertEqual(len(self.only(E(graph(D, "08:00", "18:00", **k)))), 4, k)
        for k in ({"showAs": "oof"}, {"showAs": "unknown"}, {"responseStatus": {"response": "organizer"}}):
            self.assertEqual(self.only(E(graph(D, "08:00", "18:00", **k))), [], k)
        for k in ({"showAs": "tentative"}, {"responseStatus": {"response": "notResponded"}}):
            self.cal(priya=E(graph(D, "08:00", "18:00", **k)))
            self.assertIn("Ask Priya Nair", self.desk("--from", D, "--to", D), k)
        o = self.only({"value": [{"scheduleId": "Priya@c.example", "availabilityView": "02", "scheduleItems": [{"status": "busy", "start": {"dateTime": D + "T10:00:00.0000000", "timeZone": "Pacific Standard Time"}, "end": {"dateTime": D + "T17:00:00.0000000", "timeZone": "Pacific Standard Time"}}],
                                  "workingHours": {"daysOfWeek": ["tuesday"], "startTime": "08:00:00.0000000", "endTime": "17:00:00.0000000", "timeZone": {"name": "Pacific Standard Time"}}}]})
        self.assertEqual(o, ["11:00"])  # eight there, when their day starts
        self.assertIn("only fetched up to there", self.desk("--to", "2027-01-29"))  # getSchedule never says which days it covers
        self.assertEqual(self.only(E(graph(D, "08:00", "09:00", "Moon Standard Time"))), [])  # a clock nobody knows takes the whole day

    def test_wrapped(self):
        body = {"summary": "priya@c.example", "events": [ev("2027-01-19", "09:00", "16:00")], "timeZone": NY}
        os.makedirs(self.dir, exist_ok=True)
        for d in (body, {"content": [{"type": "text", "text": json.dumps(body)}]}, {"structuredContent": body}, {"priya@c.example": body}, {"priya": body["events"], "marcus": []}, [{"type": "text", "text": json.dumps(body)}]):
            self.cal(x=d)
            self.assertIn("16:00", self.desk("--from", "2027-01-19", "--to", "2027-01-19"))

    def test_repeating(self):
        d = {"items": [dict(ev("2026-12-08", "09:00", "12:30"), recurrence=["RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=TU"], start={"dateTime": "2026-12-08T09:00:00-05:00", "timeZone": NY})]}
        self.assertEqual(self.only(d)[0], "13:00")
        self.assertIn("came as a rule", self.desk())
        self.assertEqual(self.only(d, "2027-01-26")[0], "09:00")
        g = {"value": [graph("2027-01-04", "09:00", "16:00", type="seriesMaster", originalStartTimeZone="Eastern Standard Time", recurrence={"pattern": {"type": "relativeMonthly", "interval": 1, "daysOfWeek": ["tuesday"], "index": "third"}, "range": {"type": "noEnd", "startDate": "2027-01-04"}})]}
        self.assertEqual(self.only(g), ["16:00"])
        self.assertEqual(len(self.only(g, "2027-01-26")), 4)
        F = lambda r, a, b: times.falls(dict(k.split("=") for k in r.split(";")), datetime.fromisoformat(a).date(), datetime.fromisoformat(b).date())
        for r, a, b, w in (("FREQ=DAILY;INTERVAL=2", "2027-01-01", "2027-01-03", True), ("FREQ=DAILY;INTERVAL=2", "2027-01-01", "2027-01-04", False), ("FREQ=DAILY;UNTIL=20270102T000000Z", "2027-01-01", "2027-01-03", False), ("FREQ=MONTHLY;BYDAY=-1FR", "2027-01-29", "2027-02-26", True),
                           ("FREQ=MONTHLY;BYDAY=-1FR", "2027-01-29", "2027-02-19", False), ("FREQ=MONTHLY", "2027-01-15", "2027-03-15", True), ("FREQ=YEARLY", "2026-03-15", "2027-03-15", True), ("FREQ=YEARLY", "2026-03-15", "2027-04-15", False), ("FREQ=WEEKLY", "2027-01-05", "2027-01-04", False)):
            self.assertIs(bool(F(r, a, b)), w, (r, b))

    def test_titles_stay_private(self):
        self.cal(priya={"items": [ev("2027-01-19", "08:00", "18:00", summary="Oncology", description="Secret")]})
        o = self.desk("--from", "2027-01-19", "--to", "2027-01-19") + self.desk()
        self.assertNotRegex(o, "Oncology|Secret")

    # -- clocks

    def test_zones_and_clock_changes(self):
        """The US moves on 14 March 2027 and Britain on the 28th, so for two weeks they are four hours apart, not five."""
        os.environ["HIRE_NOW"] = "2027-03-09T09:00:00"
        self.cal(priya={"items": []})
        for day, there in (("2027-03-12", "14:00 to 15:00"), ("2027-03-15", "13:00 to 14:00"), ("2027-03-29", "14:00 to 15:00")):
            o = self.desk("--zone", "Europe/London", "--from", day, "--to", day, "--also", f"{day} {there.replace(' to ', '-')}")
            self.assertRegex(o, f"09:00 to 10:00 \\(Renata {there}\\)", day)
            self.assertEqual("clocks change" in o, day > "2027-03-13")
        self.assertIn("All times are London time", self.desk("--zone", "Europe/London"))
        # a calendar in UTC keeps to the clock on the wall
        self.assertEqual(self.only({"value": [graph("2027-03-15", "13:00", "20:00", "UTC")]}, "2027-03-15"), ["16:00"])
        # and a repeating nine o'clock stays at nine when it does change
        weekly = {"items": [dict(ev("2027-03-01", "09:00", "16:00"), recurrence=["RRULE:FREQ=WEEKLY"], start={"dateTime": "2027-03-01T09:00:00-05:00", "timeZone": NY})]}
        self.assertEqual(self.only(weekly, "2027-03-15"), ["16:00"])

    def test_far_apart(self):
        self.cal(priya={"items": []})
        o = self.desk("--zone", "Asia/Tokyo")  # nine to five in New York is eleven at night to seven
        self.assertIn("Working hours never meet", o)
        o = self.desk("--zone", "Asia/Tokyo", "--also", "any day 21:00-24:00")
        self.assertRegex(o, r"Fri 15 Jan\n   09:00 to 10:00 \(Renata 23:00 to 00:00")
        self.H("times", "--hours", "priya=mon-fri 18:00-22:00")
        o = self.desk("--zone", "Asia/Tokyo")
        self.assertRegex(o, r"Mon 18 Jan\n   \d\d:00 to \d\d:00 \(Renata Tue 19 Jan \d\d:00 to")

    def test_hours(self):
        self.cal(priya={"items": []}, marcus={"items": []})
        self.H("times", "--hours", "priya=mon-thu 14:00-22:00 Europe/London", "--hours", "10:00-16:00")
        o = self.desk("--from", "2027-01-15", "--most", "9")
        self.assertFalse(any(x.startswith("Fri") for x in self.offered(o)))
        self.assertRegex(o, r"\(Priya 1\d:\d0 to")
        self.assertGreaterEqual(min(x[-5:] for x in self.offered(self.T("--name", "Leading people", "--most", "9"))), "10:00")
        self.H("times", "--hours", "priya=")
        self.assertNotIn("(Priya", self.desk())
        cfg = os.path.join(self.d, "hiring.json")
        before = test_hire.slurp(cfg)
        for bad in ("priya=9-5", "priya=whenever", "zed=9:00-17:00", "9:00-17:00 Europe/Atlantis", "priya=mon 9:00-9:00"):
            self.no("STOP", "times", "--hours", bad)
        self.assertEqual(before, test_hire.slurp(cfg))
        self.H("times", "--hours", "priya=mon-fri 22:00-06:00")  # nights
        self.assertIn("23:00", self.desk("--also", "any day 23:00-24:00"))

    def test_words_for_when(self):
        W = lambda s: [(sorted(d) if isinstance(d, set) else str(d), a / 60, b / 60) for d, a, b in times.windows(hire, s, "x")]
        for s, w in (("mon-wed 9:00-12:30", [([0, 1, 2], 9, 12.5)]), ("Tuesday 1-5pm", [([1], 13, 17)]), ("tue 9-5pm", [([1], 9, 17)]), ("fri after 3pm", [([4], 15, 24)]), ("2027-01-19 before noon".replace("noon", "12:00"), [("2027-01-19", 0, 12)]),
                     ("mon 9am-12pm, 2pm-4pm; thu 11:00-13:00", [([0], 9, 12), ([0], 14, 16), ([3], 11, 13)]), ("tomorrow", [("2027-01-15", 0, 24)]), ("weekdays 10 to 11", [([0, 1, 2, 3, 4], 10, 11)]), ("any day 11am-1pm", [([0, 1, 2, 3, 4, 5, 6], 11, 13)]), ("sat 0:00-24:00", [([5], 0, 24)])):
            self.assertEqual(W(s), w, s)
        for s in ("mon 1-5", "mon 9-5", "mon, tue 9:00-12:00", "soon", "mon 25:00-26:00", "", ",", "2027-02-30 9:00-10:00", "mon 9:00", "mon 13pm-14pm"):
            with self.assertRaises(hire.Oops, msg=s):
                W(s)

    # -- nothing

    def test_nothing_fits_says_who(self):
        self.cal(priya={"items": [ev("2027-01-19", "08:00", "18:00")]}, dana={"items": [ev("2027-01-19", "09:00", "15:00")]})
        o = self.desk("--with", "dana,priya", "--from", "2027-01-19", "--to", "2027-01-19")
        self.assertRegex(o, r"Priya Nair: busy at every start that would do. Everyone else could make 5 of them")
        self.assertIn("Dana Whitlock: free at 5 of the 29", o)
        self.assertIn("leaves no 60 minutes", self.desk("--also", "2027-01-19 9:00-9:45", "--from", "2027-01-19"))
        self.assertIn("Working hours never meet", self.desk("--also", "2027-01-19 19:00-21:00"))

    def test_refusals(self):
        self.cal(priya={"items": []})
        B = ("--busy", self.dir)
        for w, a in (("no interview 'Chess'", ("--name", "Chess")), ("which with --name", ("--with", "dana")), ("nobody on the hiring team", ("--name", "Desk exercise", "--with", "zed")), ("5 to 480", ("--name", "Desk exercise", "--minutes", "1")),
                     ("no time zone", ("--zone", "Mars/Base")), ("three months", ("--to", "2028-01-01")), ("not a date", ("--from", "soon")), ("twice", ("--name", "Desk exercise", "--name", "desk exercise")), ("--most", ("--most", "0"))):
            self.no(w, "times", "renata", *B, *a)
        self.no("which candidate", "times")
        self.H("config", "timezone=")
        self.no("time zone first", "times", "renata", *B)

    def test_never_offers_what_is_taken(self):
        """Against a slow, plain check, over random calendars."""
        import random
        R = random.Random(4)
        for _ in range(12):
            L = [ev(f"2027-01-{R.randint(15, 22)}", f"{h:02}:{R.choice(['00', '15', '50'])}", f"{h + R.randint(1, 3):02}:55") for h in [R.randint(8, 16) for _ in range(14)]]
            M = [ev(f"2027-01-{R.randint(15, 22)}", f"{h:02}:20", f"{h + 1:02}:10") for h in [R.randint(8, 16) for _ in range(14)]]
            self.cal(priya={"items": L}, marcus={"items": M})
            o = self.T("--to", "2027-01-22", "--most", "10")
            day = None
            for l in o.split("\n"):
                if l[:1].isdigit() and ". " in l[:4]:
                    day = datetime.strptime(l.split(". ")[1] + " 2027", "%a %d %b %Y")
                elif l.startswith("   ") and " to " in l:
                    s, e = (day + timedelta(hours=int(t[:2]), minutes=int(t[3:])) for t in (l.split()[0], l.split()[2]))
                    for x in L if "Priya" in l else M:
                        a, b = (datetime.fromisoformat(x[k]["dateTime"][:19]) for k in ("start", "end"))
                        self.assertFalse(a < e and s < b, (l, x))


if __name__ == "__main__":
    unittest.main()
