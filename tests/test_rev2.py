"""Found by checking interview times and the unattended inbox against a slow second reckoning, and by breaking them."""
import json, os, shutil, sys, unittest
from datetime import date

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_times
from test_hire import hire
from test_times import NY, REST, ev, graph
from test_inbox import LONG
from test_unattended import Alone
import times

CUSTOM = {"@odata.type": "#microsoft.graph.customTimeZone", "bias": 480, "name": "Customized Time Zone", "standardOffset": {"time": "02:00:00.0000000", "dayOccurrence": 1, "dayOfWeek": "sunday", "month": 11, "year": 0},
          "daylightOffset": {"daylightBias": -60, "time": "02:00:00.0000000", "dayOccurrence": 2, "dayOfWeek": "sunday", "month": 3, "year": 0}}  # Microsoft's own example


class Calendars(test_times.Times):
    def series(self, d, rule, zone=NY, a="09:00", b="17:00", off="-05:00"):
        return {"items": [dict(ev(d, a, b, off), recurrence=["RRULE:" + rule], start={"dateTime": f"{d}T{a}:00{off}", "timeZone": zone})]}

    def test_a_series_that_ended(self):
        self.assertEqual(self.only(self.series("2027-01-04", "FREQ=DAILY;COUNT=5")), self.only({"items": []}))
        self.assertEqual(self.only(self.series("2027-01-05", "FREQ=WEEKLY;COUNT=3")), [])  # the 19th is the third
        self.assertTrue(self.only(self.series("2027-01-05", "FREQ=WEEKLY;COUNT=2")))
        g = lambda n: {"value": [graph("2027-01-05", "09:00", "17:00", type="seriesMaster", originalStartTimeZone="Eastern Standard Time", recurrence={"pattern": {"type": "weekly", "interval": 1, "daysOfWeek": ["tuesday"]}, "range": {"type": "numbered", "numberOfOccurrences": n}})]}
        self.assertEqual(self.only(g(3)), [])
        self.assertTrue(self.only(g(2)))

    def test_until_is_told_in_utc(self):
        # nine in the morning of the 20th in Sydney is ten in the evening of the 19th in London, and five in the afternoon in New York
        self.H("times", "--hours", "priya=0:00-24:00 Australia/Sydney")
        d = self.series("2027-01-06", "FREQ=WEEKLY;UNTIL=20270119T200000Z", "Australia/Sydney", "07:00", "11:00", "+11:00")
        self.cal(priya=d)
        o = self.desk("--from", "2027-01-19", "--to", "2027-01-19", "--also", "any day 15:00-19:00")
        self.assertIn("Nothing fits", o)

    def test_weeks_that_start_on_sunday(self):
        r = {"FREQ": "WEEKLY", "INTERVAL": "2", "BYDAY": "SU,TU", "WKST": "SU"}
        on = lambda **k: [d for d in range(3, 24) if times.falls(dict(r, **k), date(2027, 1, 3), date(2027, 1, d))]
        self.assertEqual(on(), [3, 5, 17, 19])
        self.assertEqual(on(WKST="MO"), [3, 12, 17])

    def test_the_31st_in_outlook(self):
        r = times.rule({"recurrence": {"pattern": {"type": "absoluteMonthly", "interval": 1, "dayOfMonth": 31}, "range": {"type": "noEnd"}}})
        self.assertTrue(times.falls(r, date(2027, 1, 31), date(2027, 2, 28)))
        self.assertFalse(times.falls(r, date(2027, 1, 31), date(2027, 3, 30)))

    def test_a_rule_nobody_can_read_is_not_free(self):
        d = dict(ev("2027-01-15", "09:00", "17:00"), recurrence=["RDATE;TZID=America/New_York:20270119T090000"])
        self.assertEqual(self.only({"items": [d]}), [])

    def test_an_event_that_makes_no_sense(self):
        self.assertEqual(self.only({"items": [ev("2027-01-19", "17:00", "09:00")]}), [])
        e = graph("2027-01-18", "09:00", "10:00", "Moon Standard Time", end={"dateTime": "2027-01-20T10:00:00", "timeZone": "Moon Standard Time"})
        self.assertEqual(self.only({"value": [e]}), [])

    def test_a_day_away_is_a_day_where_they_are(self):
        # Tuesday the 19th in Auckland is mostly Monday the 18th in New York
        self.assertEqual(self.only({"timeZone": "Pacific/Auckland", "items": [{"start": {"date": "2027-01-19"}, "end": {"date": "2027-01-20"}}]}, "2027-01-18"), [])

    def test_hours_outlook_tells_as_rules(self):
        w = {"daysOfWeek": ["monday", "tuesday"], "startTime": "08:00:00.0000000", "endTime": "17:00:00.0000000", "timeZone": CUSTOM}
        d = lambda z: {"value": [{"scheduleId": "priya@c.example", "scheduleItems": [], "workingHours": dict(w, timeZone=z)}]}
        self.assertEqual(self.only(d(CUSTOM))[0], "11:00")
        self.cal(priya=d({"name": "Customized Time Zone"}))
        self.assertIn("a clock I don't know", self.desk())
        self.assertEqual(times.outlook(hire, dict(CUSTOM, bias=-330, standardOffset=None, daylightOffset=None)).key, "Asia/Kolkata")

    def test_a_calendar_under_another_address(self):
        for d in ({"items": [ev("2027-01-19", "09:00", "10:00", organizer={"email": "team@group.calendar.example", "self": True})]}, {"calendars": {"team@group.calendar.example": {"busy": []}}}):
            self.cal(priya=d)
            self.assertRegex(self.desk(), "CHECK Priya Nair's calendar says it belongs to team@group")
        self.cal(priya={"summary": "priya@c.example", "items": REST})
        self.assertNotIn("belongs to", self.desk())

    def test_a_calendar_told_in_words_stays_private(self):
        self.cal(priya="Tuesday 9:00 Oncology appointment, then lunch with the lawyer about the divorce")
        self.no("holds words, which are not a calendar", "times", "renata", "--name", "Desk exercise", "--busy", self.dir)

    def test_hours_as_people_say_them(self):
        for s in ("mon 1:00-5:00", "mon after 3:00", "mon 10:00-1:00", "mon 9:00am-5:00", "mon 9:00-8:00"):
            with self.assertRaises(hire.Oops, msg=s):
                times.windows(hire, s, "x")
        self.assertEqual(times.windows(hire, "mon 22:00-06:00, tue 1:00-2:30pm, sat 0:00-24:00", "x"), [({0}, 1320, 1800), ({1}, 780, 870), ({5}, 0, 1440)])



class Inbox(Alone):
    def test_a_jobs_address_that_is_a_group(self):
        """Google Groups marks everything it passes on as a list, and forms and job boards say a machine sent it."""
        g = {"List_Id": "<jobs.kiln.example>", "Precedence": "list", "List_Unsubscribe": "<mailto:x>"}
        self.mail("Per Vik <per@x.example>", "Baker", LONG, self.cv("Per Vik"), **g)
        self.mail("Per Two <two@x.example>", "Baker", LONG, **g)
        self.mail("Indeed <no-reply@indeedemail.com>", "New application for Baker from Gro Lund", "Gro Lund applied", self.cv("Gro Lund"), Auto_Submitted="auto-generated", Precedence="bulk")
        self.mail("Bo <bo@x.example>", "Automatic reply: Baker", "Away", Auto_Submitted="auto-replied")
        self.mail("News <n@list.example>", "Hiring tips for candidates", "Read on", List_Unsubscribe="<mailto:x>")
        self.assertRegex(self.auto(), r"Filed \(1\)\n  Per Vik(.|\n)*sort out \(2\)\n  Per Two.*\n  Gro Lund.*\nLeft alone: a newsletter or mailing list \(1\), an automatic message \(1\)")

    def test_a_message_in_a_shape_nobody_knows(self):
        self.per()
        with open(os.path.join(self.m, "z.json"), "w") as f:
            json.dump({"messageId": "1", "from": "Q <q@x.example>", "title": "Baker"}, f)
        self.assertIn("Q, new today: not all of it was fetched", self.auto())

    def test_a_preview_beside_the_whole_message(self):
        m = {"id": "18f", "sender": "Per Vik <per@x.example>", "subject": "Baker", "date": "2027-01-12T09:00:00Z"}
        for n, d in (("a", dict(m, snippet="I would")), ("b", dict(m, plaintextBody=LONG, attachments=[{"filename": "cv.txt", "contentBytes": "QmFrZWQgYSBsb2FmIG9yIHR3byBmb3IgYSBzaG9w"}]))):
            with open(os.path.join(self.m, n + ".json"), "w") as f:
                json.dump(d, f)
        self.assertIn("Per Vik for Baker", self.auto())

    def test_nothing_found_in_a_folder_that_is_not_there(self):
        self.m = os.path.join(self.t, "nope")
        self.assertNotIn("found no new mail", self.auto("--none"))
        self.assertIn("WAS NOT LOOKED AT", self.auto("--none"))

    def test_what_waited_is_gone(self):
        self.tor()
        self.auto()
        self.assertIn("since 2027-01-12", self.H("inbox", "--since"))
        shutil.rmtree(os.path.join(self.d, ".mail"))
        self.assertIn("1 message waited here", self.H("today"))
        self.assertIn("since 2026-12-15", self.H("inbox", "--since"))
        self.assertIn("Tor Lie", self.auto())
        self.assertNotIn("INBOX", self.H("today"))

    def test_both_copies_damaged(self):
        self.tor()
        self.auto()
        for f in ("plan.json", "pending.json"):
            with open(os.path.join(self.d, ".mail", f), "w") as h:
                h.write("[{")
        self.empty()
        self.n = 5
        self.per()
        self.assertRegex(self.auto(), "damaged and has been cleared(.|\n)*Per Vik for Baker")
        self.assertIn("since 2026-12-15", self.H("inbox", "--since"))

    def test_a_clock_that_was_wrong(self):
        with open(os.path.join(self.d, "inbox.json"), "w") as f:
            json.dump({"looked": "2030-01-01T00:00Z", "auto": True}, f)
        self.assertIn("INBOX", self.H("today"))
        self.assertIn("since 2026-12-15", self.H("inbox", "--since"))

    def test_mail_with_an_old_date(self):
        self.mail("Per Vik <per@x.example>", "Baker", LONG, self.cv("Per Vik"), date="Thu, 01 Jan 1970 00:00:00 +0000")
        self.assertRegex(self.auto(), "Per Vik, new today: needs the day they applied")


for T, theirs in ((Calendars, test_times.Times), (Inbox, Alone)):
    for t in [t for t in dir(theirs) if t.startswith("test_")]:  # those run in their own files
        setattr(T, t, None)
del Alone, theirs, T

if __name__ == "__main__":
    unittest.main()
