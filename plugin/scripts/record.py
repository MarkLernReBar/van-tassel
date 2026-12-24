"""Parts of the record that need some care: days that can't be right, offers and their versions, the diary, musts that change
half way, counting by month and source, and "where were we?". hire.py puts itself in H."""
import argparse, collections
from datetime import date, datetime, timedelta

H = None


# ---------------------------------------------------------------- days

def past(s, what, since=None):
    """The day something happened: not still to come, and not before they applied."""
    d = str(H.day(s))
    if d > str(H.today()):
        raise H.Oops(f"{what} can't be in the future, {d}")
    if since and d < since:
        raise H.Oops(f"{what} can't be {d}: they applied on {since}. Is the year right?")
    return d


def far(d, days):
    """Something to say when a day is so far off that the year may be wrong."""
    n = (date.fromisoformat(str(d)[:10]) - H.today()).days
    if abs(n) > days:
        print(f"CHECK {str(d)[:10]} is {H.many(abs(n), 'day')} {'away' if n > 0 else 'ago'}. Is the year right?")


def ahead(b):
    """Whose computer had its clock wrong. One day off is only another time zone."""
    L = collections.defaultdict(list)
    for e in b.events:
        if e["id"] not in b.undone and e["do"] != "undo" and H.when(e) > str(H.today() + timedelta(1)):
            L[e["by"]].append(H.when(e))
    return [f"{H.many(len(D), 'change')} by {b.team.get(w, {}).get('name', w)} {'is' if len(D) == 1 else 'are'} dated {min(D)}{' and later' if len(set(D)) > 1 else ''}, which hasn't come yet. That computer's clock was wrong, so days counted from {'it' if len(D) == 1 else 'them'} are too" for w, D in L.items()]


# ---------------------------------------------------------------- offers

def is_new(old, s):
    """A change to something they have already been offered is another offer. Filling in what was left out isn't."""
    if not old:
        return False
    was, sent = old.get("answer"), old.get("sent")
    differs = lambda *K: any(k in s and old.get(k) is not None and s[k] != old[k] for k in K)
    return bool((sent or was) and differs("pay", "unit", "cur") or differs("sent", "answer") or was != "accepted" and sent and differs("start", "extra")
                or was == "declined" and ("sent" in s or differs("start", "extra", "reply_by")))


def carried(old, s):
    """What the new one takes over from the one before."""
    K = ["pay", "unit", "cur", "start", "extra"]
    if s.get("answer") and old.get("answer") and not {"pay", "sent"} & set(s):  # they changed their mind about the same offer
        K += ["sent", "reply_by"]
    elif old.get("answer") != "declined" and (old.get("reply_by") or "") >= str(H.today()):
        K += ["reply_by"]
    return {k: old[k] for k in K if k in old}


def coin(b, o, j):
    """The money an offer was made in, whatever the job's settings say since."""
    return o.get("cur") or H.place.cur(b, j)


def offer_line(b, o, j):
    return H.money({"min": o["pay"], "unit": o.get("unit") or "YEAR"}, coin(b, o, j)) + "".join(f", {t}" for t in (
        o.get("start") and f"starting {o['start']}", o.get("extra"), f"sent {o['sent']}" if o.get("sent") else "not marked as sent",
        o.get("reply_by") and not o.get("answer") and f"answer by {o['reply_by']}", o.get("asked") and f"they asked for: {o['asked']}", o.get("answer") and f"answer: {o['answer']}" + (f" {o['answered']}" if o.get("answered") else "")) if t)


def offer_said(b, s, j):
    return ", ".join(t for t in (s.get("pay") and H.money({"min": s["pay"], "unit": s.get("unit") or "YEAR"}, coin(b, s, j)), s.get("start") and f"starting {s['start']}", s.get("sent") and f"sent {s['sent']}",
                                 s.get("reply_by") and f"answer by {s['reply_by']}", s.get("asked") and f"they asked for {s['asked']}", s.get("answer"), s.get("extra")) if t)


def last_sent(x):
    """(was any offer sent, what they said to the last one)."""
    V = [o for o in x["offers"] + [x["offer"] or {}] if o.get("sent")]
    return bool(V), V[-1].get("answer") if V else None


# ---------------------------------------------------------------- the diary

def minutes(n):
    if not 5 <= n <= 480:
        raise H.Oops("an interview is 5 to 480 minutes")
    return n


def diary(b, v, again=False):
    """Refuses the same person twice at one time. Returns what to say about times that overlap or look wrong."""
    s, out = datetime.fromisoformat(v["at"]), []
    e = s + timedelta(minutes=v["minutes"])
    who, them = v["who"], b.apps[v["app"]]["who"]
    for w in b.ivs.values():
        x = b.apps[w["app"]]
        if w["id"] == v.get("id") or w.get("off") or w.get("work") or x["outcome"]:
            continue
        both = x["who"] == them and not (w["app"] == v["app"] and H.fold(w["name"]) == H.fold(v["name"]))  # two people can run one interview together
        if w["who"] != who and not both:
            continue
        n = b.team[who]["name"] if w["who"] == who else b.people[them]["name"]
        if w["at"] == v["at"]:
            raise H.Oops(f"{n} already has {w['name']} at {w['at']}")
        t = datetime.fromisoformat(w["at"])
        if t < e and s < t + timedelta(minutes=w["minutes"]):
            out.append(f"CHECK it overlaps: {n} has {w['name']} at {w['at']}, for {w['minutes']} minutes")
    if again:
        return out
    if s.weekday() > 4:
        out.append(f"CHECK {v['at'][:10]} is a {s.strftime('%A')}")
    if not 7 <= s.hour < 21:
        out.append(f"CHECK {v['at'][11:]} is an odd hour, in the team's time zone. Is that right?")
    return out


def due(b, x):
    """The planned interviews they should have had by the stage they are in."""
    j = b.jobs[x["job"]]
    st = [H.fold(s) for s in H.stage_names(j)]
    here = st.index(H.fold(x["stage"])) if H.fold(x["stage"]) in st else 0
    return [p for p in j["plan"] if H.fold(p.get("stage") or "") not in st or st.index(H.fold(p["stage"])) <= here]


def never(b, x):
    have = {H.fold(v["name"]) for v in b.of(x)}
    return [p["name"] for p in due(b, x) if H.fold(p["name"]) not in have]


def missing(b, x):
    """", but ..." when the scorecards that are in aren't the whole of it."""
    D, N = due(b, x), never(b, x)
    later = {k for p in b.jobs[x["job"]]["plan"] if p not in D for k in p["covers"]}
    tested = {k for v in b.of(x) for c in v["cards"][-1:] for k, r in c["ratings"].items() if r.get("score")}
    gaps = [m["key"] for m in b.jobs[x["job"]]["musts"] if m["key"] not in tested | later]
    L = ([f"{' and '.join(N)} {'was' if len(N) == 1 else 'were'} never booked"] if N else []) + ([f"nobody has tested {', '.join(gaps)}"] if gaps else [])
    return ", but " + ", and ".join(L) if L else ""


def skipped(b, x):
    for n in never(b, x):
        k = sum(1 for y in b.apps.values() if y["job"] == x["job"] and y is not x and any(H.fold(v["name"]) == H.fold(n) and v["cards"] for v in b.of(y)))
        print(f"CHECK they never had {n}, which " + (f"{H.many(k, 'other')} for this job had" if k else "is in the plan"))


def interview_said(b, e, v):
    s, who = e.get("set", {}), lambda i: b.team.get(i, {}).get("name", i)
    if v.get("work") or s.get("work"):
        return f"{who(s['who'])} asked to judge a work sample" if s.get("who") else "a judge taken off the work sample" if s.get("off") else "work sample"
    n = v.get("name") or s.get("name") or "interview"
    if s.get("off"):
        return f"{n} cancelled"
    if "name" in s:
        return f"{n} booked with {who(s.get('who'))}, {s.get('at')}"
    return f"{n} changed: " + ", ".join(t for t in (s.get("at"), s.get("who") and f"with {who(s['who'])}", s.get("minutes") and f"{s['minutes']} minutes", s.get("covers") and f"testing {', '.join(s['covers'])}") if t)


# ---------------------------------------------------------------- stages that went

def stranded(b):
    return {x["id"] for x in b.apps.values() if not x["outcome"] and x["stage"] not in H.stage_names(b.jobs[x["job"]])}


def back_to(b, x):
    """The stage to come back to: their last one, or the last they were in that still exists."""
    st = H.stage_names(b.jobs[x["job"]])
    return next((s for s in [x["stage"]] + [s for _, s in reversed(x["path"])] if s in st), st[0])


# ---------------------------------------------------------------- musts that change half way

def bar(m):
    return [m["what"], m.get("good") or ""]


def was(m, bars):
    """What a must said when something was found or scored, if that isn't what it says now."""
    o, n, same = bars.get(m["key"]), bar(m), lambda s: " ".join(s.lower().split()).rstrip(". ")
    if not o or [same(s) for s in o] == [same(s) for s in n]:
        return ""
    return o[0] if same(o[0]) != same(n[0]) else f"{o[0]} (good looks like: {o[1] or 'nothing said'})"


def need(b, x):
    """Musts nobody has looked for in papers that were read before, or only under earlier words."""
    p = b.people[x["who"]]
    if not x["found"] or x["outcome"] or p.get("by_hand") or not p["papers"]:
        return []
    return [m["key"] for m in b.jobs[x["job"]]["musts"] if x.get("later") or m["key"] not in x["found"] or was(m, x["bars"])]


def later(b, x):
    """What they sent after their papers were read, and nobody has read yet."""
    return ", ".join(x["later"]) if x["found"] and x.get("later") and not b.people[x["who"]].get("by_hand") else ""


def fair_must(b, x, key):
    """Stops a no that rests on a must nobody has held them to yet."""
    m = next(m for m in b.jobs[x["job"]]["musts"] if m["key"] == key)
    seen = [was(m, x["bars"])] if key in x["found"] else []
    seen += [was(m, v.get("bars", {})) for v in b.of(x) for c in v["cards"][-1:] if (c["ratings"].get(key) or {}).get("score")]
    way = f"Read them again (read {x['id']}, then found with only {key}), or say who has looked: --read-by"
    if later(b, x) and len(seen) == (key in x["found"]):  # no scorecard speaks to it
        raise H.Oops(f"{later(b, x)} came in after {b.name(x)}'s papers were read, and may speak to {key}. Read it first (read {x['id']}, then found), or say who has looked: --read-by")
    if x["found"] and not seen:
        raise H.Oops(f"nobody has looked at {b.name(x)} for {key}: it became a must after their papers were read. {way}")
    if seen and all(seen):
        raise H.Oops(f"what is on file about {key} is from when it said \"{seen[0]}\". It now says \"{m['what']}\". {way}, or say how they fall short of it as it is now: --even-so \"...\"")


def prune(b, s, old):
    """A plan can't go on testing a must that is gone."""
    keys, plan = {m["key"] for m in s["musts"]}, []
    for p in old["plan"]:
        c = [k for k in p["covers"] if k in keys]
        if not c:
            raise H.Oops(f"the interview {p['name']} only tests {', '.join(p['covers'])}, which would no longer be on the list. Send the changed plan along with the musts")
        plan.append(dict(p, covers=c))
    if plan != old["plan"]:
        s["plan"] = plan


def affected(b, j, before):
    """After the musts changed: who was read, scored or booked under the old ones."""
    old, now = {m["key"]: m for m in before}, {m["key"]: m for m in j["musts"]}
    L = [x for x in b.apps.values() if x["job"] == j["id"] and not x["outcome"]]
    names = lambda X: ", ".join(b.name(x) for x in X)
    again = f"What is left to look for in their papers comes up with: read --next {j['id']}"
    new, say = [k for k in now if k not in old], False
    if new:
        X = [x for x in L if x["found"]]
        Y = [x for x in L if not x["found"] and b.people[x["who"]].get("by_hand")]
        if X:
            print(f"READ BEFORE {', '.join(new)} WAS ON THE LIST: {names(X)}")
            say = any(need(b, x) for x in X)
        if Y:
            print(f"Asked for no AI, so a person has to look for {', '.join(new)}: {names(Y)}")
    for k, m in now.items():
        if k in old and was(m, {k: bar(old[k])}):
            X = [x for x in L if k in x["bars"] or any(k in v.get("bars", {}) for v in b.of(x))]
            if X:
                print(f"READ OR SCORED UNDER THE EARLIER WORDS FOR {k}: {names(X)}. What is on file is marked, and shouldn't decide anything until someone looks again")
                say = say or any(need(b, x) for x in X)
    if say:
        print(again)
    for x in L:
        for v in b.pending(x):
            gone = [k for k in v["covers"] if k not in now]
            if gone and not v.get("work"):
                left = [k for k in v["covers"] if k in now]
                print(f"BOOKED: {v['name']} with {b.team[v['who']]['name']} for {b.name(x)} no longer tests {', '.join(gone)}" + ("" if left else f", so it tests nothing. interview --id {v['id']} --covers ... or --cancel"))


# ---------------------------------------------------------------- the numbers

def in_stage(a, z, gaps):
    """Days from a to z, without the time the application was closed."""
    a, z = date.fromisoformat(a), date.fromisoformat(z)
    out = sum(max(0, (min(z, date.fromisoformat(q)) - max(a, date.fromisoformat(p))).days) for p, q in gaps)
    return max(0, (z - a).days - out)


def all_stages(b, jobs):
    """Every stage of these jobs, each after the one it follows, and whether the jobs share one list."""
    out, seen = [], []
    for j in jobs:
        at, st = 0, H.stage_names(b.jobs[j])
        seen += [st] if st not in seen else []
        for s in st:
            if s not in out:
                out.insert(at, s)
            at = out.index(s) + 1
    return out, len(seen) < 2


def happened(b, jobs, since):
    """What was done in that time, whenever they had applied."""
    X = [x for x in b.apps.values() if x["job"] in jobs]
    D = [x for x in X if x["outcome"] and not x["undated"] and x["closed"] >= since]
    n = collections.Counter(x["outcome"] for x in D)
    new, before = sum(x["applied"] >= since for x in X), sum(x["applied"] < since for x in D)
    if new or D:
        print(f"In that time: {new} applied, {n['rejected']} turned down, {n['withdrew']} withdrew, {n['hired']} hired" + (f". {before} of those {len(D)} had applied before it" if before else ""))
    return bool(new or D)


def by_month(b, jobs, since):
    M = collections.defaultdict(collections.Counter)
    for x in b.apps.values():
        if x["job"] in jobs:
            for d, w in ((x["applied"], "applied"), (x["closed"] if x["outcome"] and not x["undated"] else "", x["outcome"])):
                if d and d >= since:
                    M[d[:7]][w] += 1
    print("By month (applied, turned down, withdrew, hired):")
    for m in sorted(M):
        print(f"  {m}: " + ", ".join(str(M[m][w]) for w in ("applied", "rejected", "withdrew", "hired")))


def by_source(b, jobs, since):
    names, S, spelled = all_stages(b, jobs)[0], collections.defaultdict(collections.Counter), {}
    for x in b.apps.values():
        if x["job"] in jobs and x["applied"] >= since:
            s = x["source"] or "not recorded"
            c = S[spelled.setdefault(H.fold(s), s)]
            for n in {n for _, n in x["path"]}:
                c[n] += 1
            c["", "hired"] += x["outcome"] == "hired"
    print("By source, how many were in each stage at some time:")
    for s, c in S.items():
        print(f"  {s}: " + ", ".join(f"{n} {c[n]}" for n in names if c[n]) + (f", hired {c['', 'hired']}" if c["", "hired"] else ""))


# ---------------------------------------------------------------- where were we?

def recap(b, a):
    me, T, E = b.me(a.by), str(H.today()), [e for e in b.events if e["id"] not in b.undone and e["do"] != "undo"]
    mine = [n for n, e in enumerate(E) if e["by"] == me and not e.get("auto") and H.when(e) < T]
    if a.since:
        d = past(a.since, "that day")
        E = [e for e in E if H.when(e) >= d]
        print(f"Since {d}:")
    elif mine:
        e = E[mine[-1]]
        G = [x for x in E if x["id"] == e["id"] or x.get("with") and x.get("with") == e.get("with")]
        e = next((x for x in G if x["do"] not in ("person", "paper", "mail")), e)  # of what was saved together, what it was for
        E = E[mine[-1] + 1:]
        print(f"{b.team[me]['name']} last did something on {H.when(e)}: {H.say(b, e).split(': ', 1)[1]}. Since then:")
    else:
        d = str(H.today() - timedelta(14))
        E = [e for e in E if H.when(e) >= d]
        print(f"{b.team[me]['name']} has done nothing here before today. The last two weeks:")
    out = collections.OrderedDict((k, collections.OrderedDict()) for k in ("Applied", "Wrote to you", "Decided", "Offers", "Scorecards in", "Interviews", "Moved on", "You wrote or called", "Jobs"))
    count = collections.Counter()

    def put(k, i, words, e):
        out[k].pop(i, None)
        out[k][i] = words + (f" ({'you' if e['by'] == me else b.team.get(e['by'], {}).get('name', e['by'])})" if k not in ("Applied", "Wrote to you", "Scorecards in") else "")
    for e in E:
        k, x, v = e["do"], b.apps.get(e.get("app")), b.ivs.get(e.get("iv"))
        x = x or v and b.apps.get(v["app"])
        n, i = (f"{b.name(x)}, {b.jobs[x['job']]['title']}", x["id"]) if x else ("", None)
        if k == "apply" and x:
            if e.get("imported"):
                count["brought over"] += 1
            else:
                put("Applied", i, n, e)
        elif k in ("close", "reopen", "told") and x:
            put("Decided", i, f"{n}: " + ({"rejected": "turned down" + (f" over {x['must']}" if x.get("must") else "") + (", and told" if x["told"] else ", not told yet"), "withdrew": "withdrew", "hired": "hired"}[x["outcome"]] if x["outcome"] else f"open again, in {x['stage']}"), e)
        elif k == "offer" and x and x["offer"]:
            put("Offers", i, f"{n}: {offer_line(b, x['offer'], b.jobs[x['job']])}", e)
        elif k == "stage" and x and not x["outcome"]:
            put("Moved on", i, f"{n}: now in {x['stage']}", e)
        elif k == "card" and v:  # who has written, never what
            put("Scorecards in", v["id"], f"{b.team.get(v['who'], {}).get('name', v['who'])} on {H.sample.label(b, v)}", e)
        elif k == "interview" and v and x and not v.get("work"):
            put("Interviews", v["id"], f"{n}: {v['name']} with {b.team.get(v['who'], {}).get('name', v['who'])}, " + ("cancelled" if v.get("off") else v["at"]), e)
        elif k == "sample" and x and H.sample.on(x) and ("task" in e["set"] or "back" in e["set"]):
            count["work sent" if "task" in e["set"] else "work back"] += 1
        elif k == "note" and e.get("who") in b.people:
            p = b.people[e["who"]]["name"]
            if e["kind"] == "received":
                put("Wrote to you", e["id"], f"{p}, {e.get('on') or H.when(e)}: \"{H.short(e['text'])}\"", e)
            elif e["kind"] in ("sent", "call"):
                put("You wrote or called", e["who"], p, e)
            else:
                count["notes"] += 1
        elif k == "job" and e["job"] in b.jobs:
            put("Jobs", e["job"], f"{b.jobs[e['job']]['title']}, {b.jobs[e['job']]['status']}", e)
        elif k in ("found", "forgot", "same"):
            count[{"found": "read for the musts", "forgot": "erased", "same": "joined with another record"}[k]] += 1
    for k, L in out.items():
        if L:
            print(f"{k} ({len(L)})")
            for t in list(L.values())[-8:]:
                print(f"  {t}")
            if len(L) > 8:
                print(f"  and {len(L) - 8} before those")
    if count:
        print("Also: " + ", ".join(H.many(n, "work sample") + (" sent" if k == "work sent" else " came back") if k.startswith("work ") else f"{n} {'note' if k == 'notes' and n == 1 else k}" for k, n in count.items()))
    if not count and not any(out.values()):
        print("  nothing new")
    print("\nWaiting now:")
    H.cmd_today(b, argparse.Namespace(most=8))
