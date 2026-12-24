"""The scorecard page: what goes out to it, and what comes back. It writes and reads files; Claude carries them.

On the page: meta/team (names, and the remarks to stop), kits/<k...> (one interview: what to test and ask) and
cards/<viewer id> (what one viewer wrote, which other interviewers can't read). Everyone let in can read every kit: rules go by viewer
id, and nobody's is known before they open the page."""
import hashlib, json, os, re
from datetime import datetime, timezone

RULES = [{"path": "", "read": "interact", "write": "admin"}, {"path": "cards", "read": "admin", "write": "owner"}, {"path": "cards/{self}", "read": "interact", "write": "interact"}]


def kit_id(iv):
    return "k" + hashlib.sha1(iv.encode()).hexdigest()[:14]


def rows(p, H):
    """[(document id, version, data)] from a saved db_list answer: JSON, or one document per line with other lines around them."""
    try:
        with open(p, encoding="utf-8-sig") as f:
            t = f.read()
    except OSError:
        raise H.Oops(f"can't open {p}")
    out = {}

    def take(x):
        if isinstance(x, list):
            for y in x:
                take(y)
        elif isinstance(x, dict):
            i = x.get("id") or str(x.get("path") or "").split("/")[-1]
            if i and isinstance(x.get("data"), dict):
                out[str(i).split("/")[-1]] = (x.get("version"), x["data"])
            else:
                for k in ("docs", "documents", "items", "rows"):
                    take(x.get(k))
                if isinstance(x.get("text"), str):
                    lines(x["text"])

    def lines(t):
        for l in t.splitlines():
            l = l.strip()
            if l[:1] in "[{" and l:
                try:
                    take(json.loads(l))
                except ValueError:
                    pass
    try:
        take(json.loads(t))
    except ValueError:
        lines(t)
    m = re.search(r'"count"\s*:\s*(\d+)', t)
    if m and int(m[1]) > len(out) or not out and not re.search(r'"count"\s*:\s*0\b', t) and t.strip() not in ("[]", ""):
        raise H.Oops(f"{p} doesn't look like a whole db_list answer. Save it again with as_file, and get every page of it")
    if re.search(r'"nextCursor"\s*:\s*"[^"]', t):
        raise H.Oops(f"{p} is only the first page. List again with a larger limit")
    return out


def wanted(H, b):
    import papers, place, sample
    out = {}
    for v in b.ivs.values():
        x = b.apps.get(v["app"])
        if v.get("off") or not x or x["outcome"]:
            continue
        j = b.jobs[x["job"]]
        plan = next((q for q in j["plan"] if H.fold(q["name"]) == H.fold(v["name"])), {})
        k = {"who": v["who"], "name": b.name(x), "job": j["title"], "iv": v["name"], "at": v["at"], "minutes": v["minutes"], "in": bool(v["cards"]), "musts": []}
        if H.ZONE:
            k["utc"] = datetime.fromisoformat(v["at"]).replace(tzinfo=H.ZONE).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for m in j["musts"]:
            if m["key"] in v["covers"]:
                o = x["found"].get(m["key"], {})
                k["musts"].append({q: w for q, w in (("key", m["key"]), ("what", m["what"]), ("good", m.get("good")), ("quote", o.get("quote")), ("shown", o.get("shown")), ("ask", o.get("ask"))) if w})
        if v.get("work"):  # judged without the name, so nothing here may give it away
            hand = b.people[x["who"]].get("by_hand")
            k.update(name=b.code(x), ask=[], others=[], task=x["sample"]["task"], musts=[{q: m[q] for q in ("key", "what", "good") if m.get(q)} for m in sample.musts(b, x)],
                     work="They asked for no AI, so it isn't shown here. Whoever is hiring hands you a copy." if hand else sample.answer(b, x))
            if len(k["work"]) > 40000:
                k["work"] = k["work"][:40000] + "\n\nThere is more. Ask whoever is hiring for the rest."
            out[kit_id(v["id"])] = k
            continue
        k["ask"] = plan.get("ask") or []
        if place.on_kit(b, v):
            k["arrange"] = place.on_kit(b, v)
        k["others"] = [f"{w['name']}: {', '.join(w['covers'])}" for w in b.of(x) if w["id"] != v["id"]]
        out[kit_id(v["id"])] = k
    team = {"name": b.cfg["name"], "team": [{"id": t["id"], "name": t["name"]} for t in b.team.values()], "off": [[k, p] for k, p in papers.OFF.items()], "never": papers.NEVER}
    return team, out


def cmd_out(H, b, a):
    """Writes the documents that differ from what the page has, and lists what to delete."""
    team, kits = wanted(H, b)
    have = {}
    for p in a.have or []:
        have.update(rows(p, H))
    sets, dels = [], []
    os.makedirs(a.out, exist_ok=True)
    for i, d in [("team", team)] + sorted(kits.items()):
        ver, old = have.get(i, (None, None))
        if old != d:
            p = os.path.abspath(os.path.join(a.out, i + ".json"))
            H.put(p, json.dumps(d, ensure_ascii=False))
            sets.append({"op": "set", "path": ("meta/" if i == "team" else "kits/") + i, "file_path": p, **({"ifVersion": ver} if ver else {})})
    for i, (ver, d) in have.items():
        if re.fullmatch(r"k[0-9a-f]{14}", i) and i not in kits:
            dels.append({"op": "delete", "path": "kits/" + i, "ifVersion": ver})
        elif i != "team" and i not in kits:  # somebody's cards: what they wrote about people who are gone goes too
            gone = [k for k in d if re.fullmatch(r"k[0-9a-f]{14}", k) and k not in kits]
            if gone:
                dels.append({"op": "update", "path": "cards/" + i, "data": {k: {"__delete__": True} for k in gone}, "ifVersion": ver})
    print(f"{H.many(len(kits), 'interview')} on the page. {H.many(len(sets), 'document')} to write, {len(dels)} to clear" + ("." if sets or dels else ". It is up to date."))
    for n in range(0, len(sets), 50):
        print("db_write_files", json.dumps(sets[n:n + 50], ensure_ascii=False))
    for n in range(0, len(dels), 50):
        print("db_write", json.dumps(dels[n:n + 50], ensure_ascii=False))


def why_not(H, b, v, c, whole):
    """Why a scorecard was refused, with nothing of what is in it."""
    import complaints, papers
    T = [str(c.get("note") or "")] + [str(r.get("why") or "") for r in (c.get("ratings") or {}).values() if isinstance(r, dict)] if whole else []
    if v["at"] > H.now().isoformat(" ")[:16]:
        return f"that interview is at {v['at']}, which hasn't come yet"
    if complaints.on(b.people[b.apps[v["app"]]["who"]]) and v.get("work"):  # without the word: today has it beside a name
        return "nothing about this one can be saved until whoever is hiring for this job has settled something. Leave it on the page"
    if complaints.on(b.people[b.apps[v["app"]]["who"]]):
        return "they have a complaint on file, so nothing may be added to their scorecards before whoever advises you has agreed. Leave it on the page"
    odd = any(papers.off_limits(t) or re.search(papers.NEVER, t.replace("’", "'"), re.I) for t in T)
    return ("something in it isn't about doing the job" if odd else "it isn't finished: each score needs a few words on what they did or said, and there has to be a yes or a no, or the job has changed since") + ". Ask them to open it on the page, put that right and send it again. Don't look at it for them"


def cmd_in(H, b, a):
    """Saves scorecards written on the page. It never prints what is in them."""
    import sample
    names = {}
    for n in a.name or []:
        i, _, w = n.partition("=")
        if not w.strip():
            raise H.Oops(f"--name {n}: use --name <viewer id>=<the name db_profiles gives>")
        names[i.strip()] = re.sub(r"</?untrusted-[\w-]+>", "", w).strip()
    ivs = {kit_id(i): v for i, v in b.ivs.items() if not v.get("off")}
    new = same = 0
    ask = set()
    for p in a.files:
        for uid, (_, d) in sorted(rows(p, H).items()):
            for k, c in sorted(d.items()):
                v = ivs.get(k)
                if not v or not isinstance(c, dict):
                    continue
                x, who = b.apps[v["app"]], b.team[v["who"]]["name"]
                what = f"{who}'s scorecard for {sample.label(b, v)}"
                if x["outcome"]:
                    continue
                seen = names.get(uid)
                if uid not in (a.trust or []) and H.fold(seen or "") != H.fold(who):
                    if seen:
                        print(f"ASK {what} was written by someone signed in as {seen}. If that is them, run this again with --trust {uid}")
                    elif uid not in names:
                        ask.add(uid)
                    continue
                try:
                    card = {"ratings": {m: {q: r[q] for q in ("score", "why") if q in r} for m, r in c["ratings"].items() if m in v["covers"] or m not in {q["key"] for q in b.jobs[x["job"]]["musts"]}}, "call": c.get("call")}
                    if str(c.get("note") or "").strip():
                        card["note"] = c["note"]
                    old = v["cards"][-1] if v["cards"] else None
                    if old and old["call"] == card["call"] and old.get("note") == ((card.get("note") or "").strip() or None) and {m: r["score"] for m, r in old["ratings"].items()} == {m: r.get("score") for m, r in card["ratings"].items()} and all(old["ratings"][m]["why"] in (str(r.get("why") or "").strip(), "No score given") for m, r in card["ratings"].items()):
                        same += 1
                        continue
                    H.save_card(b, v, card, v["who"], bool(c.get("sure")))
                    new += 1
                except (H.Oops, KeyError, AttributeError, TypeError) as e:
                    print(f"ASK {what} couldn't be saved: {why_not(H, b, v, c, isinstance(e, H.Oops))}")
    if ask:
        print("Who wrote these? Look the ids up with db_profiles, then run this again with --name <id>=<name> for each: " + " ".join(sorted(ask)))
        print("If db_profiles doesn't know one, ask the user whether the interviewer uses another account, and use --trust <id>")
    print(f"{H.many(new, 'scorecard')} brought in" + (f", {same} already here" if same else ""))
