"""Interview times that suit several people. Claude saves everyone's busy times from the calendar connector; this does the
arithmetic: clocks, working hours, other bookings, and several interviews in a row. It reads, and books nothing.

It never prints what a meeting is called, and never takes somebody whose calendar it hasn't seen for free."""
import bisect, calendar, json, os, re
from datetime import date, datetime, time, timedelta, timezone

import zones

UTC, STEP, DAYS = timezone.utc, 15, ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
HOURS, AWAKE = "mon-fri 9:00-17:00", "mon-fri 8:00-20:00"  # an interviewer's day, and what we'd ask of a candidate who hasn't said


# ---------------------------------------------------------------- clocks

def zoned(H, name):
    """A time zone by its usual name, or by the name Windows and Outlook have for it."""
    z = H.zone(name) if re.fullmatch(r"[A-Za-z_]+(/[A-Za-z0-9_+-]+)*", str(name or "")) else None
    if not z and name:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "zones_windows.txt"), encoding="utf-8") as f:
            z = next((H.zone(l.split()[0]) for l in f if l.strip().split(" ", 1)[1].lower() == str(name).strip().lower()), None)
    return z


def outlook(H, t):
    """The zone in someone's Outlook hours. It is often called "Customized Time Zone", and told as rules: how far from UTC,
    and when that moves. A place known to keep the same clock all year stands in for it."""
    z = zoned(H, t.get("name"))
    if z or not isinstance(t.get("bias"), int):
        return z
    off = lambda n: f"{'-' if n < 0 else ''}{abs(n) // 60}:{abs(n) % 60:02}"
    turn = lambda o: f"M{o['month']}.{o['dayOccurrence']}.{('sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday').index(o['dayOfWeek'].lower())}/{o['time'][:8]}"
    s, d = t.get("standardOffset") or {}, t.get("daylightOffset") or {}
    try:
        z = zones.Rule("UTC", f"A{off(t['bias'])}" + (f"B{off(t['bias'] + d['daylightBias'])},{turn(d)},{turn(s)}" if s.get("month") and d.get("month") else ""))
        days = [datetime(H.today().year, 1, 1, 12) + timedelta(i) for i in range(364)]
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "zones_windows.txt"), encoding="utf-8") as f:
            return next((k for k in [H.ZONE] + [H.zone(l.split()[0]) for l in f if l.strip()] if k and all(z.utcoffset(x) == k.utcoffset(x) for x in days)), None)
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def city(z):
    n = getattr(z, "key", None) or str(z)
    return "UTC" if n in ("UTC", "Etc/UTC") else n.split("/")[-1].replace("_", " ")


def wall(d, minutes, z):
    """The moment a clock on the wall in z shows this. 24:00 and later are the next day."""
    return datetime.combine(d + timedelta(minutes // 1440), time(minutes % 1440 // 60, minutes % 60), tzinfo=z).astimezone(UTC)


def clock(s, bare):
    m = re.fullmatch(r"(\d{1,2})(?::(\d\d))?\s*(am|pm)?", s.strip())
    if not m or int(m[2] or 0) > 59 or int(m[1]) > (12 if m[3] else 24) or (m[3] and m[1] in ("0", "00")):
        raise ValueError
    if not m[3] and m[2] and re.match("[1-6]:", s.strip()):
        raise ValueError  # "1:00-5:00" and "after 3:00" mean the afternoon. The small hours are 03:00
    h = int(m[1]) % 12 + 12 * (m[3] == "pm") if m[3] else int(m[1])
    if bare and not m[3] and not m[2] and h < 7:
        raise ValueError  # "1-5" is hardly ever the small hours
    return h * 60 + int(m[2] or 0)


def windows(H, words, what):
    """[(which days, from, to in minutes)] out of "mon-thu 9:00-12:30, 2027-01-19 after 14:00"."""
    out, whole, given = [], False, False
    no = lambda p: H.Oops(f"can't read \"{p.strip()}\" in {what}. Write a day and hours, with commas between: \"mon-thu 9:00-12:30, 2027-01-19 13:00-17:00, fri after 14:00\". Afternoons are 14:00 or 2pm, and nights 02:00")
    days = None
    for part in re.split(r"[,;\n]", words.lower().replace("–", "-")):
        if not part.strip():
            continue
        p, one = part.strip(), r"(?:mon|tues?|wed(?:nes)?|thu(?:rs?)?|fri|sat(?:ur)?|sun)(?:day)?s?"
        m = re.match(rf"(\d{{4}}-\d\d-\d\d|\d\d?[/.]\d\d?[/.]\d{{4}}|today|tomorrow|\+\d+[dw]|weekdays|any ?day|every ?day|daily|{one}(?:\s*(?:-|to)\s*{one})?)(?=\s|$)\s*(.*)", p)
        if m:
            d, p = m[1], m[2]
            k = re.findall(one, d) if d not in ("weekdays",) else ["mon", "fri"]
            if re.match(r"\d|to(day|mor)|\+", d):
                days = H.day(d)
            elif k:
                a, b = DAYS.index(k[0][:3]), DAYS.index(k[-1][:3])
                days = {i % 7 for i in range(a, (b if b >= a else b + 7) + 1)}
            else:
                days = set(range(7))
        elif days is None:
            days = set(range(5))
        p = re.sub(r"^(between|from)\s+(?=.*(-|to|and))", "", p).strip()
        try:
            if not p:
                a, b, whole = 0, 1440, True
            elif re.match(r"(after|from)\s", p):
                a, b = clock(p.split(None, 1)[1], True), 1440
            elif re.match(r"(before|until|till)\s", p):
                a, b = 0, clock(p.split(None, 1)[1], True)
            else:
                x, y = re.split(r"\s*(?:-|to|and)\s*", p)
                if y.endswith("m") and not x.endswith("m"):  # 1-5pm, 9-5pm
                    x += y[-2:] if int(re.match(r"\d+", x)[0]) % 12 < int(re.match(r"\d+", y)[0]) % 12 or y[:2] == "12" else "am" if y[-2] == "p" else "pm"
                a, b = clock(x, True), clock(y, "pm" not in x)
                if b < a and ":" in x and ":" in y and b + 1440 - a <= 720:
                    b += 1440  # a night shift
                if b <= a:
                    raise ValueError
            given = given or bool(p)
        except (ValueError, TypeError):
            raise no(part)
        out.append((days, a, b))
    if whole and given and len(out) > 1:
        raise H.Oops(f"some days in {what} have hours and some don't. Give each its own hours, or 0:00-24:00 for a whole day")
    if not out:
        raise no(words)
    return out


def spell(L):
    t = lambda n: f"{n // 60}:{n % 60:02}"
    def d(x):
        if isinstance(x, date):
            return nice(x)
        if len(x) == 7:
            return "any day"
        s = sorted(x)
        return " and ".join(DAYS[i].title() for i in s) if s != list(range(s[0], s[-1] + 1)) or len(s) < 3 else f"{DAYS[s[0]].title()} to {DAYS[s[-1]].title()}"
    return ", ".join(d(x) + ("" if (a, b) == (0, 1440) else f" from {t(a)}" if b == 1440 else f" until {t(b)}" if not a else f" {t(a)} to {t(b % 1440)}") for x, a, b in L)


def nice(d):
    return f"{d:%a} {d.day} {d:%b}"


def merged(L):
    out = []
    for s, e in sorted(L):
        if out and s <= out[-1][1]:
            out[-1][1] = max(e, out[-1][1])
        elif e > s:
            out.append([s, e])
    return out


def inside(L, s, e):
    i = bisect.bisect_right(L, [s, datetime.max.replace(tzinfo=UTC)]) - 1
    return i >= 0 and L[i][1] >= e


def clear(L, s, e):
    i = bisect.bisect_left(L, [e]) - 1
    return i < 0 or L[i][1] <= s


# ---------------------------------------------------------------- what the calendars say

class Calendar:
    def __init__(self):
        self.seen, self.why, self.zone, self.hours = False, "", None, None
        self.busy, self.series, self.cover, self.cut, self.odd, self.listed, self.other, self.clock = [], 0, [], [], 0, False, "", ""


def moment(H, x, z):
    """A date for a whole day, or a moment. Google gives an offset, Outlook a zone beside it, with seven decimals."""
    x = {"dateTime": x} if isinstance(x, str) else x
    if x.get("date") and not x.get("dateTime"):
        return date.fromisoformat(x["date"][:10])
    m = re.fullmatch(r"(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d)(:\d\d)?(?:\.\d+)?\s*(Z|[+-]\d\d:?\d\d)?", x["dateTime"].strip(), re.I)
    t = datetime.fromisoformat(f"{m[1]}T{m[2]}{m[3] or ''}")
    if m[4]:
        o = m[4].upper().replace(":", "")
        return (t - timedelta(0) if o == "Z" else t - (1 if o[0] == "+" else -1) * timedelta(hours=int(o[1:3]), minutes=int(o[3:]))).replace(tzinfo=UTC)
    z = zoned(H, x["timeZone"]) if x.get("timeZone") else z
    if not z:
        raise ValueError("no zone")
    return t.replace(tzinfo=z).astimezone(UTC)


def rule(e):
    """How an event repeats, from Google's RRULE or Outlook's pattern. What isn't understood counts as busy, never as free."""
    r = e["recurrence"]
    if isinstance(r, dict):
        p, g = r["pattern"], r.get("range") or {}
        nth = {"first": "1", "second": "2", "third": "3", "fourth": "4", "last": "-1"}.get(p.get("index"), "") if "relative" in p["type"] else ""
        return {"FREQ": re.sub("absolute|relative", "", p["type"]).upper(), "INTERVAL": p.get("interval") or 1, "WKST": (p.get("firstDayOfWeek") or "sunday")[:2].upper(), "COUNT": str(g.get("numberOfOccurrences") or "") if g.get("type") == "numbered" else "", "LAST": True, "BYDAY": ",".join(nth + d[:2].upper() for d in p.get("daysOfWeek") or []),
                "BYMONTHDAY": str(p.get("dayOfMonth") or ""), "BYMONTH": str(p.get("month") or ""), "UNTIL": (g.get("endDate") or "").replace("-", "") if g.get("type") == "endDate" else ""}
    return dict(k.split("=", 1) for k in next((l for l in r if l.upper().startswith("RRULE:")), "RRULE:FREQ=?")[6:].upper().split(";") if "=" in k)


def ends(r, s, home):
    """Its last day, on its own clock: UNTIL is told in UTC, and a COUNT has to be counted."""
    if isinstance(s, datetime) and re.fullmatch(r"\d{8}T\d{6}Z", r.get("UNTIL") or ""):
        u = datetime.strptime(r["UNTIL"], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
        r["UNTIL"] = f"{u.astimezone(home) if home else u + timedelta(1):%Y%m%d}"
    n = int(r.get("COUNT") or 0)
    if n and (home or not isinstance(s, datetime)) and r.get("FREQ") in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY") and not (set(r) - {"FREQ", "INTERVAL", "BYDAY", "BYMONTHDAY", "BYMONTH", "COUNT", "UNTIL", "WKST", "LAST"} or r.get("BYDAY") and r.get("BYMONTHDAY") or "-" in (r.get("BYMONTHDAY") or "")):
        d = d0 = s.astimezone(home).date() if isinstance(s, datetime) else s
        for d in (d0 + timedelta(i) for i in range(4000)):
            n -= bool(falls(r, d0, d))
            if not n:
                return dict(r, UNTIL=f"{d:%Y%m%d}")
    return r


def falls(r, d0, d):
    n, by = int(r.get("INTERVAL") or 1), [re.fullmatch(r"([+-]?\d+)?(\w\w)", x) for x in (r.get("BYDAY") or "").split(",") if x]
    if d < d0 or r.get("UNTIL") and f"{d:%Y%m%d}" > r["UNTIL"][:8] or r.get("BYMONTH") and str(d.month) not in r["BYMONTH"].split(","):
        return False
    last = calendar.monthrange(d.year, d.month)[1]
    on = any(m and m[2] == DAYS[d.weekday()][:2].upper() and (not m[1] or int(m[1]) in ((d.day - 1) // 7 + 1, -((last - d.day) // 7 + 1))) for m in by)
    f, months = r.get("FREQ"), (d.year - d0.year) * 12 + d.month - d0.month
    if f == "DAILY":
        return (d - d0).days % n == 0 and (on or not by)
    if f == "WEEKLY":
        week = lambda x: x - timedelta((x.weekday() + (r.get("WKST") == "SU")) % 7)
        return (week(d) - week(d0)).days // 7 % n == 0 and (on if by else d.weekday() == d0.weekday())
    if f in ("MONTHLY", "YEARLY"):
        m = months if f == "MONTHLY" else d.year - d0.year
        return m % n == 0 and (f == "MONTHLY" or bool(r.get("BYMONTH")) or d.month == d0.month) and (on if by else str(d.day) in (r.get("BYMONTHDAY") or str(d0.day)).split(",") or bool(r.get("LAST")) and d.day == last < int(r.get("BYMONTHDAY") or d0.day) or "-" in (r.get("BYMONTHDAY") or ""))
    return True


class Reader:
    def __init__(self, H, b):
        self.H, self.b, self.cal, self.strangers = H, b, {i: Calendar() for i in b.team}, []

    def who(self, s, loose=False):
        s = str(s or "").strip().lower().replace("_", " " if loose else "_")
        k = set(self.H.fold(s).split())
        T = self.b.team.values()
        for f in (lambda t: t.get("email") and s == t["email"].lower(), lambda t: self.H.fold(s) in (self.H.fold(t["id"]), self.H.fold(t["name"]))) + ((lambda t: t.get("email") and set(self.H.fold(t["email"]).split()) <= k, lambda t: set(self.H.fold(t["name"]).split()) <= k) if loose else ()) + ((lambda t: k & set(self.H.fold(t["name"]).split()),) if "@" not in s else ()):
            hit = [t["id"] for t in T if f(t)]
            if len(hit) == 1:
                return hit[0]
        return None

    def files(self, paths):
        for p in paths:
            L = sorted(os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith(".json")) if os.path.isdir(p) else [p]
            if not L:
                raise self.H.Oops(f"no .json files in {p}")
            for f in L:
                stem = "" if f == "-" else os.path.splitext(os.path.basename(f))[0]
                try:
                    self.doc(self.H.given(f), self.who(stem, True), stem or "that")
                except (AttributeError, TypeError, KeyError, RecursionError):
                    raise self.lost(stem or "that")

    def lost(self, name):
        return self.H.Oops(f"{name} isn't a calendar in a shape I know. Save the connector's answer exactly as it came: Google's events or free/busy, or Outlook's calendar view or getSchedule")

    def doc(self, d, who, name):
        if isinstance(d, str):
            try:
                d = json.loads(d)
            except ValueError:
                raise self.H.Oops(f"{name} " + (f"says \"{d}\", which is" if len(d) < 40 else "holds words, which are") + " not a calendar")
        if isinstance(d, list):
            if all(isinstance(e, dict) and ("start" in e or "status" in e) and "scheduleId" not in e for e in d):
                return self.events(d, {}, who, name)
            for x in d:
                self.doc(x, who, name)
            return
        if not isinstance(d, dict):
            raise self.lost(name)
        for k in ("structuredContent", "result", "content"):  # how a connector may wrap its answer
            if d.get(k) and not d.get("isError"):
                return self.doc(d[k], who, name)
        if d.get("type") == "text" and "text" in d:
            return self.doc(d["text"], who, name)
        if d.get("error") and "scheduleId" not in d or d.get("isError"):
            if not who:
                raise self.H.Oops(f"{name} holds an error, not a calendar: {self.H.short(json.dumps(d.get('error') or d.get('content')))}")
            self.cal[who].why = "the calendar gave an error"
        elif isinstance(d.get("calendars"), dict):
            for k, v in d["calendars"].items():
                self.busy(self.who(k) or (who if k == "primary" or len(d["calendars"]) == 1 else None), k, v, d)
        elif isinstance(d.get("value"), list) and any(isinstance(x, dict) and "scheduleId" in x for x in d["value"]):
            for x in d["value"]:
                self.schedule(x)
        elif "scheduleId" in d:
            self.schedule(d)
        elif any(isinstance(d.get(k), list) for k in ("items", "events", "value")):
            self.events(next(d[k] for k in ("items", "events", "value") if isinstance(d.get(k), list)), d, who, name)
        elif isinstance(d.get("busy"), list):
            self.busy(who, name, d, d)
        elif "accessRole" in d or d.get("kind") == "calendar#events":  # an empty list can be left out altogether
            self.events([], d, who, name)
        elif d and all(self.who(k) or "@" in k for k in d):
            for k, v in d.items():
                if self.who(k):
                    self.doc(v, self.who(k), k)
                else:
                    self.strangers.append(k)
        else:
            raise self.lost(name)

    def note_cover(self, c, d):
        if d.get("timeMin") and d.get("timeMax"):
            try:
                c.cover.append([moment(self.H, d["timeMin"], UTC), moment(self.H, d["timeMax"], UTC)])
            except (TypeError, ValueError):
                pass

    def busy(self, who, name, v, d):
        if not who:
            self.strangers.append(name)
            return
        c = self.cal[who]
        if "@" in name and self.who(name) != who:
            c.other = name
        if v.get("errors"):
            c.why = {"notFound": "it isn't shared with you, or the address is wrong"}.get(v["errors"][0].get("reason"), "the calendar gave an error")
            return
        c.seen = True
        self.note_cover(c, d)
        c.listed = c.listed or not c.cover  # it doesn't say which days it covers
        for x in v.get("busy") or []:
            self.add(c, x, None, True)

    def schedule(self, x):
        who = self.who(x["scheduleId"])
        if not who:
            self.strangers.append(x["scheduleId"])
            return
        c = self.cal[who]
        if x.get("error"):
            c.why = "Outlook couldn't look it up"
            return
        if "scheduleItems" not in x and (x.get("availabilityView") or "x").strip("0"):
            c.why = "Outlook gave no times, only a summary"
            return
        c.seen = c.listed = True
        for e in x.get("scheduleItems") or []:
            s = (e.get("status") or "").lower()
            if s not in ("free", "workingelsewhere"):
                self.add(c, e, None, s != "tentative")
        w = x.get("workingHours") or {}
        z = outlook(self.H, w.get("timeZone") or {})
        c.clock = not z and (w.get("timeZone") or {}).get("name")
        if z and w.get("daysOfWeek") and w.get("startTime") and w.get("endTime"):
            a, e = (int(t[:2]) * 60 + int(t[3:5]) for t in (w["startTime"], w["endTime"]))
            if a != e:
                c.hours = ([({DAYS.index(d[:3].lower()) for d in w["daysOfWeek"]}, a, e if e > a else e + 1440)], z)

    def events(self, L, d, who, name):
        me, votes = None, {}
        for e in L:
            for x in [a for a in e.get("attendees") or [] if a.get("self")] + [e[k] for k in ("organizer", "creator") if isinstance(e.get(k), dict) and e[k].get("self")] + ([(e.get("organizer") or {}).get("emailAddress") or {}] if e.get("isOrganizer") is True else []):
                m = (x.get("email") or x.get("address") or "").lower()
                votes[m] = votes.get(m, 0) + 1
        if votes:
            me = max(votes, key=votes.get)
        elif re.search(r"@", str(d.get("summary") or "")):
            me = d["summary"]
        elif re.search(r"users\('([^']+@[^']+)'\)", str(d.get("@odata.context") or "")):
            me = re.search(r"users\('([^']+)'\)", d["@odata.context"])[1]
        them = self.who(me) if me else None
        if who and them and who != them:
            raise self.H.Oops(f"{name} is said to be {self.b.team[who]['name']}'s calendar, but it is {self.b.team[them]['name']}'s ({me}). Fetch the right one")
        who = who or them
        if not who:
            if me:
                self.strangers.append(me)
                return
            raise self.H.Oops(f"can't tell whose calendar {name} is. Name each file after the person: " + ", ".join(f"{i}.json" for i in list(self.b.team)[:3]))
        c = self.cal[who]
        c.seen = c.listed = True
        if me and not them:
            c.other = me
        c.cut.append(bool(d.get("nextPageToken") or d.get("@odata.nextLink")))
        self.note_cover(c, d)
        z = zoned(self.H, d.get("timeZone"))
        c.zone = z or c.zone
        mine = {self.b.team[who].get("email") or "", (me or "").lower()} - {""}
        for e in L:
            kind = re.sub(r"[^a-z]", "", str(e.get("eventType") or "").lower())
            show = str(e.get("showAs") or "").lower()
            if e.get("status") == "cancelled" or e.get("isCancelled") or kind in ("workinglocation", "birthday") or e.get("transparency") == "transparent" or e.get("availability") == "AVAILABILITY_FREE" or show in ("free", "workingelsewhere"):
                continue
            said = (e.get("responseStatus") or {}).get("response", "") if isinstance(e.get("responseStatus"), dict) else next((a.get("responseStatus") or "" for a in e.get("attendees") or [] if a.get("self") or (a.get("email") or "").lower() in mine), "")
            if said == "declined":
                continue
            self.add(c, e, z, not (said in ("needsAction", "tentative", "tentativelyAccepted", "notResponded") or e.get("status") == "tentative" or show == "tentative" or kind == "focustime"))

    def add(self, c, e, z, firm):
        """Keep (firm, start, end, how it repeats). One with a time that can't be read takes its whole day."""
        try:
            again = e.get("recurrence") and not e.get("recurringEventId") and e.get("type") not in ("occurrence", "exception")
            s, t = moment(self.H, e["start"], z), moment(self.H, e["end"], z)
            if e.get("isAllDay"):  # midnight to midnight wherever they are, whatever zone it is given in
                s, t = (date.fromisoformat(e[k]["dateTime"][:10]) for k in ("start", "end"))
            r = None
            if again:
                c.series += 1
                home = isinstance(s, datetime) and ((zoned(self.H, e.get("originalStartTimeZone")) if "showAs" in e or "isAllDay" in e else zoned(self.H, e["start"].get("timeZone"))) or z)
                r = (ends(rule(e), s, home), home)
                falls(r[0], date(2027, 1, 1), date(2027, 1, 1))
            if t < s:
                raise ValueError("ends before it starts")
            c.busy.append((firm, s, t, r))
        except (KeyError, TypeError, ValueError, AttributeError, StopIteration, OverflowError, IndexError):
            c.odd += 1
            m = [re.search(r"\d{4}-\d\d-\d\d", json.dumps(e.get(k))) for k in ("start", "end")]
            try:
                d = date.fromisoformat(m[0][0])
                c.busy.append((True, d, max(d, date.fromisoformat(m[1][0]) if m[1] else d) + timedelta(1), None))
            except (TypeError, ValueError):
                pass


class Person:
    """When someone works, what is firmly in their way, and what they haven't said yes to."""

    def __init__(self, name, zone, wins, lo, hi, cal=None):
        self.name, self.zone, self.wins, self.cal, self.whole = name, zone, wins, cal, set()
        span = [lo + timedelta(i) for i in range(-2, (hi - lo).days + 3)]
        self.on = merged([[wall(d, a, zone), wall(d, e, zone)] for d in span for days, a, e in wins if (d == days if isinstance(days, date) else d.weekday() in days)])
        firm, soft, own = [], [], cal and cal.zone or zone
        for hard, s, t, again in cal.busy if cal else ():
            L = firm if hard else soft
            if again and isinstance(s, datetime):
                r, home = again
                a = s.astimezone(home or zone)
                L += [[x, x + (t - s)] for d in span for k in range((t - s).days + 1) if falls(r, a.date(), d - timedelta(k)) for x in [wall(d - timedelta(k), a.hour * 60 + a.minute, home or zone)]]
            elif not isinstance(s, datetime):
                for d in span:
                    if any(falls(again[0], s, d - timedelta(k)) for k in range(max(1, (t - s).days))) if again else s <= d < max(t, s + timedelta(1)):
                        L.append([wall(d, 0, own), wall(d, 1440, own)])
                        if hard:
                            self.whole.add(d)
            else:
                L.append([s, t])
        if cal and cal.cover and not cal.listed:  # past what was asked for, nothing is known
            C = merged(cal.cover)
            edge = [wall(span[0], 0, UTC)] + [x for w in C for x in w] + [wall(span[-1], 1440, UTC)]
            firm += [[a, e] for a, e in zip(edge[::2], edge[1::2]) if a < e]
        self.firm, self.soft = firm, merged(soft)
        self.last = max([t for _, s, t, again in cal.busy if isinstance(t, datetime)] or [None]) if cal and cal.listed and not cal.series else None

    def book(self, L):
        self.firm = merged(self.firm + L)
        return self

    def free(self, s, e, strict=True):
        return inside(self.on, s, e) and clear(self.firm, s, e) and (not strict or clear(self.soft, s, e))


# ---------------------------------------------------------------- the command

def set_hours(H, b, L):
    for s in L:
        n, eq, w = s.partition("=")
        n, w = (b.mate(n), w.strip()) if eq else (None, s.strip())
        t = b.team[n] if n else b.cfg
        if w:
            hours(H, w, "those hours", H.ZONE)
            t["hours"] = w
        else:
            t.pop("hours", None)
    H.put(os.path.join(b.root, "hiring.json"), json.dumps(b.cfg, ensure_ascii=False, indent=1) + "\n")
    print(f"Everyone: {b.cfg.get('hours') or HOURS}, {city(H.ZONE)} time, unless their own is below or in Outlook")
    for t in b.team.values():
        if t.get("hours"):
            print(f"{t['name']}: {t['hours']}")


def hours(H, words, what, z, usual=HOURS):
    """("mon-thu 10:00-16:00 Europe/Berlin") as windows and a zone. Either can be left out."""
    words, there = str(words), r"\b(?:[A-Z][A-Za-z_]+/[A-Za-z0-9_+/-]+|UTC)\b"
    m = re.search(there, words)
    if m:
        z = zoned(H, m[0])
        if not z:
            raise H.Oops(f"there is no time zone called {m[0]}. It is a continent and a large city, like America/New_York")
        words = words.replace(m[0], " ")
    return windows(H, words if words.strip() else re.sub(there, "", usual), what), z


def steps(H, b, x, a):
    j = b.jobs[x["job"]]
    if a.name:
        L = []
        for n in a.name:
            p = next((p for p in j["plan"] if H.fold(p["name"]) == H.fold(n)), None)
            if not p and not a.who_with:
                raise H.Oops(f"the plan has no interview '{n}'. It has: {', '.join(p['name'] for p in j['plan']) or 'none yet'}. For one outside it, say who: --with")
            L.append(p or {"name": H.text(n, "the interview's name", 80)})
        if len({H.fold(p["name"]) for p in L}) < len(L):
            raise H.Oops("the same interview is there twice")
    else:
        open_ = [p for p in j["plan"] if not any(H.fold(v["name"]) == H.fold(p["name"]) for v in b.of(x))]
        names = H.stage_names(j)
        L = next((M for s in names[names.index(x["stage"]):] + [""] for M in [[p for p in open_ if H.fold(p.get("stage") or "") == H.fold(s)]] if M), None)
        if not L:
            raise H.Oops(f"nothing in the plan is left to book for {b.name(x)}. To find a new time for one of these, name it with --name: {', '.join(p['name'] for p in j['plan']) or 'there is no plan yet'}")
    if len(L) > 8:
        raise H.Oops("eight interviews in a row at most")
    if len(L) > 1 and (a.who_with or a.minutes):
        raise H.Oops(f"--with and --minutes go with one interview. Say which with --name: {', '.join(p['name'] for p in L)}")
    out = []
    for p in L:
        who = list(dict.fromkeys(b.mate(w) for w in a.who_with.split(",") if w.strip())) if a.who_with else [p["who"]] if p.get("who") in b.team else []
        if not who:
            raise H.Oops(f"the plan doesn't say who runs {p['name']}. Add --name {json.dumps(p['name'], ensure_ascii=False)} --with, or put them in the plan")
        n = a.minutes or p.get("minutes") or 45
        if not isinstance(n, (int, float)) or not 5 <= n <= 480:
            raise H.Oops("an interview is 5 to 480 minutes")
        out.append({"name": p["name"], "who": who, "minutes": int(n)})
    return out


def up(t, n=STEP):
    """The next quarter of an hour."""
    x = int(t.timestamp())
    return datetime.fromtimestamp(-(-x // (n * 60)) * n * 60, UTC)


def rows(S, T, can, gap, wait):
    """{start: [(step, start)]}: every way to begin a run, the interviews in the first order that works."""
    full, memo = (1 << len(S)) - 1, {}

    def go(mask, t):
        if mask == full:
            return ()
        if (mask, t) not in memo:
            memo[mask, t] = next(((((k, s),) + r) for w in range(0, wait + 1, STEP) for s in [t + timedelta(minutes=w)] for k in range(len(S)) if not mask >> k & 1 and can(k, s)
                                  for r in [go(mask | 1 << k, up(s + timedelta(minutes=S[k]["minutes"] + gap)))] if r is not None), None)
        return memo[mask, t]
    out = {}
    for t in T:
        r = go(0, t) if any(can(k, t) for k in range(len(S))) else None
        if r and r[0][1] == t:
            out[t] = r
    return out


def pick(starts, most, home, theirs):
    """A few, on different days, mornings and afternoons in turn, on the hour where that can be had."""
    days = {}
    for t in starts:
        days.setdefault(t.astimezone(home).date(), []).append(t)
    best = lambda L, i: min(L, key=lambda t: ((t.astimezone(theirs).hour >= 12) != bool(i % 2), (0, 2, 1, 2)[t.astimezone(home).minute // 15 % 4], t))
    out = [best(L, i) for i, L in enumerate(list(days.values())[:most])]
    while len(out) < most:
        left = [t for t in starts if all(abs(t - o) >= timedelta(hours=2) for o in out)]
        if not left:
            break
        out.append(best(left, len(out)))
    return sorted(out)


def run(H, b, a):
    Oops = H.Oops
    if not H.ZONE:
        raise Oops("set the team's time zone first, or every time here could be hours off: config timezone=America/New_York")
    if a.hours:
        if a.who:
            raise Oops("save the hours by themselves first: times --hours \"dana=mon-thu 10:00-16:00\"")
        return set_hours(H, b, a.hours)
    if not a.who:
        raise Oops("for which candidate? times \"Maya Chen\" --busy calendars")
    x = b.app(a.who, a.job)
    S, home, name = steps(H, b, x, a), H.ZONE, b.name(x)
    first = name.split()[0]
    their = zoned(H, a.zone) if a.zone else home
    if not their:
        raise Oops(f"there is no time zone called {a.zone}. It is a continent and a large city, like Europe/London")
    if not 0 <= a.gap <= 240 or not 1 <= a.most <= 10:
        raise Oops("--break is 0 to 240 minutes, and --most is 1 to 10")
    now = H.now().replace(tzinfo=home)
    d, m = now.date(), now.hour * 60 + now.minute
    while d.weekday() > 4:
        d, m = d + timedelta(1), 0
    soon = up(wall(d + timedelta(3 if d.weekday() == 4 else 1), m, home))  # a full working day's notice
    lo = max(H.day(a.start) if a.start else soon.astimezone(home).date(), soon.astimezone(home).date())
    hi = H.day(a.to) if a.to else lo + timedelta(13)
    if hi < lo:
        raise Oops(f"nothing before {nice(lo)} gives people a full working day's notice. Look later, with --to")
    if (hi - lo).days > 92:
        raise Oops("three months at most in one look")
    team = list(dict.fromkeys(w for s in S for w in s["who"]))
    title = f"{name}, {b.jobs[x['job']]['title']}: " + ", then ".join(f"{s['name']} ({s['minutes']} minutes, {' and '.join(b.team[w]['name'] for w in s['who'])})" for s in S).replace(", then ", ", ")
    if not a.busy:
        print(f"{title}\nFetch these calendars from {lo} to {hi + timedelta(1)}, {getattr(home, 'key', home)}, every page, and save each answer as it came, in one folder outside this one:")
        for w in team:
            print(f"  {w}.json: {b.team[w].get('email') or 'no address on file, ask'}")
        print("One free/busy answer for everyone will do in place of these. Repeating events as single dates: singleEvents in Google, calendarView in Outlook.\nThen run this again with --busy <folder> --from " + f"{lo} --to {hi}, and delete the folder afterwards")
        return
    R = Reader(H, b)
    R.files(a.busy)
    P, lost = {}, []
    for w in team:
        t, c = b.team[w], R.cal[w]
        if c.cut and all(c.cut):
            c.why, c.seen = "the list was cut off, and there is another page to fetch", False
        if not c.seen:
            lost.append(w)
        usual = b.cfg.get("hours") or HOURS
        wins, z = hours(H, t["hours"], f"{t['name']}'s hours", home, usual) if t.get("hours") else c.hours or hours(H, usual, "the team's hours", home)
        P[w] = Person(t["name"], z, wins, lo, hi, c if c.seen else None)
    missing = "; ".join(f"{b.team[w]['name']} ({R.cal[w].why or ('nothing in there is theirs' if b.team[w].get('email') else 'no address on file: name the file ' + w + '.json')})" for w in lost)
    odd = ("\nIn there, but nobody on the team: " + ", ".join(dict.fromkeys(R.strangers))) if R.strangers and lost else ""
    if len(lost) == len(team):
        raise Oops(f"no calendar for {missing}. Without one there is no telling when they are free{odd}")
    said = windows(H, a.also, f"when {first} is free") if a.also else None
    C = Person(name, their, said or windows(H, AWAKE, ""), lo, hi)
    fresh = {H.fold(s["name"]) for s in S}
    for v in b.ivs.values():
        if v.get("off") or v["cards"] or v["app"] == x["id"] and H.fold(v["name"]) in fresh:
            continue
        try:
            s = datetime.fromisoformat(v["at"]).replace(tzinfo=home).astimezone(UTC)
            L = [[s, s + timedelta(minutes=v["minutes"])]]
        except (ValueError, TypeError, OverflowError):
            continue
        for p in ([P[v["who"]]] if v["who"] in P else []) + ([C] if b.apps[v["app"]]["who"] == x["who"] else []):
            p.firm = p.firm + L
    for p in [C, *P.values()]:
        p.book([])
    T, end = [max(soon, up(wall(lo, 0, home)))], wall(hi, 1440, home)
    while T[-1] < end:
        T.append(T[-1] + timedelta(minutes=STEP))
    T.pop()
    length = [timedelta(minutes=s["minutes"]) for s in S]

    def look(strict, wait=0):
        memo = {}

        def can(k, t):
            if (k, t) not in memo:
                memo[k, t] = t + length[k] <= end and C.free(t, t + length[k]) and all(P[w].free(t, t + length[k], strict) for w in S[k]["who"])
            return memo[k, t]
        return rows(S, T, can, a.gap, wait), can
    found, loose = {}, False
    for strict, wait in ((True, 0), (True, 60), (False, 0), (False, 60)):
        if not found and (len(S) > 1 or not wait):
            found, loose = look(strict, wait)[0], not strict
    print(title)
    away = city(their) != city(home) and any(t.astimezone(home).utcoffset() != t.astimezone(their).utcoffset() for t in (T[:1] + T[-1:] or [now]))
    print(f"Times are {city(home)} time" + (f", then {first}'s in {city(their)}" if away else "") + f". Looked from {nice(lo)} to {nice(hi)}")
    if said:
        print(f"{first} said: {spell(said)}, {city(their)} time")
    if lost:
        print(f"CHECK no calendar for {missing}. That is not the same as free: ask them before you offer any of this{odd}")
    notes(H, b, a, team, P, R, found, T, home, their)
    if not found:
        return nothing(H, b, S, P, C, T, look, length, first, home, said, lost)
    span = lambda t, n, z, d0: (f"{nice(t.astimezone(z))} " if t.astimezone(z).date() != d0 else "") + f"{t.astimezone(z):%H:%M} to {(t + n).astimezone(z):%H:%M}"
    if loose:
        print("CHECK nothing is wholly clear. These go over things people haven't said yes to, or time they keep for their own work. Ask whoever is named first")
    best = pick(sorted(found), a.most, home, their)
    for i, t in enumerate(best, 1):
        d0 = t.astimezone(home).date()
        print(f"\n{i}. {nice(d0)}")
        for k, s in found[t]:
            others = [f"{b.team[w]['name'].split()[0]} {span(s, length[k], P[w].zone, d0)}" for w in S[k]["who"] if s.astimezone(P[w].zone).utcoffset() != s.astimezone(home).utcoffset()]
            held = [b.team[w]["name"] for w in S[k]["who"] if not P[w].free(s, s + length[k])]
            print("   " + span(s, length[k], home, d0) + (f" {S[k]['name']}, {' and '.join(b.team[w]['name'] for w in S[k]['who'])}" if len(S) > 1 else "") + (f" ({'; '.join(([f'{first} ' + span(s, length[k], their, d0)] if s.astimezone(their).utcoffset() != s.astimezone(home).utcoffset() else []) + others)})" if others or s.astimezone(their).utcoffset() != s.astimezone(home).utcoffset() else "") + (f". Ask {' and '.join(held)}" if held else ""))
    if lost or loose:
        print("\nNothing is booked or held")
        return
    def ampm(t):
        t = t.astimezone(their)
        return f"{t.hour % 12 or 12}:{t:%M} {'am' if t.hour < 12 else 'pm'}"
    full = lambda t: f"{t.astimezone(their):%A} {t.astimezone(their).day} {t.astimezone(their):%B}, {ampm(t)} to {ampm(found[t][-1][1] + length[found[t][-1][0]])}"
    crew = [b.team[w]["name"] for w in dict.fromkeys(w for k, _ in found[best[0]] for w in S[k]["who"])]
    print(f"\nFor the message to {first}: \"You would meet {', '.join(crew[:-1]) + ' and ' + crew[-1] if len(crew) > 1 else crew[0]}" + (f", {len(S)} conversations one after another" if len(S) > 1 else "") + f". {'Would any of these suit you' if len(best) > 1 else 'Would this suit you'}? {'; '.join(full(t) for t in best)}. {'All times are' if len(best) > 1 else 'That is'} {city(their)} time.\"")
    if not a.zone and (b.jobs[x["job"]].get("remote") or not b.jobs[x["job"]].get("place")):
        print(f"CHECK is {first} in {city(home)} time too? If not, run it again with --zone Europe/London, or wherever it is")
    print("\nNothing is booked or held. Once they agree, write it down, in " + city(home) + " time. For choice 1:")
    q = lambda s: json.dumps(s, ensure_ascii=False)
    for k, s in found[best[0]]:
        for w in S[k]["who"]:
            old = next((v for v in b.of(x) if H.fold(v["name"]) == H.fold(S[k]["name"]) and not v["cards"] and (v["who"] == w or len(S[k]["who"]) == 1)), None)
            at = f"--at \"{s.astimezone(home):%Y-%m-%d %H:%M}\""
            print("  interview " + (f"--id {old['id']} {at}" + (f" --with {w}" if old["who"] != w else "") if old else f"{x['id']} --name {q(S[k]['name'])} {at}" + (f" --with {w}" if a.who_with else "") + (f" --minutes {a.minutes}" if a.minutes else "")))


def notes(H, b, a, team, P, R, found, T, home, their):
    """What could make the times wrong, in as few lines as there are."""
    for w in team:
        c, p, n = R.cal[w], P[w], b.team[w]["name"]
        if not c.seen:
            continue
        if c.clock and not b.team[w].get("hours"):
            print(f"CHECK {n}'s hours in Outlook are on a clock I don't know, so the team's usual hours are used. Ask, then: times --hours")
        if c.other:
            print(f"CHECK {n}'s calendar says it belongs to {c.other}, which isn't the address on file. Is it theirs?")
        if c.listed and not c.busy:
            print(f"CHECK {n}'s calendar has nothing in it that takes up time. Is that right?")
        elif p.last and found and max(found) - p.last > timedelta(days=1):
            print(f"CHECK the last thing in {n}'s calendar is on {nice(p.last.astimezone(p.zone))}. If it was only fetched up to there, later times aren't known")
        if c.cover and not c.listed and T and merged(c.cover)[-1][1] < T[-1] - timedelta(hours=8):
            print(f"CHECK {n}'s free/busy was only asked for up to {nice(merged(c.cover)[-1][1].astimezone(home))}, so nothing later is offered")
        if c.odd:
            print(f"CHECK {H.many(c.odd, 'event')} in {n}'s calendar couldn't be read. Any with a date counts as that whole day")
        if c.series:
            print(f"CHECK {n}'s repeating events came as a rule, not as dates. They are worked out here, but a date that was moved or skipped may be wrong")
        if c.zone and not b.team[w].get("hours") and not c.hours and T and T[0].astimezone(c.zone).utcoffset() != T[0].astimezone(p.zone).utcoffset():
            print(f"CHECK {n}'s calendar is on {city(c.zone)} time, but working hours are counted in {city(p.zone)}. If {n} is there: times --hours \"{w}={getattr(c.zone, 'key', '')}\"")
    if found:
        t0 = H.now().replace(tzinfo=home).astimezone(UTC)
        for z in {city(z): z for z in [home, their] + [p.zone for p in P.values()]}.values():
            t = next((t for t in sorted(found) if t.astimezone(z).utcoffset() != t0.astimezone(z).utcoffset()), None)
            if t:
                print(f"The clocks change in {city(z)} before {nice(t.astimezone(z))}. These times allow for it")


def nothing(H, b, S, P, C, T, look, length, first, home, said, lost):
    """Who and what is in the way."""
    print("\nNothing fits.")
    span = lambda k: [t for t in T if C.free(t, t + length[k])]
    single, can = {}, look(False)[1]
    for k, s in enumerate(S):
        W = [P[w] for w in s["who"]]
        L, on = span(k), f" for {s['name']}" if len(S) > 1 else ""
        M = [t for t in L if all(inside(p.on, t, t + length[k]) for p in W)]
        single[k] = sum(can(k, t) for t in M)
        if single[k]:
            continue
        if not L:
            print(f"{'What ' + first + ' said leaves no' if said else first + ' has no'} {s['minutes']} minutes free in these days{on}")
        elif not M:
            print(f"Working hours never meet{on}: " + "; ".join(f"{p.name} {spell(p.wins)}, {city(p.zone)} time" for p in W) + (f"; {first} {spell(C.wins)}, {city(C.zone)} time" if city(C.zone) != city(home) or said else ""))
        else:
            for p in W:
                n = sum(clear(p.firm, t, t + length[k]) for t in M)
                alone = sum(all(q is p or clear(q.firm, t, t + length[k]) for q in W) for t in M)
                whole = sorted(d for d in p.whole if T[0].astimezone(p.zone).date() <= d <= T[-1].astimezone(p.zone).date() and any(d.weekday() in x if isinstance(x, set) else d == x for x, *_ in p.wins))
                if n < len(M):
                    print(f"{p.name}{on}: " + ("busy at every start that would do" if not n else f"free at {n} of the {len(M)} starts that would do") + (f". Everyone else could make {alone} of them" if alone and len(W) > 1 else "")
                          + (f". Has something marked busy for the whole of {', '.join(nice(d) for d in whole[:5])}{' and more' if len(whole) > 5 else ''}: is that really a day away?" if whole else ""))
    if all(single.values()):
        print("Each interview has times of its own, but there is no day when they fit one after another. Split them over two days, one at a time: " + "; ".join(f"--name {json.dumps(s['name'], ensure_ascii=False)}" for s in S))
    else:
        print("Look further ahead with --to, ask whoever is in the way what could move or whether they can start earlier or end later (times --hours), or have someone else run it (--with, and tell the user it changes the plan)")
