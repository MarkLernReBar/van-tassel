"""When a candidate complains: it is kept as they wrote it, comes first until someone has dealt with it, and nothing about them is
changed or erased unless whoever advises the team has agreed. H is hire.py, handed in."""
import re

LAW = r"(?:lawyer|attorney|solicitor|barrister)s?\b"
KIN = r"(?:kids?|child(?:ren)?|bab(?:y|ies)|pregnan\w*|married|marriage|husband|wife|partner|family|religio\w*|church|mosque|(?:my|your|his|her|their) age|old (?:i am|i'm|you are|are you)|how old|where (?:i|you)(?:'m| am| are|'re) (?:really |originally )?from|disabilit\w*|health)\b"
# words in a candidate's own message that make it one. Better one too many for a person to look at than one missed
SOUNDS = (rf"\bmy (?:\w+ )?{LAW}|\b(?:speak\w*|spoken?|talk\w*|contact\w*|consult\w*|call\w*|see(?:n|ing)?|hir(?:e|ed|ing)|have|got|get|getting|involve|instruct\w*) (?:to |with )?(?:an?|the) (?:\w+ )?{LAW}"
          r"|\blegal (?:action|advice|steps|proceedings)|\blawsuit|\b(?:sue|suing)\b|against the law|\bunlawful|\billegal|\bdiscriminat(?:ed?|ion|ory|ing)\b|\bharass(?:ed|ment|ing)\b|\bretaliat|\beeoc\b|equal employment|\btribunal\b|\bombud|(?:civil|human) rights|labou?r board"
          r"|\b(?:fil(?:e|ed|ing)|ma[dk]e|making|lodg(?:e|ed|ing)|submit\w*|rais(?:e|ed|ing)|have|want|formal|official) (?:an? |my |this )?(?:\w+ )?(?:complaint|grievance)\b|\bi(?:'m| am| want to| would like to|'d like to| need to| have to| must)? complain(?:ing|ed)?\b"
          rf"|(?<!\bi )\b(?:asked|asking|asks|questioned|questions?|comments?|remarks?|joked?|commented)\b(?: [\w']+)? (?:if|whether|about|when|how|on)\b[^.?!\n]{{0,60}}?\b{KIN}|\b(?:inappropriate|offensive|humiliating|sexist|racist|ageist)\b|treated (?:me )?(?:unfairly|badly)"
          r"|\b(?:reject|refus|(?<!\bi )(?<!\bi have )turn(?:ed|ing) (?:me )?down|pass(?:ed)? (?:me )?over|didn't (?:hire|get)|not (?:hired|chosen|picked)|said no|denied)[^.?!\n]{0,40}\b(?:because|due to|on account|over) (?:of )?(?:my|i(?:'m| am| have| was| wear| use))\b(?! (?:lack|not |missing))[^.?!\n]{0,30}\b(?:age|old|young|pregnan\w*|sex|gender|race|ethnic\w*|colou?r|accent|nationalit\w*|religio\w*|faith|hijab|disab\w*|deaf|blind|wheelchair|illness|health|kids|child(?:ren)?|baby|gay|lesbian|trans\w*|wom[ae]n|man|black|muslim|jewish|name|visa)\b")
WHY = r"complain|lawyer|attorney|solicitor|\bsue\b|\bsuing\b|lawsuit|legal|discriminat|harass|\beeoc\b"
FREE = {"note", "told", "paper", "mail", "apply", "complaint", "peek", "adjust", "keep", "seen"}  # adding to the record is always fine


def sounds(t):
    return bool(re.search(SOUNDS, " ".join(str(t or "").replace("’", "'").split()), re.I))


def heard(e):
    return e["kind"] == "complaint" or e["kind"] == "received" and sounds(e["text"])


def on(p):
    c = p.get("complaint")
    return c if c and not c.get("over") else None


def about(b, e):
    """Whom a change is about."""
    if e["do"] == "undo":
        e = next((x for x in b.events if x["id"] == e["event"]), {})
    a = e.get("app") or b.ivs.get(e.get("iv"), {}).get("app")
    return e.get("who") or b.apps.get(a, {}).get("who")


def stop(H, b, p, what="changed"):
    raise H.Oops(f"{p['name']} complained on {on(p)['on']}, so nothing about them may be {what} until whoever advises you, an employment lawyer say, has agreed. Once they have: --agreed \"who agreed, and when\". "
                 f"If it wasn't a complaint, or is over: complaint {p['id']} --over \"how you know\"")


def blind(H, b, e):
    """The code of whoever this is, when it comes from somebody judging a work sample. The refusal can't say who complained."""
    e = next((x for x in b.events if x["id"] == e["event"]), {}) if e["do"] == "undo" else e
    x = b.apps.get(e.get("app") or b.ivs.get(e.get("iv"), {}).get("app"))
    if x and H.sample.on(x) and H.sample.shut(b, x) and (b.ivs.get(e.get("iv"), {}).get("work") or e["do"] == "found" and e.get("sample")):
        return b.code(x)


def guard(H, b, e):
    """Before a change is saved. Returns it with who agreed on it, where that is needed."""
    p = b.people.get(about(b, e))
    if e["do"] == "same" and p and not on(p):
        p = b.people[e["other"]]
    if not p or not on(p) or e["do"] in FREE or e["do"] == "person" and not e.get("fix") or e.get("imported"):
        return e
    if e["do"] == "undo" and next((x["do"] for x in b.events if x["id"] == e["event"]), "") == "complaint":
        return e
    if not b.agreed:
        c = blind(H, b, e)
        if c:
            raise H.Oops(f"nothing about {c} can be saved just now, and nothing was. Keep what you have, and ask whoever is hiring for this job, who knows what has to be settled first. Once it is: --agreed \"who agreed, and when\"")
        stop(H, b, p)
    return dict(e, agreed=b.agreed)


def agreed(H, s):
    if s is None:
        return ""
    s = H.text(s, "--agreed", 300)
    if len(re.findall(r"\w+", s)) < 2:
        raise H.Oops('who agreed, and when? --agreed "Ruth Adler, our lawyer, on 14 January"')
    return s


def todo(b, out):
    for p in b.people.values():
        c = on(p)
        if c and not c["handled"]:
            L = [b.apps[i] for i in b.of_who[p["id"]]]
            x = next((x for x in reversed(L) if not x["outcome"]), L[-1] if L else None)
            out["complaint"].append((f"{p['name']}{', ' + b.jobs[x['job']]['title'] if x else ''}: complained on {c['on']}. Keep everything, and speak to an employment lawyer before you answer. Then: complaint {p['id']} --handled \"what was done\"", x["id"] if x else p["id"]))


def cmd(H, b, a):
    p = H.again.person(b, a.who)
    c = on(p)
    if not c:
        raise H.Oops(f"no complaint is on file for {p['name']}. To keep one, in their words: note {p['id']} \"...\" --kind complaint")
    if a.handled and a.over:
        raise H.Oops("which is it? --handled when someone has dealt with it and the record has to stay, --over when it is finished or never was one")
    if a.handled or a.over:
        b.write(b.me(a.by), {"do": "complaint", "who": p["id"], "as": "over" if a.over else "handled", "words": H.text(a.over or a.handled, "what was done", 600)})
        print(f"{p['name']}: " + ("the complaint is over, and their record can be changed again" if a.over else f"handled. The record stays as it is. When the complaint is over for good: complaint {p['id']} --over \"how you know\""))
        return
    print(f"{p['name']} complained on {c['on']}. " + (f"Handled on {c['handled']}" if c["handled"] else "Nobody has marked it handled"))
    print("Keep everything, papers and scorecards included, and write no new reasons. Speak to an employment lawyer before answering")
