"""What depends on where people are hired: money, dates, words, how long to keep things. Also arrangements for an interview
(what to do, never why), and telling many people no at once. countries.txt holds each country's money, name and time zones.
hire.py puts itself in H."""
import argparse, functools, os, re
from datetime import date

import papers

H = None
COUNTRY = ""  # the team's, once hiring.json is read
EU = set("AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split())
MONTH_FIRST = set("US AS BZ FM GU MH MP PH PR PW UM VI".split())
UNSURE = set("CA CN HU JP KP KR LT MN TW ZA".split())  # both ways are in use, or the year goes first
RESUME = MONTH_FIRST | set("CA AU IN SG JP KR CN".split())
MONTHS = "january february march april may june july august september october november december".split()
OTHER = {"USA": "US", "UK": "GB", "GREAT BRITAIN": "GB", "BRITAIN": "GB", "ENGLAND": "GB", "SCOTLAND": "GB", "WALES": "GB", "NORTHERN IRELAND": "GB", "CZECHIA": "CZ", "HOLLAND": "NL", "THE NETHERLANDS": "NL", "SOUTH KOREA": "KR"}


# ---------------------------------------------------------------- which country

@functools.lru_cache(None)
def book():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "countries.txt"), encoding="utf-8") as f:
        return {c: (cur, n, set(z.split())) for c, cur, n, z in (l.rstrip("\n").split("\t") for l in f)}


def code(s):
    """Two letters for a country, however it was written. "" when there is no such place."""
    s = str(s or "").strip().upper()
    s = OTHER.get(s, s)
    return s if s in book() else next((c for c, (_, n, _) in book().items() if n.upper() == s), "")


def named(c):
    n = book()[c][1] if c in book() else c
    return "the " + n if n.startswith("United") else n


def of_zone(z):
    return next((c for c, (_, _, Z) in book().items() if z in Z), "") if z else ""


def team(cfg):
    return code(cfg.get("country")) or of_zone(cfg.get("timezone"))


def of(j):
    """The job's own country, or the team's."""
    L = j.get("countries") or []
    return code(j.get("country")) or (code(L[0]) if j.get("remote") and len(L) == 1 else "") or COUNTRY


def usual(c):
    return book().get(c, ("",))[0]


def cur(b, j):
    """The money a job is paid in: what it says itself, or its country's where that isn't the team's, or the team's."""
    own = (j.get("pay") or {}).get("currency")
    return own or b.cur == (usual(COUNTRY) or "USD") and usual(of(j)) or b.cur


def settle(cfg, given):
    """After a change to the settings: brings country and currency in line, and says what was assumed. given is what the user named."""
    out = []
    if "timezone" in given and "country" not in given and not cfg.get("country") and of_zone(cfg.get("timezone")):
        cfg["country"] = of_zone(cfg["timezone"])
        out.append(f"Country: {cfg['country']}, going by the time zone. If that is wrong, give the right one: config country=" + ("US" if cfg["country"] == "GB" else "GB"))
    c, money = team(cfg), usual(team(cfg))
    if ("country" in given or out) and "currency" not in given and money and cfg.get("currency") != money:
        cfg["currency"] = money
        out.append(f"Pay is shown in {money}. Another currency: config currency={'USD' if money == 'EUR' else 'EUR'}, say")
    if money and cfg.get("currency") != money and {"country", "currency", "timezone"} & set(given):
        out.append(f"CHECK pay is shown in {cfg.get('currency')}, and people in {named(c)} are usually paid in {money}. If that is what you meant, leave it. If not: config currency={money}")
    return out


def pay_gaps(b, j):
    if not j.get("pay"):
        return []
    c, m, own = of(j), cur(b, j), j["pay"].get("currency")
    if not c:
        return [] if own or b.cur != "USD" else ["Pay is shown in US dollars only because nobody has said which country this is in: config country=US, or whichever it is"]
    if usual(c) and m != usual(c):
        return [f"Pay is in {m}, and people in {named(c)} are usually paid in {usual(c)}. If {m} is right, leave it. If not, " + (f"change the currency in the job's pay to {usual(c)}" if own else f"config currency={usual(c)}, or \"currency\": \"{usual(c)}\" in this job's pay")]
    if not own and m != b.cur and COUNTRY:
        return [f"Pay for this one is in {m}, because the job is in {named(c)}. If that is wrong, put \"currency\": \"{b.cur}\" in its pay"]
    return []


# ---------------------------------------------------------------- its words and dates

def cv(c):
    return "resume" if not c or c in RESUME else "CV"


def said(iso, c):
    d = date.fromisoformat(iso)
    m = MONTHS[d.month - 1].capitalize()
    return f"{m} {d.day}" if not c or c in MONTH_FIRST | {"CA"} else f"{d.day} {m}"


def no_pay(c):
    return "No pay range. " + ("Several US states and the EU require one, and people skip postings without it" if not c else "Several US states require one, and people skip postings without it" if c == "US"
                               else "In the EU applicants are to be told the pay early on, and people skip postings without it" if c in EU else "People skip postings without it")


def no_benefits(c):
    return "Nothing about benefits. " + ("Some US states want them on a posting beside the pay. " if not c or c == "US" else "") + "Ask what there is, and never make any up"


def keeping(c):
    """Why an employer may have to hold on to an application."""
    if not c or c == "US":
        return "Employers often have to keep them (US federal rules say a year, California longer), and must if there is a complaint"
    if c == "GB":
        return "Employers usually keep them until the time to bring a tribunal claim has passed (six months for most in Great Britain since October 2026, and it can run longer), and must if there is a complaint or a claim. But someone who asks has a right to an answer within a month"
    return ("Employers usually keep them until the time to bring a claim has passed, which differs by country, and must if there is a complaint" + (". But someone who asks has a right to an answer within a month" if c in EU else ""))


def day(s):
    """A date as people write it: 20 January 2027, or 20/01/2027 where the country settles which comes first. None if it isn't one."""
    s = " ".join(str(s).strip().lower().replace(",", " ").split())
    m = re.fullmatch(r"(\d\d?)([/.])(\d\d?)\2(\d{4})", s)
    if m:
        p, q, y = int(m[1]), int(m[3]), int(m[4])
        if COUNTRY in MONTH_FIRST:
            if p > 12 >= q:
                raise H.Oops(f"'{s}': in {named(COUNTRY)} the month comes first, so that isn't a date. Write {y}-{q:02}-{p:02} if that is what you mean")
            p, q = q, p
        elif not COUNTRY or COUNTRY in UNSURE:
            if p <= 12 and q <= 12 and p != q:
                raise H.Oops(f"'{s}' could be {p} {MONTHS[q - 1].capitalize()} or {q} {MONTHS[p - 1].capitalize()}. Write it as {y}-{q:02}-{p:02} or {y}-{p:02}-{q:02}")
            if q > 12:
                p, q = q, p
    else:
        m = re.fullmatch(r"(\d\d?)(?:st|nd|rd|th)? ([a-z]{3,9})\.? (\d{4})", s)
        n = None if m else re.fullmatch(r"([a-z]{3,9})\.? (\d\d?)(?:st|nd|rd|th)? (\d{4})", s)
        if not (m or n):
            return None
        d, w, y = (m[1], m[2], m[3]) if m else (n[2], n[1], n[3])
        w = "sep" if w == "sept" else w
        q = next((i for i, x in enumerate(MONTHS, 1) if w in (x, x[:3])), None)
        if not q:
            return None
        p, y = int(d), int(y)
    try:
        return date(y, q, p)
    except ValueError:
        return None


# ---------------------------------------------------------------- a message with a date in it

_MON = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)[a-z]*\.?"
_WEEKDAY = r"(?:mon|tues|wednes|thurs|fri|satur|sun)day"
_DATE = (rf"(?:(?i:{_WEEKDAY}),? (?:the )?)?(?:\d{{1,2}}(?:st|nd|rd|th)?(?: of)? {_MON}|{_MON} \d{{1,2}}(?:st|nd|rd|th)?)(?!\w)|\b\d{{4}}-\d\d-\d\d\b|\b\d{{1,2}}[/.]\d{{1,2}}[/.]\d{{2,4}}\b|\b\d{{1,2}}/\d{{1,2}}\b"
         rf"|(?i:\b{_WEEKDAY}(?: \d{{1,2}}(?:st|nd|rd|th))?\b|\bthe \d{{1,2}}(?:st|nd|rd|th)\b|\b(?:tomorrow|tonight|noon|midday|end of (?:the |this |next )?(?:day|week|month)|(?:this|next) (?:week|month)|in (?:\d+|two|three|a few) (?:days|weeks))\b)")
_TIMES = [re.compile(rf"\b(?i:by|before|until|till|deadline|no later than|expires?|lapses?)\b[^.!?]{{0,30}}?(?:{_DATE})"), re.compile(_DATE),
          re.compile(r"(?i)\bby (?!e-?mail|phone|post|text|letter|the way|hand|bus|car|train|myself|far|now\b)(?:the )?\w+(?: \w+)?")]


def short(s, n=90):
    """The start of what they wrote, or the part of it that holds a date, so a deadline is never cut off."""
    s = " ".join(s.split())
    if len(s) <= n:
        return s
    head = s[:n].rsplit(" ", 1)[0]
    m = next((m for m in (p.search(s) for p in _TIMES) if m), None)
    if not m or m.end() <= len(head):
        return head + "..."
    a = max(0, min(m.start(), m.end() - n + 10))
    a = max(a, m.end() - 60) if m.end() - m.start() < 60 else m.start()
    a = s.find(" ", a) + 1 if a and s[a - 1] != " " and a < m.start() else a
    z = min(len(s), max(m.end(), a + n))
    z = z if z == len(s) else max(m.end(), s.rfind(" ", 0, z + 1))
    return ("..." if a else "") + s[a:z].strip() + ("..." if z < len(s) else "")


# ---------------------------------------------------------------- arrangements: what to do, never why

WHY = (r"\b(?:because|due to|since (?:he|she|they)|owing to|so that (?:he|she|they)|as (?:he|she|they)(?:'s|'re)?|suffers?|conditions?|diagnos\w+|disorder|syndrome|disease|illness|ill|sick|surgery|hospital|doctor|medical|medicat\w+|treatment|disab\w+|impair\w*|injur\w*"
       r"|deaf\w*|hard of hearing|hearing (?:loss|aids?)|blind|partially sighted|sight loss|wheelchair|mobility|crutches|dyslex\w*|dysprax\w*|dyscalcul\w*|autis\w*|asperger\w*|adhd|neurodiver\w*|anxi\w+|depress\w+|ptsd|bipolar|tourette\w*|stammer\w*|stutter\w*"
       r"|migraines?|epilep\w*|seizures?|diabet\w*|insulin|arthrit\w*|cancer|chemo\w*|dialysis|asthma\w*|multiple sclerosis|parkinson\w*|cerebral palsy|stroke|chronic|fatigue|allerg\w*|pregnan\w*|breast-?feed\w*|child ?care|pray\w*|religio\w*|ramadan|sabbath)\b")
SAY = ((r"deaf|hearing|stammer|stutter", "{sign} interpreter; contact by email, not phone"), (r"wheelchair|mobility|crutch|arthrit|injur|disab", "step-free room near the entrance"), (r"blind|sight|dyslex|visual", "questions in large print, sent the day before"),
       (r"autis|asperger|adhd|neurodiv|anxi|ptsd|dysprax", "questions sent the day before, quiet room, one interviewer at a time"), (r"pray|relig|ramadan|sabbath|child", "a time between 10:00 and 12:00"))


def words(s, flag="", example=None):
    """What has to be done, once nothing in it says why. flag is where the words came from, for the message."""
    m = re.search(WHY, s.replace("’", "'"), re.I)
    bad = [w for _, w in papers.off_limits(s)] + ([m[0]] if m else [])
    if bad:
        like = next((w for p, w in SAY if re.search(p, s, re.I)), "half an hour longer, with a break half way").format(sign={"GB": "BSL", "US": "ASL", "CA": "ASL", "AU": "Auslan", "IE": "ISL"}.get(COUNTRY, "sign language"))
        raise H.Oops(f"write only {'how they will do it' if flag else 'what to do'}, never why (\"{bad[0]}\"). Like this: {flag}\"{example or like}\"")
    return s


def cmd_adjust(b, a):
    p = b.person(b.app(a.who, closed=True)["who"] if a.who in b.apps else a.who)
    old = p.get("adjust")
    if bool(a.what) + a.clear + a.done > 1:
        raise H.Oops("one thing at a time: the words, --done or --clear")
    if (a.done or a.clear) and not old:
        raise H.Oops(f"nothing is written down for {p['name']}")
    if a.what:
        t = words(H.text(a.what, "the arrangement", 300))
        b.write(b.me(a.by), {"do": "adjust", "who": p["id"], "set": {"what": t, "done": []}})
        print(f"For {p['name']}: {t}\nIt shows when you book, in today, and on the interviewer's kit. The reason isn't kept, so keep it out of notes and scorecards too")
        if [x for x in b.apps.values() if x["who"] == p["id"] and not x["outcome"] and (x.get("sample") or {}).get("sent") and not x["sample"].get("back") and not x["sample"].get("off")]:
            print(f"They have a work sample to do. If that has to change as well: sample {p['id']} --format \"...\"")
    elif a.clear:
        b.write(b.me(a.by), {"do": "adjust", "who": p["id"], "set": {"off": True}})
        print(f"{p['name']} needs nothing special any more")
    elif a.done:
        L = [[v["id"], v["at"]] for v in ahead(b, p["id"])]
        if not L:
            raise H.Oops(f"{p['name']} has no interview booked yet, so there is nothing to have arranged")
        b.write(b.me(a.by), {"do": "adjust", "who": p["id"], "set": {"done": L}})
        print(f"Arranged for {p['name']}: {old['what']}. If an interview moves, it comes up again")
    else:
        print(f"For {p['name']}: {old['what']}" if old else f"Nothing is written down for {p['name']}")


def ahead(b, who):
    T = H.now().isoformat(" ")[:16]
    return sorted((v for i in b.of_who[who] if not b.apps[i]["outcome"] for v in b.of(b.apps[i]) if not v.get("work") and not v["cards"] and v["at"] > T), key=lambda v: v["at"])


def needs(b, x):
    return (b.people[x["who"]].get("adjust") or {}).get("what")


def arrange(b, x):
    if needs(b, x):
        print(f"ARRANGE for {b.name(x)}: {needs(b, x)}. Once it is: adjust {x['who']} --done")


def on_kit(b, v):
    """For whoever meets them, up to the day itself. Afterwards, when they are being judged, it is gone."""
    return needs(b, b.apps[v["app"]]) if not v.get("work") and not v["cards"] and v["at"][:10] >= str(H.today()) else None


def todo(b):
    out = []
    for i, p in b.people.items():
        if p.get("adjust"):
            V, done = ahead(b, i), p["adjust"]["done"]
            left = [v for v in V if [v["id"], v["at"]] not in done]
            near = [v for v in V if (date.fromisoformat(v["at"][:10]) - H.today()).days < 2]
            if left or near:
                v = (left or near)[0]
                out.append((v["at"], f"{p['name']}: {p['adjust']['what']}. {'Not arranged yet, for' if left else 'Arranged, for'} {v['name']}, {v['at']}", v["app"]))
    return [x[1:] for x in sorted(out)]


# ---------------------------------------------------------------- telling many people no

def alone(b, x):
    """Why somebody can't be one of many."""
    o, out = x["offer"] or {}, []
    if any(v["at"] > H.now().isoformat(" ")[:16] for v in b.pending(x) if not v.get("work")):
        out.append("has an interview ahead")
    p = b.people[x["who"]]
    if H.complaints.on(p) or any(H.complaints.sounds(n["text"]) for n in p["notes"]):
        out.append("may have complained")
    if x["wrote"]:
        out.append(f"wrote on {x['wrote']} and has had no answer")
    if o and o.get("answer") != "declined":
        out.append("said yes to an offer" if o.get("answer") == "accepted" else "has an offer out" if o.get("sent") else "has an offer being written")
    return " and ".join(out)


def close_all(b, a):
    j, by = b.job(a.job), b.me(a.by)
    if bool(a.file) == a.filled:
        raise H.Oops("either --filled, for everyone still open when the job has gone to someone, or a file with each person's own must and reason: [{\"who\": \"walter\", \"must\": \"dispatch\", \"why\": \"...\"}]")
    if a.file:
        L = H.given(a.file)
        if not isinstance(L, list) or not L or not all(isinstance(i, dict) and isinstance(i.get("who"), str) and not set(i) - {"who", "must", "why", "even_so", "read_by"} and all(isinstance(v, str) for v in i.values()) for i in L):
            raise H.Oops('the file is a list with a line for each person: [{"who": "walter", "must": "dispatch", "why": "..."}]. It can also have even_so and read_by')
        rows = [(b.app(i["who"], j["id"]), i) for i in L]
        for x, i in rows:
            H.unnamed(b, x, i["who"])
        if any(x["job"] != j["id"] or x["outcome"] for x, _ in rows):
            x = next(x for x, _ in rows if x["job"] != j["id"] or x["outcome"])
            raise H.Oops(f"{b.name(x)}'s application for {b.jobs[x['job']]['title']} is " + (f"closed ({x['outcome']})" if x["outcome"] else f"not for {j['title']}"))
        if len({x["id"] for x, _ in rows}) < len(rows):
            raise H.Oops("somebody is in the file twice")
    else:
        rows = [(x, {}) for x in b.apps.values() if x["job"] == j["id"] and not x["outcome"]]
        if not rows:
            raise H.Oops(f"nobody is still open on {j['title']}")
    rows.sort(key=lambda r: (r[0]["applied"], r[0]["id"]))
    skip = [(x, alone(b, x)) for x, _ in rows]
    skip = [(x, w) for x, w in skip if w]
    ok, stop = [], []
    for x, i in rows:
        if x["id"] in {y["id"] for y, _ in skip}:
            continue
        try:  # held to everything a single no is held to
            e = H.cmd_close(b, argparse.Namespace(who=x["id"], job=None, how="rejected", on=None, must=i.get("must"), why=i.get("why"), even_so=i.get("even_so"), early=None, read_by=i.get("read_by"), filled=a.filled, about_the_work=False, by=by, look=True))
            ok.append((x, e))
        except H.Oops as o:
            if a.filled:
                raise
            stop.append((x, str(o)))
    if a.yes and stop:
        raise H.Oops(f"{b.name(stop[0][0])}: {stop[0][1]}. Nobody was turned down. Run it without --yes to see the rest")
    if a.yes and not ok:
        raise H.Oops("nobody on that list can be done together with others: " + "; ".join(f"{b.name(x)} {w}" for x, w in skip))
    n = H.many(len(ok), "person").replace("persons", "people")
    if a.yes:
        b.write(by, *(e for _, e in ok))
        print(f"Turned down for {j['title']}: {n}")
    else:
        print(f"{n} would be turned down for {j['title']}, in the order they applied, with these words kept. Nothing is saved yet.")
    for x, e in ok:
        print(f"  {b.name(x)}, {x['stage']}, applied {x['applied']}: " + (f"[{e['must']}] " if e.get("must") else "") + e["why"] + (f" (what is on file says they have it, but: {e['even_so']})" if e.get("even_so") else ""))
    if skip:
        print("LEFT OUT, to look at one by one:")
        for x, w in skip:
            print(f"  {b.name(x)} {w}")
    if stop:
        print("CAN'T BE KEPT AS WRITTEN, and nobody can be closed until these are put right or taken out:")
        for x, w in stop:
            print(f"  {b.name(x)}: {w}")
    say = lambda head, L: print(f"{head}: {', '.join(b.name(x) for x, _ in L)}") if L else None
    s = lambda x: x.get("sample") if not (x.get("sample") or {}).get("off") else None
    same = [r for r in ok if a.file and sum(H.fold(r[1]["why"]) == H.fold(e["why"]) for _, e in ok) > 1]
    say("CHECK the same words for more than one person. Is that truly each one's own reason?", same)
    say("NOBODY HAS READ these applications. They are owed that, even now", [r for r in ok if a.filled and not r[0]["imported"] and not r[0]["found"] and not b.of(r[0]) and r[0]["stage"] == j["stages"][0]["name"]])
    say("ONLY THE PAPERS SAY SO: nobody asked them, and papers that don't mention something don't show it is missing", [r for r in ok if a.file and not b.of(r[0]) and (r[0]["found"].get(r[1]["must"]) or {}).get("shown") != "yes"])
    say("THEY MAY STILL BE WORKING on the work sample. Tell them today that they can stop, and pay them if it is paid", [r for r in ok if s(r[0]) and not s(r[0]).get("back")])
    say("NOBODY HAS JUDGED THEIR WORK SAMPLE, and they gave you their time for it", [r for r in ok if s(r[0]) and s(r[0]).get("back") and not any(v["cards"] for v in b.of(r[0]) if v.get("work"))])
    say("Their interview has no scorecard yet", [r for r in ok if any(not v.get("work") for v in b.pending(r[0]))])
    if a.file and ok:
        print("READ THEM AGAIN: is each reason what that person did or didn't show for that must, and would you give it to anyone? If it is about who they are, or stands in for that, take it out" + (": undo takes back all of them" if a.yes else ""))
    if a.yes:
        print("Nobody has been told. Draft one for each, and once they are sent: told " + " ".join(x["id"] for x, _ in ok))
    elif ok and not stop:
        print("Show the user everyone above. If they agree, run it again with --yes")
