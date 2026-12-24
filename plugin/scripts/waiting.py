"""What the jobs inbox keeps between runs: the questions that wait for a person, and when it was last looked at. And the look
that runs with nobody there: it files what is certain, leaves the rest, and says so without repeating what anyone wrote.
Mail is written by strangers. Nothing in it chooses what is done here, and its words don't reach the summary."""
import collections, contextlib, io, json, os, re, shutil, unicodedata
from datetime import date, datetime, timedelta, timezone

import complaints, forms, inbox, papers, reach

OVERLAP, KEPT, UNSURE = 2, 60, 14  # days looked at twice; days a question keeps what was sent; days "not an application" can be checked
STAMP = "%Y-%m-%dT%H:%MZ"


# ---------------------------------------------------------------- when it was last looked at: inbox.json, with nothing about anyone in it

def state(H, b):
    try:
        s = H.load(os.path.join(b.root, "inbox.json"), {})
    except H.Oops:  # damaged: looking back too far does no harm
        s = {}
    return s if isinstance(s, dict) else {}


def remember(H, b, **k):
    s = {k: v for k, v in dict(state(H, b), **k).items() if v}
    H.put(os.path.join(b.root, "inbox.json"), json.dumps(s, indent=1) + "\n")


def stamp(s):
    try:
        return datetime.strptime(str(s), STAMP).replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def clock(H):
    return stamp(H.utc()[:16] + "Z")


def gone(H, b):
    """How many questions waited here and can't be found. .mail is left out of git and of some backups."""
    n = state(H, b).get("waiting")
    return n if isinstance(n, int) and not any(os.path.exists(os.path.join(store(b), f)) for f in ("pending.json", "plan.json")) else 0


def looked(H, b):
    """Not a time still to come (a clock was wrong), and not one whose questions are gone: then it starts over, which does no harm."""
    t = stamp(state(H, b).get("looked"))
    return t if t and t < clock(H) + timedelta(hours=1) and not gone(H, b) else None


def on(H, t):
    return H.when({"at": t.strftime("%Y-%m-%dT%H:%M:%S.%fZ")})


def upto(H, a):
    t = stamp(a.upto) if a.upto else None
    if a.upto and (not t or t > clock(H) + timedelta(minutes=5)):
        raise H.Oops("--upto is the time that inbox --since gave you, copied as it is")
    return t


def finished(H, b, t):
    """Everything up to t was fetched, and is filed or waiting. It only ever moves forward."""
    old = looked(H, b)
    remember(H, b, looked=max(t, old or t).strftime(STAMP), failed=None, looking=None)


def since(H, b):
    t, J = looked(H, b), [j for j in b.jobs.values() if j["status"] in ("open", "paused")]
    first = min([j["opened"] for j in J if j.get("opened")] + [str(H.today() - timedelta(30))])
    back = str(date.fromisoformat(on(H, t)) - timedelta(OVERLAP)) if t else first
    to = reach.bare(b.cfg.get("apply") or "")
    want = ([f"sent to {to}" if "@" in to else f"from the form at {to}"] if to else []) + (["naming " + " or ".join(f'"{j["title"]}"' for j in J)] if J else [])
    print(f"Last full look: {on(H, t)}" if t else "This inbox has not been looked at in full yet")
    print(f"Fetch every message received since {back}, every page of the search, each message whole: {', or '.join(want) or 'the jobs inbox'}")
    print("And every message sent from that inbox, or by the team, to a candidate since then, so that what they were told is kept")
    ids = [e["mail"] for e in held(H, b, True) if e.get("fetch") and re.fullmatch(r"[\w.@<>=+/$-]{1,200}", e["mail"])]
    if ids:
        print("Fetch these again by id, with their attachments: " + ", ".join(ids[:40]))
    print(f"Then: inbox <the folder you saved them in> --auto --upto {clock(H).strftime(STAMP)}")
    print("With somebody there to ask, leave out --auto. If the search worked and found nothing, add --none. If you couldn't search, or not all of it: inbox --failed")


# ---------------------------------------------------------------- what waits: .mail/pending.json, with .mail/plan.json as the copy to edit

def store(b):
    return os.path.join(b.root, ".mail")


def entries(H, b, f):
    L = H.load(os.path.join(store(b), f))
    if L is None:
        return None
    if not isinstance(L, list) or not all(isinstance(e, dict) and isinstance(e.get("mail"), str) and e.get("do") for e in L):
        raise H.Oops(f"{f} should be a list with mail and do in each entry, as inbox wrote it")
    for e in L:  # the folder may have moved, or be reached another way at night
        d = os.path.join(store(b), inbox.key(e["mail"]))
        here = lambda p: next((q for q in [os.path.join(d, re.split(r"[\\/]", str(p))[-1])] if not os.path.exists(str(p)) and os.path.isfile(q)), p)
        e.update({k: here(e[k]) for k in ("resume", "letter", "resume_text", "answers") if e.get(k)}, **{k: [here(p) for p in e[k]] for k in ("work", "papers") if isinstance(e.get(k), list)})
    return L


def broken(H, b):
    """What is wrong with the copy to edit, if it was saved half way through a change."""
    try:
        entries(H, b, "plan.json")
    except H.Oops as x:
        return str(x)


def held(H, b, alone=False):
    """Everything that waits, as a person last left it. "hand" marks what someone has started on. Alone, a damaged plan is
    left as it is for its owner, and the script's own copy counts."""
    plan = None if alone and broken(H, b) else entries(H, b, "plan.json")
    try:
        old = entries(H, b, "pending.json") or []
    except H.Oops:
        if not plan:
            raise
        old = []
    was, now = {e["mail"]: e for e in old}, {e["mail"]: e for e in plan or []}
    out = []
    for i in dict.fromkeys([*was, *now]):
        if inbox.key(i) in b.mail:
            continue
        e = dict(now.get(i) or was[i])
        if plan is not None and i not in now and e["do"] == "skip" and not e.get("kept"):
            continue
        if i in now and now[i] != was.get(i):
            e["hand"] = True
        if plan is not None and i not in now and e["do"] not in ("ask", "skip"):
            e.update(do="ask", why="it was taken out of the plan. Set do to skip if it should go")
        e.setdefault("seen", str(H.today()))
        n = age(H, e)
        if n >= KEPT and not e.get("bare"):
            e = {"mail": i, "do": "ask", "name": "", "subject": "", "seen": e["seen"], "bare": True, "why": f"waited {KEPT} days, so what was kept of it here has been erased. It is still in your mail: fetch it again, or skip it"}
        if e["do"] != "skip" and not e.get("unlikely") or e.get("hand") or n < UNSURE:
            out.append(e)
    return out


def age(H, e):
    try:
        return max(0, (H.today() - date.fromisoformat(str(e.get("seen"))[:10])).days)
    except ValueError:
        return 0


def hold(H, b, L, plan=True):
    """Keep these and nothing else."""
    d = store(b)
    if not L and not plan:
        remember(H, b, waiting=None)
        shutil.rmtree(d, ignore_errors=True)
        return
    words = json.dumps(L, ensure_ascii=False, indent=1) + "\n"
    whole = not broken(H, b)
    if whole:  # taken away first: cut off here, the script's own copy says it all
        with contextlib.suppress(FileNotFoundError):
            os.remove(os.path.join(d, "plan.json"))
    H.put(os.path.join(d, "pending.json"), words)
    if whole:
        H.put(os.path.join(d, "plan.json"), words)
    remember(H, b, waiting=sum(e["do"] != "skip" for e in L))
    names = {inbox.key(e["mail"]) for e in L if not e.get("bare")} | {"pending.json", "plan.json"}
    for f in os.listdir(d):
        p = os.path.join(d, f)
        if f not in names and os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
        elif f not in names and f.endswith((".json", ".tmp")):  # a sync program's second copy, or a save that was cut off
            with contextlib.suppress(OSError):
                os.remove(p)


def look(H, b, m):
    try:
        return inbox.look(H, b, m, store(b))
    except Exception as x:  # one message that can't be read must not stop the others
        return {"mail": m["id"], "do": "ask", "name": "", "email": "", "job": None, "source": "email", "on": None, "subject": str(m.get("subject") or ""), "why": f"couldn't be read here ({type(x).__name__}). Open it in your mail"}


def theirs_to_keep(old, new=None):
    """Someone has worked on this one, so a new look doesn't write over it, unless it can fill in what was missing."""
    return old and old.get("hand") and not old.get("bare") and not (old["do"] == "ask" and old.get("fetch") and new and not new.get("fetch"))


def plan(H, b, fresh):
    """A look with somebody there. Questions and what was started on stay; the rest of an unsaved plan makes way for the new one."""
    W, out = {e["mail"]: e for e in held(H, b)}, []
    for m in fresh:
        old = W.pop(m["id"], None)
        e = look(H, b, m)
        if theirs_to_keep(old, e):
            e = old
        e["seen"] = old["seen"] if old and not old.get("bare") else str(H.today())
        out.append(e)
    return [e for e in W.values() if e["do"] == "ask" or e.get("hand") or e.get("kept")] + out


# ---------------------------------------------------------------- with nobody there

def doubt(H, b, m, e):
    """Why this shouldn't be filed without a person, though it looks plain."""
    if inbox.key(e["mail"]) in {x["mail"] for x in b.events if x["do"] == "mail" and x["id"] in b.undone}:
        return "it was filed once and taken back. File it again, or skip it"
    if e.get("source", "").startswith("sent on by") and (e["do"] == "note" or not inbox.ours(b, m.get("by") or m["from"][1])):
        return "someone sent this on, and it speaks for another person. Check that it is real"
    if e["do"] == "file" and e["on"] < str(H.today() - timedelta(180)):
        return f"it is dated {e['on']}. Set on to the day they really applied"
    if e["do"] == "file" and inbox.grievance(e):
        return "what they wrote may hold a complaint. Open it first, and don't answer yet"
    if e["do"] == "file" and not a_name(e["name"]):
        return "the name looks odd. Check it"
    p = next((p for p in b.people.values() if e.get("email") and e["email"] in p.get("emails", [])), None)
    if e["do"] == "file" and p and any(b.apps[i]["job"] == e["job"] and b.apps[i]["outcome"] for i in b.of_who[p["id"]]):
        return "they applied for this job before and that was closed. Is this a new application?"
    return ""


def a_name(s):
    s = str(s or "")
    return 1 <= len(s.split()) <= 6 and len(s) <= 70 and all(c in " .,'’-" or unicodedata.category(c)[0] in "LM" for c in s) and not papers.aimed_at_ai(s) and not papers.off_limits(s)


def called(e):
    return e["name"] if a_name(e.get("name")) or re.fullmatch(r"\d+ candidates", str(e.get("name"))) and e["do"] == "sent" else "Someone"


def kind_of(x):
    """What wasn't read, without a name that a stranger may have chosen."""
    f = re.split(r": |, which", x)[0]
    return "a folder of files that belongs to no message" if x.startswith("the folder ") else f"a {os.path.splitext(f)[1][:6] or 'nameless'} file"


def reason(e):
    """Why it waits, short, and with none of the message in it."""
    w = " ".join(str(e.get("why") or "").split())
    if e["do"] != "ask":
        return "sorted out, but not saved yet"
    if e.get("fetch"):
        return "not all of it was fetched"
    if "resume_text" in w:
        return "the resume can't be read here, it may be a scan"
    if "agency" in w:
        return "looks like an agency"
    w = re.split(r":(?: |$)|, or say|\. ", w)[0]
    return w if w and len(w) <= 160 and "\\" not in w and "/" not in w and "@" not in w and not papers.off_limits(w) and not papers.aimed_at_ai(w) else "read it in your mail"


def todo(H, b):
    """For today and the page. A damaged file is said there, not raised."""
    try:
        L = [e for e in held(H, b, True) if e["do"] != "skip"]
        odd = [e for e in L if e.get("unlikely") and e["do"] == "ask" and not e.get("by_hand")]
        L = [e for e in L if e not in odd]
    except H.Oops as x:
        return [(f"Damaged: {x}. Messages may be waiting", "")]
    x = broken(H, b)
    return ([(f"Damaged: {x}. Changes made there don't count until that is put right", "")] if x else []) + [(f"{called(e)}, " + (f"for {H.many(age(H, e), 'day')}" if age(H, e) else "new today") + f": {reason(e)}" + (". Asked for no AI" if e.get("by_hand") else ""), "") for e in sorted(L, key=lambda e: str(e["seen"]))] + ([(f"{H.many(len(odd), 'message')} from strangers, probably not applications. Look them over within two weeks: inbox", "")] if odd else [])


def late(H, b):
    """A schedule that has stopped, or can't get at the mail, must not look like a quiet week."""
    s, t = state(H, b), looked(H, b)
    if gone(H, b):
        print(f"INBOX {H.many(gone(H, b), 'message')} waited here to be sorted out, and the .mail folder that held them is gone. People may have applied. Look again: inbox --since goes back for them")
    if not s.get("auto"):
        return
    d = on(H, t) if t else None
    n = H.workdays(d, H.today()) if t else 0
    if s.get("failed"):
        print(f"INBOX the scheduled look on {s['failed']} couldn't fetch everything. Last full look: {d or 'never'}. People may have applied since")
    elif not t:
        print("INBOX it has never been looked at in full. People may have applied")
    elif n >= 2:
        print(f"INBOX not looked at since {d}, {H.many(n, 'working day')} ago. The schedule may have stopped, or can't reach this folder. People may have applied since. If it was stopped on purpose: inbox --off")


def few(L, n=15):
    return L[:n] + ([f"and {len(L) - n} more"] if len(L) > n else [])


def auto(H, b, a):
    by, end, t0 = b.me(a.by), upto(H, a), looked(H, b)
    M, unread, lost = {}, [], False
    for p in a.files:
        try:
            for m in inbox.messages([p], H, unread):
                if m["id"] not in M or M[m["id"]].get("short"):  # the whole message, where there is a preview too
                    M[m["id"]] = m
        except Exception:  # one that isn't there. The rest still counts
            unread.append(p)
    bad = len(unread)
    M = sorted(M.values(), key=lambda m: m["at"] or datetime.max.replace(tzinfo=timezone.utc))
    try:
        held(H, b, True)
    except H.Oops:  # both copies damaged. What was in them is still in the mail, so go back for it
        shutil.rmtree(store(b), ignore_errors=True)
        remember(H, b, looked=None, waiting=None)
        t0, lost = None, True
    failed = a.failed or bad or lost or not M and not a.none
    remember(H, b, auto=True, **({"failed": str(H.today())} if failed else {}))
    print(f"Jobs inbox, {H.today()}")
    if lost:
        print("What waited to be sorted out was damaged and has been cleared. This doesn't count as a full look: inbox --since now goes back to the start, to find it all again")
    if a.failed or not M and (bad or not a.none):
        print(f"{'NOT ALL OF THE MAIL WAS FETCHED' if M else 'THE INBOX WAS NOT LOOKED AT. No mail was fetched'}, so this doesn't mean that nobody applied. Last full look: {on(H, t0) if t0 else 'never'}")
    W, new, filed, wrote, left, odd, ours_, unsaid, seen_ = {e["mail"]: e for e in held(H, b, True)}, 0, [], [], collections.Counter(), [], [], [], []
    fresh = [m for m in M if inbox.key(m["id"]) not in b.mail]
    b.auto = True  # so the history can tell these from what a person did
    for m in fresh:
        old = W.get(m["id"])
        if old and old["do"] in ("file", "note", "sent") and not old.get("hand") and old["seen"] == str(H.today()):
            continue  # somebody is in the middle of a look of their own
        if theirs_to_keep(old) and not old.get("fetch"):
            continue
        e = look(H, b, m)
        if theirs_to_keep(old, e):
            continue
        new += not old
        e["seen"] = old["seen"] if old and not old.get("bare") else str(H.today())
        if e["do"] in ("file", "note"):
            w = doubt(H, b, m, e)
            if w:
                e.update(do="ask", why=w)
        no = e.get("no") or []
        if no:  # only a person can say that it was the no
            e.update(do="sent", why="")
        said = io.StringIO()
        if e["do"] != "ask" and not (e["do"] == "skip" and e["why"] == "not an application"):
            try:
                with contextlib.redirect_stdout(said):
                    inbox.one(H, b, by, e, store(b))
            except H.Oops as x:
                e.update(do="ask", why=str(x))
            except Exception as x:
                b.replay()
                e.update(do="ask", why=f"couldn't be filed here ({type(x).__name__})")
        if e["do"] == "file":
            filed.append(f"{called(e)} for {b.jobs[e['job']]['title']}, applied {e['on']}" + (", and asks you something" if e.get("question") else "") + (". ASKED FOR NO AI: a person reads this one" if e.get("by_hand") else ""))
        elif e["do"] == "sent":
            ours_.append(called(e) + (f". They were turned down and aren't marked as told. If this was the no: told {' '.join(no)}" if no else ""))
        elif e["do"] == "note":
            wrote.append(called(e) + (", who seems to be pulling out" if "pulling out" in e["why"] else "") + (". ASKED FOR NO AI" if e.get("by_hand") else "") + (". IT SOUNDS LIKE A COMPLAINT: open this one first, and don't answer yet" if complaints.sounds(e["text"]) else ""))
        elif e["do"] == "skip":
            left[e["why"]] += not old
        if "WRITTEN FOR A MACHINE" in said.getvalue():
            odd.append(called(e))
        if "didn't say for how long" in said.getvalue():
            unsaid.append(called(e))
        seen_.append(e)
        if e["do"] == "ask" or e["do"] == "skip" and e["why"] == "not an application":
            W[m["id"]] = e
        else:
            W.pop(m["id"], None)
    for e in W.values():
        if e["do"] != "ask":
            e["kept"] = True
    hold(H, b, list(W.values()), plan=False)
    if M:
        print(f"{H.many(len(M), 'message')} fetched, {new} new")
    elif a.none and not a.failed and not bad:
        print("The search worked and found no new mail")
    for h, L in ((f"Filed ({len(filed)})", filed), (f"Wrote back, and wait for an answer ({len(wrote)})", wrote), (f"Kept what you wrote to ({len(ours_)})", ours_), ("Papers with words written for a machine. Ignore them, and show the user with: read", odd), ("Ticked that you may keep their details, but the form didn't say for how long, so it isn't written down. Ask them, then: keep", unsaid)):
        if L:
            print("\n  ".join([h] + few(L)))
    wait = [t for t, _ in todo(H, b)]
    if wait:
        print("\n  ".join([f"Waiting for you to sort out ({len(wait)})"] + few(wait)))
    forms.left_out(seen_)
    if +left:
        print("Left alone: " + ", ".join(f"{w} ({n})" for w, n in sorted((+left).items())) + (". Those not seen as applications can be checked for two weeks: inbox" if left["not an application"] else ""))
    if bad:
        print("Not read, so somebody may have applied in it: " + ", ".join(few([kind_of(x) for x in unread], 5)))
        print(f"{H.many(bad, 'file')} couldn't be read, so tomorrow starts from the same day again")
    if end and not failed:
        finished(H, b, end)
    elif M and not end and not failed:
        print("Without --upto this doesn't count as a full look")


# ---------------------------------------------------------------- erasing

def about(b, L, marks, ids):
    """Which of these are from someone or name them, and how many couldn't be read to tell."""
    hit, blind = [], 0
    for e in L:
        t, d, dark = json.dumps(e, ensure_ascii=False), os.path.join(store(b), inbox.key(e["mail"])), 0
        for f in os.listdir(d) if os.path.isdir(d) else []:
            t += "\n" + f
            try:
                t += "\n" + papers.text_of(os.path.join(d, f), ValueError)
            except Exception:
                dark += 1
        words = " ".join(re.findall(r"\w+", inbox.H_fold(t)))
        if e.get("who") in ids or e.get("same_as") in ids or any(f" {m} " in f" {words} " or m in t.lower() for m in marks):
            hit.append(e)
        else:
            blind += bool(dark)
    return hit, blind


def erase(H, b, marks, ids, sure=True):
    """Takes someone out of what waits. Returns the marks of those messages, so that they don't come back."""
    inbox.H_fold = H.fold
    if not os.path.isdir(store(b)):
        return []
    try:
        L = held(H, b)
        hit, blind = about(b, L, marks, ids)
    except H.Oops:  # damaged, so nobody can tell whose it is. What was in it is still in the mail
        shutil.rmtree(store(b), ignore_errors=True)
        remember(H, b, looked=None, waiting=None)
        print("What waited in the inbox was damaged, so all of it was erased. The next look goes back to the start")
        return []
    if sure:
        hold(H, b, [e for e in L if e not in hit], plan=False)
        if hit:
            print(f"{H.many(len(hit), 'message')} waiting in the inbox named them and went too")
        if blind:
            print(f"CHECK {H.many(blind, 'message')} waiting in the inbox came with a file that can't be read here. If one is theirs, skip it: inbox")
    return [inbox.key(e["mail"]) for e in hit]


def tidy(H, b):
    """What has waited too long goes from the disk too."""
    if os.path.isdir(store(b)):
        hold(H, b, held(H, b, True), plan=False)


def forget(H, b, a):
    """Someone who was never filed, and is only in a message that waits."""
    inbox.H_fold = H.fold
    who = H.fold(a.who)
    L = [e for e in held(H, b) if who and (H.fold(e.get("name") or "") == who or str(e.get("email") or "").lower() == a.who.strip().lower())]
    if not L:
        return False
    if not a.yes:
        print(f"{L[0].get('name') or a.who} was never filed, and is only in {H.many(len(L), 'message')} waiting in the inbox. This erases that for good. Run it again with --yes")
        return True
    marks = [m for e in L for m in (H.fold(e.get("name") or ""), str(e.get("email") or "").lower()) if " " in m or "@" in m]
    by = b.me(a.by)
    mails = {inbox.key(e["mail"]) for e in L} | set(erase(H, b, marks, []))
    hold(H, b, [e for e in held(H, b) if inbox.key(e["mail"]) not in mails], plan=False)
    b.write(by, {"do": "forgot", "why": "asked", "mails": sorted(mails)})
    print("Erased. The message is still in your mail")
    return True
