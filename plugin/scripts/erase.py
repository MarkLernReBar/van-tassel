"""Erasing people, and keeping them erased: their lines, papers and waiting mail, the page drawn before, and what other files and
other people's notes still say. Old copies of a log come back on shared drives, so the random ids of erased lines are kept and
skipped. For old exports a scrambled mark of the address is kept, which only somebody who already has the address can check.
H is hire.py, handed in."""
import collections, hashlib, json, os, re, shutil, uuid, zipfile

import complaints, papers

BIG = 60 * 1024 * 1024
# names that are also words, so they only count with a capital
WORDS = set("""will mark may grace rose hope art bill rob sue pat dean chase grant young long rich price baker cook summer dawn faith joy ray jack drew miles case page day west north
son love king knight hunter mason miller carter cooper fisher porter taylor turner walker ward wood woods field fields hill lake stone marsh brook brooks bush rice berry good best strong wise
sharp short small little brown green white black gray grey blue silver gold frank gene guy jean june april august angel christian earnest ernest major noble bishop pope abbot cash penny crystal
amber ruby olive ivy lily violet daisy iris holly robin max min norm sky star story skill sage lane street park parks church temple bell ball banks bond book booth box bridge cole cross
data key law more most mills moon moss nice paige pearl post power powers reed reid savage sales sands self shields shore singer star steel stern strange swift tiller trainer vale vine wall
waters wells wheeler winter winters worth yard and the van von del der den los las bin""".split())
STARTS = set("will may mark grant case page good best long more most just data key law no the and still".split())  # and these not where a sentence starts
PLAIN = {"id", "at", "by", "do", "who", "app", "iv", "job", "event", "with", "of", "day", "mail", "paper", "kind", "on", "must", "covers", "lead", "papers", "status", "since", "told", "shown", "call", "unit", "as", "key"}


# ---------------------------------------------------------------- reading the logs

def without(b, ev):
    """The changes in order, but for those that were erased. b.back is what an old copy of a file brought back, b.bare the
    lines whose covered names an old copy shows again."""
    gone, hid = set(), set()
    for *_, e in ev:
        if e["do"] == "forgot":
            for k, s in (("ids", gone), ("covered", hid)):
                s.update(i for i in (e.get(k) if isinstance(e.get(k), list) else []) if isinstance(i, str))
    done = {e["id"] for *_, e in ev if e.get("covered") is True}
    b.back, b.bare, out = [], [], []
    for _, f, _, e in ev:
        if e["id"] in gone or e["id"] in done and e.get("covered") is not True:
            b.back.append((f, e))
            continue
        if e["id"] in hid and e["id"] not in done:
            b.bare.append((f, e))
        out.append(e)
    return out


def strays(b):
    """Folders of papers that belong to nobody, once somebody has been erased."""
    d = os.path.join(b.root, "papers")
    return sorted(f for f in os.listdir(d) if os.path.isdir(os.path.join(d, f)) and f not in b.taken()) if b.gone and os.path.isdir(d) else []


def check(b):
    if b.back:
        print(f"CHECK an old copy of {', '.join(sorted({'log/' + f for f, _ in b.back}))} has come back, with someone in it who was erased. They aren't shown, but the file holds them. Take them out: forget --clean")
    if b.bare:
        print(f"CHECK an old copy of {', '.join(sorted({'log/' + f for f, _ in b.bare}))} shows a name again that was covered. Cover it again: forget --words \"the name\"")
    mine = {e.get("who") for _, e in b.back}
    left = [f for f in strays(b) if f not in mine]
    if left:
        print(f"CHECK nobody on file has these papers: {', '.join('papers/' + f for f in left)}. If they were erased, delete the folder. If a colleague has just added them, wait for their changes to arrive")


def scrub(H, b, drop, tail=()):
    """Rewrites every log without the lines that drop() names. A cut-off last line stays, unless it holds one of tail."""
    d = os.path.join(b.root, "log")
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not f.endswith(".jsonl"):
            continue
        with open(os.path.join(d, f), "rb") as h:
            raw = h.read()
        cut = b.cut.get(f)
        end = raw[cut:].rstrip(b"\0").decode("utf-8", "replace") if cut is not None else ""
        L = [l.lstrip("\ufeff") for l in (raw if cut is None else raw[:cut]).decode("utf-8", "replace").split("\n") if l.strip("\ufeff \r\t\0")]
        keep = [l for l in L if not drop(json.loads(l))]
        bad = bool(end) and any(t and t in end for t in tail)
        if len(keep) < len(L) or bad:
            if len(keep) < len(L):
                keep = [json.dumps({k: v for k, v in json.loads(l).items() if k != "of"}, ensure_ascii=False) if '"of": ' in l else l for l in keep]
            H.put(os.path.join(d, f), "".join(k + "\n" for k in keep) + ("" if bad else end))
    if tail:
        try:
            os.remove(os.path.join(d, "unfinished.txt"))
        except OSError:
            pass


# ---------------------------------------------------------------- the mark for old exports

def mark(salt, s):
    return hashlib.sha256(f"{salt} {s}".encode("utf-8", "replace")).hexdigest()[:20]


def was_here(b, emails, name):
    """Was somebody with this address erased? By name only where a row has no address."""
    want = [m.lower() for m in emails] or ["name " + squash(name)]
    return any(mark(e["salt"], w) in e["marks"] for e in b.events if e["do"] == "forgot" and e.get("salt") and isinstance(e.get("marks"), list) for w in want)


def squash(s):
    return " ".join(re.findall(r"\w+", papers.bare(str(s)).lower()))


# ---------------------------------------------------------------- where a name still stands

def told(x):
    """Every piece of free text in a change."""
    if isinstance(x, str):
        yield x
    elif isinstance(x, list):
        for y in x:
            yield from told(y)
    elif isinstance(x, dict):
        for k, y in x.items():
            if k not in PLAIN or isinstance(y, (dict, list)) and k not in ("covers", "papers", "covered"):
                yield from told(y)


def said(part, t):
    """Is this part of a name in t, as a name?"""
    for m in re.finditer(rf"(?<![^\W_]){re.escape(part)}(?![^\W\d_])", t, re.I):
        if part.lower() not in WORDS or m[0][0].isupper() and (part.lower() not in STARTS or re.search(r"[^\s.!?:\"“(-][\s\"“(]*$", t[:m.start()])):
            return True
    return False


def parts(names):
    return list(dict.fromkeys(w for n in names for w in re.findall(r"[^\W\d_]+", papers.bare(n)) if len(w) > 2))


def about(b, e):
    p = b.people.get(complaints.about(b, e))
    return p["name"] if p else ""


def place(H, b, e):
    n, w = about(b, e), {"note": "a note", "card": "a scorecard", "close": "the reason for closing", "found": "what was found in the papers", "job": "the job's words", "offer": "the offer", "complaint": "the complaint"}.get(e["do"], "a change")
    n = n or b.jobs.get(e.get("job"), {}).get("title") or ""
    if e["do"] == "card" and b.ivs.get(e.get("iv"), {}).get("work"):
        n = H.sample.label(b, b.ivs[e["iv"]])
    return f"{n or 'someone no longer listed'}: {w} by {b.team.get(e['by'], {}).get('name', e['by'])}, {H.when(e)}" + (", undone" if e["id"] in b.undone else "") + f" ({e['id']})"


def reach(m, t):
    """An address, or the end of a phone number however it is spaced, as it stands in t. None if it isn't there."""
    if not m.isdigit():
        return m if m in t.lower() else None
    x = re.search(r"(?<!\d)[+(]{0,2}(?:\d{1,4}[\s()./-]{0,3}){0,2}" + r"[\s()./-]{0,3}".join(m) + r"(?!\d)", t)
    return x and x[0]


def mentions(H, b, names, emails):
    """[(change, the name as it stands there)] in everything that is left, undone changes too."""
    team = {w.lower() for w in parts(t["name"] for t in b.team.values())}
    P = [w for w in parts(names) if w.lower() not in team]
    whole = [w for w in map(squash, names) if " " in w or w and not w.isascii()]
    out = []
    for e in b.events:
        if e["do"] in ("person", "forgot", "undo", "mail"):
            continue
        own = {w.lower() for w in parts([about(b, e)])}
        for t in map(papers.bare, told(e)):
            hit = next((w for w in whole if f" {w} " in f" {squash(t)} "), None) or next((x for x in (reach(m, t) for m in emails) if x), None) or next((w for w in P if w.lower() not in own and said(w, t)), None)
            if hit:
                out.append((e, hit))
                break
    return out


def report(H, b, names, emails):
    L = mentions(H, b, names, emails)
    for e, w in L[:20]:
        print(f"CHECK \"{w}\" is still mentioned in what is kept on {place(H, b, e)}")
    if L:
        print((f"and {len(L) - 20} more\n" if len(L) > 20 else "") + f"If that is them, cover the name there: forget --words \"{L[0][1]}\". Undoing a note doesn't take its words out")


def read(p):
    """The words in a file, as far as they can be read here. Never fails."""
    try:
        if os.path.getsize(p) > BIG:
            return ""
        with open(p, "rb") as f:
            raw = f.read()
        if raw[:4] == b"PK\x03\x04":
            with zipfile.ZipFile(p) as z:
                if sum(i.file_size for i in z.infolist()) > BIG:
                    return ""
                t = " ".join(z.read(n).decode("utf-8", "replace") for n in z.namelist() if n.endswith((".xml", ".txt", ".csv", ".json")))
            return re.sub(r"<[^>]+>", " ", t)
        if raw[:5] == b"%PDF-":
            return ""
        t = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "replace")
        return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), t)
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError):
        return ""


def files(H, b, names, emails, ivs=()):
    """Draws the hiring page again, removes what live out wrote about them, and names the other files that still say who."""
    import live, page
    kits, left, root = {live.kit_id(i) + ".json" for i in ivs}, [], os.path.abspath(b.root)
    whole = [w for w in map(squash, names) if w]
    for d, D, F in os.walk(root):
        if d == root:
            D[:] = [x for x in D if x not in ("log", ".git", ".mail")]
            F = [f for f in F if f not in ("hiring.json", ".lock", "inbox.json")]
        for f in sorted(F):
            p = os.path.join(d, f)
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            if f in kits:
                os.remove(p)
                print(f"Deleted {rel}, written for the scorecard page")
                continue
            t = read(p)
            if f.lower().endswith((".html", ".htm")) and "<title>Hiring at " in t and "const D=" in t:
                page.write(H, b, p)
                print(f"Drew {rel} again without them")
                continue
            s = f" {squash(t)} {squash(f)} "
            if any(f" {w} " in s for w in whole) or any(reach(m, t) for m in emails):
                left.append(rel)
    if left:
        print(f"CHECK these files in the folder still name them: {', '.join(left[:20])}{f' and {len(left) - 20} more' if len(left) > 20 else ''}. Delete them, or take the name out")
    if os.path.exists(os.path.join(root, ".git")):
        print("CHECK this folder keeps its old versions in git, and they are still in those")


# ---------------------------------------------------------------- the command

CHECKED = r"\b(?:checked|cleared|agreed|confirmed)(?: (?:it|this|that))? with (?:our|my) (?:employment )?(?:lawyer|attorney|solicitor)\b"  # what they were told to do is no sign of trouble


def forget(H, b, a):
    if sum(map(bool, (a.who, a.expired, a.clean, a.words))) > 1:
        raise H.Oops("one at a time: a name, --expired, --clean or --words")
    if a.clean:
        return clean(H, b, a)
    if a.words:
        return cover(H, b, a)
    import waiting
    if a.expired:
        if a.yes:
            waiting.tidy(H, b)
        who = [i for i, _ in H.expired(b)]
        held = [p["name"] for p in b.people.values() if complaints.on(p)]
        if held:
            print(f"Not touched, because of a complaint: {', '.join(held)}")
        if not who:
            print("Nobody is past the date")
            return
    elif a.who:
        if a.why and re.search(complaints.WHY, re.sub(CHECKED, "", a.why, flags=re.I), re.I) and not b.agreed:
            raise H.Oops("a complaint, or a lawyer, is a reason to keep everything, not to erase it. Erasing now can be unlawful. Keep what they said: note <name> \"...\" --kind complaint. "
                         "If whoever advises you has agreed that this can go, say so: --agreed \"who agreed, and when\"")
        try:
            p = b.person(a.who)
        except H.Oops:  # filed by mistake and undone: gone from every list, but still in the log
            old = {e["who"]: e["set"] for e in b.events if e["do"] == "person" and e["who"] not in b.taken() and e["set"].get("name")}
            p = next((dict(s, id=i) for i, s in old.items() if a.who == i or H.fold(a.who) == H.fold(s["name"]) or a.who.lower() in s.get("emails", [])), None)
            if not p:
                if waiting.forget(H, b, a):
                    if a.yes:
                        files(H, b, [a.who] if "@" not in a.who else [], [a.who.lower()] if "@" in a.who else [])
                    return
                raise
            b.people[p["id"]] = p
        who = [p["id"]]
        if complaints.on(p) and not b.agreed:
            complaints.stop(H, b, p, "erased")
        if p["id"] not in {i for i, _ in H.expired(b)} and not a.why and any(x["who"] == p["id"] for x in b.apps.values()):
            raise H.Oops(f"{p['name']} isn't past the {b.cfg['keep_months']} months you keep applications{', or the date they agreed to' if (p.get('keep') or {}).get('yes') else ''}. {H.place.keeping(H.place.of(b.jobs[next(x['job'] for x in reversed(list(b.apps.values())) if x['who'] == p['id'])]))}. "
                         "If this has to go now, because they asked and you have checked, say so: --why \"...\"")
    else:
        raise H.Oops("who? A name, or --expired")
    names = [b.people[w]["name"] for w in who]
    if not a.yes:
        print(f"This erases {H.many(len(who), 'person')} for good, papers and history: {', '.join(names)}. There is no undo. Run it again with --yes".replace("persons", "people"))
        return
    by, W = b.me(a.by), set(who) | {i for i in b.joined if b.now_is(i) in who}
    E = [e for e in b.events if e["do"] == "person" and e["who"] in W]  # a name or address put right later was theirs too
    was = list(dict.fromkeys(names + [e["set"]["name"] for e in E if e["set"].get("name")]))
    emails = {m for w in who for m in b.people[w].get("emails", [])} | {m for e in E for m in e["set"].get("emails") or []}
    marks = [H.fold(n) for n in was if " " in H.fold(n)] + sorted(emails)
    apps = {x["id"] for x in b.apps.values() if x["who"] in W} | {e["app"] for e in b.events if e["do"] == "apply" and e["who"] in W}
    ivs = {v["id"] for v in b.ivs.values() if v["app"] in apps} | {e["iv"] for e in b.events if e["do"] == "interview" and e["app"] in apps}
    hit = {e["id"] for e in b.events if e.get("who") in W or e["do"] == "same" and e["other"] in W or e.get("app") in apps or e.get("iv") in ivs}
    hit |= {e["id"] for e in b.events if e["do"] == "undo" and e["event"] in hit}
    done = any(e["do"] == "apply" and e["id"] not in b.undone for e in b.events if e["id"] in hit)
    kind = "expired" if a.expired else "mistake" if not done or re.search(r"mistake|duplicate|twice|wrong|\btest", a.why or "", re.I) else "asked"
    scrub(H, b, lambda e: e["id"] in hit or e.get("event") in hit, [*W, *was, *emails])
    for w in W:
        shutil.rmtree(os.path.join(b.root, "papers", w), ignore_errors=True)
    also = waiting.erase(H, b, marks, W)
    mails = sorted({e["mail"] for e in b.events if e["do"] == "mail" and e.get("who") in W} | set(also))
    b.replay()
    line = {"do": "forgot", "why": kind, "ids": sorted(hit), **({"mails": mails} if mails else {}), **({"agreed": True} if b.agreed else {})}
    if kind != "mistake" and not a.no_mark:
        line["salt"] = uuid.uuid4().hex
        line["marks"] = sorted({mark(line["salt"], x) for x in [*emails] + ["name " + squash(n) for n in was]})
    b.write(by, line, *({"do": "forgot", "why": kind} for _ in who[1:]))
    left = [w for w in W if os.path.exists(os.path.join(b.root, "papers", w))]
    if left:
        raise H.Oops(f"the history is gone, but papers/{left[0]} couldn't be deleted. Delete that folder by hand")
    print(f"Erased {', '.join(names)}")
    emails |= {d for e in E for d in H.whois.digits(e["set"].get("phone")) if len(d) > 6}
    report(H, b, was, emails)
    files(H, b, was, emails, ivs)
    if "marks" in line:
        print("What is kept: that someone was erased today, and a scrambled mark of their name and address, so that importing an old export asks first. It shows nobody who they were, but someone who has both this folder and their address could check it. Tell them so if they asked to be erased")
    print("Any page already shared, any export, backup or copy outside this folder still holds them, and so does your inbox")


def clean(H, b, a):
    """An old copy of a log came back: out go the lines that were erased, and what else it says about the same people."""
    if not b.back:
        print("No erased person has come back")
        return
    by = b.me(a.by)
    E = [e for _, e in b.back]
    W = {e["who"] for e in E if e.get("who")} - set(b.taken())
    apps, ivs = {e["app"] for e in E if e.get("app")} - set(b.apps), {e["iv"] for e in E if e.get("iv")} - set(b.ivs)
    ids, more = {e["id"] for e in E}, {e["id"] for e in b.lost if e.get("who") in W or e.get("app") in apps or e.get("iv") in ivs}
    S = [e["set"] for e in E if e["do"] == "person" and e["who"] in W]
    names, emails = list(dict.fromkeys(s["name"] for s in S if s.get("name"))), {m for s in S for m in s.get("emails") or []}
    old = {e["id"] for e in b.events if e.get("covered") is True}
    scrub(H, b, lambda e: e["id"] in more or e["id"] in ids and not (e["id"] in old and e.get("covered") is True), [*W, *names, *emails])
    for w in W:
        if re.fullmatch(r"[\w-]+", w):
            shutil.rmtree(os.path.join(b.root, "papers", w), ignore_errors=True)
    b.replay()
    if more:
        b.write(by, {"do": "forgot", "why": "came back", "covered": [], "ids": sorted(more)})
    print(f"Taken out again: {H.many(len(ids | more), 'line')}" + (f", and any papers that came back with them" if W else ""))
    emails |= {d for s in S for d in H.whois.digits(s.get("phone")) if len(d) > 6}
    report(H, b, names, emails)
    files(H, b, names, emails, ivs)
    print("If it comes back once more, somebody's computer still puts its old copy there: have them open the folder and let it sync")


def cover(H, b, a):
    """Puts [erased] in place of a name in the words that are kept, and leaves the rest of them."""
    w = papers.bare(H.text(a.words, "the name", 200))
    if len(re.findall(r"\w", w)) < 2:
        raise H.Oops("give the name as it stands there, two letters or more")
    P = re.compile(rf"(?<![^\W_]){re.escape(w)}(?![^\W\d_])", re.I)
    L = [e for e in b.events if e["do"] not in ("person", "forgot", "undo", "mail") and any(P.search(papers.bare(t)) for t in told(e)) and (not a.only or e["id"] in a.only)]
    if not L:
        raise H.Oops(f"nothing kept says \"{a.words}\"" + (" there" if a.only else ""))
    for e in L:
        p = b.people.get(complaints.about(b, e))
        if p and complaints.on(p) and not b.agreed:
            complaints.stop(H, b, p)
    same = [x["name"] for x in [*b.people.values(), *b.team.values()] if P.search(papers.bare(x["name"]))]
    if same:
        print(f"CHECK there is also {', '.join(dict.fromkeys(same))}. Cover only what isn't about them: --only <id>, once for each")
    for e in L:
        print(f"  {place(H, b, e)}")
    if not a.yes:
        print(f"This puts [erased] in place of \"{a.words}\" in {H.many(len(L), 'place')}, for good. Run it again with --yes")
        return

    def swap(t):
        s, at, out = papers.bare(t), 0, ""
        if len(s) != len(t):
            return P.sub("[erased]", s)
        for m in P.finditer(s):
            out, at = out + t[at:m.start()] + "[erased]", m.end()
        return out + t[at:]

    def walk(x):
        return swap(x) if isinstance(x, str) else [walk(y) for y in x] if isinstance(x, list) else {k: y if k in PLAIN and not isinstance(y, (dict, list)) or k in ("covers", "papers") else walk(y) for k, y in x.items()} if isinstance(x, dict) else x
    by, new = b.me(a.by), {e["id"]: dict(walk(e), covered=True) for e in L}
    d = os.path.join(b.root, "log")
    for f in sorted(os.listdir(d)):
        if f.endswith(".jsonl"):
            with open(os.path.join(d, f), "rb") as h:
                raw = h.read()
            out = b"\n".join(swapped(l, new) for l in raw.split(b"\n"))
            if out != raw:
                H.put(os.path.join(d, f), out.decode("utf-8", "replace"))
    b.replay()
    b.write(by, {"do": "forgot", "why": "a name covered", "covered": sorted(new)})
    print("Covered")
    files(H, b, [], [])


def swapped(l, new):
    try:
        e = json.loads(l.decode("utf-8-sig"))
        return json.dumps(new[e["id"]], ensure_ascii=False).encode("utf-8", "replace") if e["id"] in new else l
    except (ValueError, KeyError, TypeError):
        return l
