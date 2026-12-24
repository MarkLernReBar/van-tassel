"""Up to three questions on a job, each about one of its musts, answered in the applicant's own words. Also what a form should ask,
and its answers brought back: from Google Forms, Tally or Typeform as a spreadsheet, or from mail. An answer is something to
read. Nothing here turns anyone away. H is hire.py, set by it."""
import hashlib, os, re
from datetime import date, datetime, timezone
import noai, papers, reach
from sorting import jobs_named

H = None
OURS = "We asked: "  # begins each line of an answers paper that is our question, so that it can't pass as their words
MONTHS = 12
KEEP = f"Keep my application for {MONTHS} months after I apply, and write to me about other jobs"
NO_AI = "Please have a person read mine, without AI"
LABELS = ("Full name", "Email", "Phone", "Resume", "How did you hear about this job?")
BAD = {
    "age": r"how old|your age\b|date of birth|birth ?(?:day|date|year)|year (?:of birth|(?:were )?you were born|you (?:finished|left|graduated))|you born\b|did you (?:graduate|(?:finish|leave) (?:school|college|university))|graduation (?:year|date)|year of graduation|\bd\.?o\.?b\b|^age\b",
    "health": r"your (?:\w+ )?(?:health|height|weight|medical)\b|health (?:problem|condition|issue)|(?:sick|ill)(?:ness)? days|days (?:off )?sick|(?:any|have|take|on) (?:\w+ )?(?:illness|injur\w+|medication|allerg\w+|medical)|disabilit|vaccinat|do you smoke|^(?:health|medical|disability)\b",
    "family": r"(?:do|are|have|will) you (?:currently |have |got |any |young |planning |plan )*(?:children|kids|a family|dependants?|dependents?|married|single|pregnant|a partner|to have)|your (?:children|kids|family|husband|wife|spouse|partner|marital|home life)|\bmarital|^(?:children|family)\b",
    "origin": r"where (?:are|were|do) you (?:\w+ )?(?:from|born|come from)|(?:country|place) of (?:birth|origin)|birthplace|home country|citizen|nationalit|ethnic|your race\b|^race\b|(?:native|first|mother) (?:language|tongue)|(?:visa|immigration) status|passport|your accent",
    "religion": r"\breligio|your (?:faith|church|beliefs)|^faith\b|\b(?:church|mosque|synagogue|temple)\b.*\byou\b.*\b(?:go|attend)|do you (?:pray|worship|observe)",
    "sex or gender": r"\bgender\b|^sex\b|your sex\b|sexual|pronouns|maiden name|\b(?:male|man) or (?:fe|wo)",
    "a criminal record": r"criminal|convict|\bfelon|\barrest(?:s|ed)?\b|police record|(?:prison|jail|trouble with the (?:law|police))|background check",
    "what they earn now": r"(?:current|present|last|latest|previous|past|earlier|most recent|existing) (?:\w+ )?(?:salary|pay|wages?|compensation|earnings|income|package|rate)\b|(?:salary|pay|wage|earnings|compensation) history|(?:do|did|are|were|have) you (?:\w+ ){0,2}(?:earn|paid)\b|how much (?:\w+ ){0,3}(?:make|making)\b|what do you make (?:now|today|a |per )|your (?:salary|wages?|income)\b(?! (?:expect|requirement))",
    "politics or a union": r"\bunion member|your (?:union|politic\w*)|who (?:do|did) you vote|political (?:party|views)",
    "service in the forces, which has its own form,": r"^veteran|veteran status",
    "looks": r"(?:photo\w*|picture|headshot) of you|^(?:photo|picture|headshot)\b",
    "where they live": r"where do you live|do you live (?:in|near|close)|your home address|^(?:home )?address\b|^(?:zip|post(?:al)?) ?code",
}
LAWFUL = r"right to work|(?:authori[sz]ed|allowed|permitted|eligible|able) to (?:legally |lawfully )?work|sponsor|licen[cs]e|certificat|certified|registered|registration|\bpermit\b|\b(?:16|18|21)(?: years)?(?: old)? or (?:older|over|above)|at least (?:16|18|21)\b"
YES_NO = r"(?:^|[.?!,;:]\s*|\b(?:and|or|so)\s+)(?:do|does|did|are|is|were|was|have|has|had|can|could|will|would|should) (?:you|your)\b"
OPEN = r"(?:^|[.?!,;:]\s*|\b(?:and|if so|please|you|us)\s+)(?:tell|describe|what|how|which|when|where|who|why|give|name|show|explain|walk|write|say)\b"


def refused(q):
    """What a question or a column would ask about that it may not, or None."""
    q = " ".join(str(q or "").replace("’", "'").split())
    k = next((k for k, p in BAD.items() if re.search(p, q, re.I)), None)
    return k or next((k for k, _ in papers.off_limits(q)), None)


# ---------------------------------------------------------------- questions on a job

def check(b, s, old):
    old = old or {}
    if s.get("apply"):
        s["apply"] = H.setting("apply", str(s["apply"]).strip())
    if "questions" not in s and ("musts" not in s or not old.get("questions")):
        return
    keys = [m["key"] for m in s.get("musts", old.get("musts", []))]
    Q, out = s.get("questions", old.get("questions")) or [], []
    if not isinstance(Q, list) or len(Q) > 3:
        raise H.Oops("questions is a list of up to three. Every one more loses people, and the interviews are there for the rest")
    for q in Q:
        if not isinstance(q, dict) or set(q) - {"ask", "must", "plain"} or not isinstance(q.get("plain", False), bool):
            raise H.Oops('a question looks like {"ask": "Tell us about the biggest desk you have run", "must": "dispatch"}')
        ask = " ".join(H.text(q.get("ask"), "a question", 250).split())
        if q.get("must") not in keys:
            raise H.Oops(f"\"{ask}\" has to say which must it is about: {', '.join(keys) or 'none yet'}")
        k = refused(ask)
        if k:
            raise H.Oops(f"don't ask applicants this: \"{ask}\". It asks about {k.rstrip(',')}, or invites it, which is unlawful in many places. Ask about the work itself")
        if re.search(YES_NO, ask, re.I) and not re.search(OPEN, ask, re.I):
            if not q.get("plain"):
                raise H.Oops(f"\"{ask}\" is a yes or a no, which shows nothing. Ask for something they have done: \"Tell us about...\". If it is a plain thing the law asks for, like a license or the right to work, add \"plain\": true")
            if not re.search(LAWFUL, ask, re.I):
                raise H.Oops(f"\"{ask}\": plain is only for what the law asks for, like a license or the right to work. For anything else ask for something they have done")
        out.append({"ask": ask, "must": q["must"], **({"plain": True} if q.get("plain") else {})})
    if len({H.fold(q["ask"]) for q in out}) < len(out):
        raise H.Oops("two questions are the same")
    s["questions"] = out


def gaps(b, j):
    Q, out = j.get("questions") or [], []
    if any(q.get("plain") for q in Q):
        out.append("A question here is a yes or a no. Nothing acts on the answer: a person checks it, with them, before it counts")
    if Q and (j.get("apply") or b.cfg.get("apply") or "").startswith("https:"):
        out.append(f"People apply by form, so the form has to ask the same questions, word for word: form {j['id']}")
    return out


def cmd_form(b, a):
    """What to put on a form, so that its answers can be read back here."""
    j = b.job(a.job)
    Q = j.get("questions") or []
    print(f"An application form for {j['title']}. Keep these words, so the answers find their place. Only the name and email need an answer.")
    L = [("Full name", "short text"), ("Email", "short text"), ("Phone", "short text"), ("Resume", "file upload. On Google Forms that makes people sign in to Google, so say they can mail it instead")]
    L += [(q["ask"], "long text" if not q.get("plain") else "yes or no, and never set the form to turn anyone away on it") for q in Q]
    L += [(LABELS[4], "short text, or take it from the link (below)"), (NO_AI, "one box to tick"), (KEEP, "one box to tick, empty to begin with. Applying must work just as well without it")]
    for n, (t, k) in enumerate(L, 1):
        print(f"{n}. {t}  ({k})")
    if b.cfg.get("notice"):
        print(f"\nAt the top or the end:\n{b.cfg['notice']}")
    print("\nLeave out age, photo, family, health, where they are from, religion, criminal record and what they earn now. No scoring, and no answer that ends the form early.")
    print(f"\nThen: job --id {j['id']} with \"apply\" set to the form's link (or config apply=... for every job). So that the link says where people came from, end it with:\n"
          f"  Tally: ?job={{job}}&from={{from}}   Typeform: #job={{job}}&from={{from}}   both with hidden fields called job and from\n"
          "  Google Forms: make a pre-filled link with the word SOURCE as the answer to " + f"\"{LABELS[4]}\", and put {{from}} where it says SOURCE\n"
          "Answers come back as a spreadsheet: inbox answers.csv")


# ---------------------------------------------------------------- answers papers

def paper(pairs):
    return "\n\n".join(f"{OURS}{q}\n{a.strip()}" for q, a in pairs) + "\n"


def theirs(t):
    """An answers paper without our questions, for checking that a quote is the applicant's own."""
    return "\n".join(l for l in t.split("\n") if not l.startswith(OURS))


def which_job(b, subject, body):
    J, more = jobs_named(b, H.fold, subject, body)
    return J[0] if len(J) == 1 and not more else None


def put(store, mail, name, words):
    import inbox
    p = os.path.join(store, inbox.key(mail), name)
    H.put(p, words)
    return p


def term(t):
    """How many months a consent line says, or None."""
    m = re.search(r"\b(\d{1,2}|a|one|two|three|six|twelve)[ -]?(month|year)", t, re.I)
    n = {"a": 1, "one": 1, "two": 2, "three": 3, "six": 6, "twelve": 12}.get(m[1].lower()) or int(m[1]) if m else 0
    return n * (12 if m and m[2].lower() == "year" else 1) or None


def ticked(v):
    v = " ".join(str(v or "").lower().split())
    return bool(v) and not re.match(r"(?:no|false|0|off|unchecked|unticked|not|i (?:do not|don'?t)|☐)(?:\W|$)", v.replace("’", "'"))


def wants(e, head, v):
    """Notes in e what a tick box says: read without AI, or kept for later jobs."""
    t = f"{head} {v}"
    if noai.asks(v) or re.search(r"\bai\b", head, re.I) and (ticked(v) if noai.asks(head) else v and not ticked(v)):
        e["by_hand"] = True
    if re.search(r"\bkeep my\b", v, re.I) or re.search(KEEPS, head, re.I) and ticked(v):
        e["keep"] = {"yes": True, "months": term(t)}
    elif re.search(KEEPS, head, re.I) and re.match(r"(?i)no\b|i (?:do not|don'?t)", v.replace("’", "'").strip()):
        e["keep"] = {"yes": False}


KEEPS = r"\bkeep (?:my|me|your|you)\b|\bretain|other (?:jobs|roles|openings)|future (?:jobs|roles|openings|vacancies)|talent pool"


def after(b, by, e):
    """Once the application is filed: whether they agreed to be kept for other jobs."""
    import inbox
    k, m = e.get("keep"), inbox.key(e["mail"])
    who = next((x.get("who") for x in reversed(b.events) if x["do"] == "mail" and x["mail"] == m), None)
    if not isinstance(k, dict) or who not in b.people:
        return
    on, old, name = e.get("on") or str(H.today()), b.people[who].get("keep"), b.people[who]["name"]
    if old and old["on"] > on:
        return
    if k.get("yes") and not k.get("months"):
        return print(f"CHECK {name} ticked that you may keep their details, but the form didn't say for how long, so nothing is written down. Ask them, then: keep {who}")
    until = H.months(date.fromisoformat(on), min(int(k["months"]), 60)) if k.get("yes") else None
    if until and until <= H.today():
        return
    b.write(by, {"do": "keep", "who": who, "yes": bool(k.get("yes")), "until": str(until) if until else None, "how": "on the application form", "on": on})
    print(f"{name} " + (f"agreed on the form to be kept and contacted until {until}" if until else "said no on the form to being kept for other jobs"))


# ---------------------------------------------------------------- a spreadsheet of answers

norm = lambda h: " ".join(re.findall(r"[a-z0-9]+", papers.bare(str(h)).lower()))
STAMPS = ("timestamp", "zeitstempel", "horodateur", "marca temporal", "carimbo de data hora", "tijdstempel", "informazioni cronologiche")
META = r"submission id|respondent id|network id|response id|response type|start date.*|submit date.*|submitted at|stage date.*|tags|ending|score|total points|winning outcome id|"


def maker(heads):
    N = {norm(h) for h in heads}
    if N & set(STAMPS):
        return "Google Forms"
    if "submission id" in N and ("respondent id" in N or "submitted at" in N):
        return "Tally"
    if "network id" in N and any(n.startswith("submit date") for n in N):
        return "Typeform"


def divert(heads):
    if maker(heads):
        raise H.Oops(f"these are answers to a form ({maker(heads)}), not a list from another system. Use inbox with this file: it keeps the answers, and asks before it files anyone")


def days(S):
    """{stamp: day or None}. A form lists its answers oldest first, which settles 2/1 against 1/2 where nothing else does."""
    S = [re.sub(r"^(\d{4})[/.](\d\d?)[/.](\d\d?)", r"\1-\2-\3", str(s)) for s in S]
    good = []
    for o in ("mdy", "dmy"):
        try:
            D = [H.read_day(s, o) for s in S]
        except H.Oops:
            continue
        if [d for d in D if d] == sorted(d for d in D if d) and not any(d and d > str(H.today() + H.timedelta(1)) for d in D):
            good.append(D)
    if not good:
        def one(s):
            for o in ("mdy", "dmy") if re.match(r"\d{4}-", s) else ():
                try:
                    return H.read_day(s, o)
                except H.Oops:
                    pass
        good = [[one(s) for s in S]]
    return [min(x, str(H.today())) if x and x == y else None for x, y in zip(good[0], good[-1])]


def rows(path):
    """Each answer sent in, in the shape inbox gives a message."""
    import sheets
    heads, R, _ = sheets.read_table(path, None, H.Oops)
    who = maker(heads)
    if not who:
        raise H.Oops(f"{os.path.basename(path)} doesn't look like answers from Google Forms, Tally or Typeform. For a list of candidates from somewhere else: import")
    col = next(h for h in heads if norm(h) in STAMPS or norm(h) == "submitted at" or norm(h).startswith("submit date")) if who != "Tally" or any(norm(h) == "submitted at" for h in heads) else None
    idc = next((h for h in heads if norm(h) == "submission id" or h.strip() == "#"), None)
    D = days([r.get(col, "") for _, r in R]) if col else [None] * len(R)
    out = []
    for (n, r), on in zip(R, D):
        i = r.get(idc, "") if idc else ""
        # Google gives no number. The same person on the same day is the same answer, however the file was saved
        mail = next((v for h, v in r.items() if re.search(r"\be ?mail\b", norm(h)) and "@" in v), "")
        i = i or hashlib.sha1(H.fold(f"{on} {mail or sorted(r.values())}").encode("utf-8", "replace")).hexdigest()[:10]
        i = re.sub(r"[^\w-]", "", i) or str(n)
        out.append({"id": f"form:{i}", "at": datetime.fromisoformat(on).replace(tzinfo=timezone.utc) if on else None, "from": ("", ""), "subject": f"answers to a form, row {n}", "body": "",
                    "form": {"row": r, "on": on, "file": os.path.abspath(path), "id": i, "maker": who}})
    return out


def field(h):
    """What a column is, or None."""
    n = norm(h)
    for k, p in (("email", r"\be ?mail\b"), ("first", r"\b(?:first|given) name\b|^first$"), ("last", r"\b(?:last|family) name\b|\bsurname\b|^last$"), ("name", r"^(?:(?:what s|what is|your|full|the|applicant|candidate) )*name$"), ("phone", r"\b(?:phone|mobile|telephone)\b"),
                 ("resume", r"\b(?:resume|cv|curriculum)\b"), ("job", r"^(?:(?:which|what) )?(?:job|position|role)\b|applying for"), ("link", r"\b(?:linkedin|portfolio|website)\b")):
        if re.search(p, n):
            return k


def is_source(h):
    return bool(re.search(r"\b(?:hear|heard|find|found)\b.*\b(?:us|job|role|position|opening)\b|^(?:from|source|utm source)$", norm(h)))


def matches(q, h):
    q, h = H.fold(q["ask"]), re.sub(r"^\d+ (?=\D)", "", H.fold(h))
    return q == h or len(h) > 15 and (q.startswith(h) or q in h)


def look(b, m, store):
    """One set of answers, one line of the plan. It says what is missing and never guesses."""
    import inbox
    f, r = m["form"], m["form"]["row"]
    e = {"mail": m["id"], "do": "ask", "name": "", "email": "", "job": None, "source": f"form ({f['maker']})", "on": f["on"], "subject": m["subject"], "why": ""}
    kind = next((v.lower() for h, v in r.items() if norm(h) == "response type"), "")
    if "partial" in kind or "started" in kind:
        return dict(e, do="skip", why="they began the form and never sent it")
    J, got, left = list(b.jobs.values()), {}, []
    for h, v in r.items():
        if field(h) == "job" and v:
            k = H.fold(v)
            hit = [j for j in J if k in (H.fold(j["id"]), H.fold(j["title"]))]
            hit = [j for j in hit if j["status"] in ("open", "paused")] or hit
            e["job"] = hit[0]["id"] if len(hit) == 1 else which_job(b, v, "")
    if not e["job"]:
        hit = [j for j in J if j["status"] in ("open", "paused") and j.get("questions") and all(any(matches(q, h) for h in r) for q in j["questions"])]
        e["job"] = hit[0]["id"] if len(hit) == 1 else which_job(b, re.sub(r"[_-]+", " ", os.path.splitext(os.path.basename(f["file"]))[0]), "")
    j = b.jobs.get(e["job"]) or {}
    Q, A = j.get("questions") or [], {}
    for h, v in r.items():
        q = next((q for q in Q if matches(q, h)), None)
        if q:
            A[q["ask"]] = A.get(q["ask"]) or v
        elif is_source(h):
            e["source"] = reach.source(v) or e["source"]
        elif re.search(r"\bai\b", h, re.I) or re.search(KEEPS, h, re.I) or (noai.asks(v) or re.search(r"\bkeep my\b", v, re.I)) and len(v) < 250:
            wants(e, h, v)
        elif re.fullmatch(META, norm(h)) or norm(h) in STAMPS or h.strip() == "#":
            continue
        elif refused(h):
            left.append(f"\"{h}\", which you may not use and should take off the form")
        elif field(h) and v:
            got.setdefault(field(h), v)
        elif not field(h) and v:
            left.append(f"\"{h}\"")
    if any(noai.asks(v) for v in A.values()):
        e["by_hand"] = True
    if left:
        e["left"] = left
    e["name"] = " ".join((got.get("name") or f"{got.get('first', '')} {got.get('last', '')}").split())
    e["email"] = (re.findall(H.EMAIL, got.get("email", "")) or [""])[0].lower()
    e.update({k: got[k] for k in ("phone",) if got.get(k)})
    if re.match(r"https?://\S+$", got.get("link", "")):
        e["link"] = got["link"]
    pairs = [(q["ask"], A[q["ask"]]) for q in Q if A.get(q["ask"], "").strip()]
    if pairs:
        e["answers"] = put(store, m["id"], "answers.txt", paper(pairs))
    cv, d = got.get("resume", ""), os.path.join(os.path.dirname(f["file"]), f["id"])
    for x in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if x.lower().endswith(inbox.DOCS):
            with open(os.path.join(d, x), "rb") as h:
                p = inbox.keep(store, m, x, h.read())
            if "resume" in e:
                e.setdefault("work", []).append(p)
            else:
                e["resume"] = p
    if cv and "resume" not in e:
        if not re.match(r"https?://", cv) and len(cv.split()) > 40:
            e["resume"] = put(store, m["id"], "resume.txt", cv + "\n")
        elif re.match(r"https://(?:[\w-]+\.)*(?:google\.com|tally\.so|typeform\.com)/", cv):
            return dict(e, fetch=True, why=f"download their resume, {cv.split(',')[0].split()[0]}, into a folder named {f['id']} beside the spreadsheet, and run this again")
        else:
            return dict(e, why="the resume column holds something else than a file. Look at it, and ask them for one if need be")
    if "resume" in e and not e.get("by_hand"):
        try:
            papers.text_of(e["resume"], H.Oops)
        except H.Oops as x:
            return dict(e, why=inbox.typed(x))
    need = [w for w, no in (("which job", not e["job"]), ("their full name", len(e["name"].split()) < 2), ("their email", not e["email"]), ("a resume, or say it is fine without one", "resume" not in e and not pairs), ("the day they applied", not e["on"])) if no]
    same = [p["id"] for p in b.people.values() if H.fold(p["name"]) == H.fold(e["name"]) and e["email"] not in p.get("emails", [])] if e["name"] else []
    if same and not any(e["email"] in p.get("emails", []) for p in b.people.values()):
        need.append(f"whether this is the same person as {', '.join(same)}: set same_as, or someone_else to true")
    if need:
        return dict(e, why="needs " + "; ".join(need))
    if j["status"] in ("filled", "closed"):
        return dict(e, why=f"{j['title']} is {j['status']}. They are owed an answer all the same")
    return dict(e, do="file")


def left_out(L):
    """Says once, for all of them, which columns were not kept."""
    for x in dict.fromkeys(x for e in L for x in e.get("left") or []):
        print(f"NOT KEPT the column {x}" + ("" if x.endswith("form") else ". If the job should ask it, add it to the job's questions, word for word"))


# ---------------------------------------------------------------- answers in a mail

SENT = re.compile(r"(?im)^[\s*>-]*" + r"how (?:i|did you) hear(?:d)? about (?:this|the|our) (?:job|role|position)\W{0,3}[ \t]*(.*)$")


def from_mail(b, e, m, words, board, store):
    """Takes our own questions out of a mail that answers them. Returns (all of their words, those that aren't answers)."""
    import inbox
    j = b.jobs.get(which_job(b, m["subject"], words)) or {}
    if board == "careers form":
        words = labels(b, e, words, inbox)
    s = SENT.search(words)
    if s:
        if e["source"] in ("email", "careers form"):
            e["source"] = reach.source(s[1]) or e["source"]
        words = (words[:s.start()].rstrip() + "\n\n" + words[s.end():].lstrip()).strip()
    hits = []
    for q in j.get("questions") or []:
        W = re.findall(r"\w+", q["ask"])
        x = re.search(r"(?:(?<=\n)|^)[ \t*]*(?:\d[.)][ \t]*)?" + r"\W+".join(map(re.escape, W)) + r"[^\w\n]*", words, re.I)
        if x:
            hits.append((x.start(), x.end(), q["ask"]))
    if not hits:
        return words, words
    hits.sort()
    pairs = [(q, words[z:(hits[i + 1][0] if i + 1 < len(hits) else len(words))].strip()) for i, (_, z, q) in enumerate(hits)]
    pairs = [(q, a) for q, a in pairs if re.search(r"\w", a)]
    rest = words[:hits[0][0]].strip()
    if pairs:
        e["answers"] = put(store, m["id"], "answers.txt", paper(pairs))
    return "\n\n".join([rest] + [a for _, a in pairs]).strip(), rest


def labels(b, e, words, inbox):
    """A form's own notice of an answer: a line for each question, and what was said beside it or below. Only the names we give
    those lines count, so nobody's sentence is taken for one."""
    known = {norm(x): x for x in LABELS + (NO_AI, KEEP, "Name", "First name", "Last name", "Email address", "Phone number", "Job", "From")}
    asked = {H.fold(q["ask"]) for j in b.jobs.values() for q in j.get("questions") or []}
    out, at, got = [], None, {}
    for l in words.split("\n"):
        a, c, z = l.partition(":")
        k = norm(l) if norm(l) in known else norm(a) if c and norm(a) in known else None
        if k:
            at, z = known[k], z.strip() if norm(l) != k else ""
            got[at] = z
        elif re.sub(r"^\d+ ", "", H.fold(l)) in asked:
            at = None
            out.append(l)
        elif len(l) < 60 and re.fullmatch(r"[\w /-]+[:?]?", l.strip()) and len(l.split()) < 4 and any(re.match(p, l.strip(), re.I) for p in (r"age\b|gender\b|sex\b|race\b|ethnic|nationality\b|religion\b|marital|date of birth|disability\b|veteran",)):
            at = "?"  # a column that shouldn't be on the form: its answer isn't kept
        elif at and at != "?" and l.strip() and not got.get(at):
            got[at] = l.strip()
        elif not l.strip() and (at == "?" or at and got.get(at)):
            at = None
        elif at != "?":
            out.append(l)
    for k, v in got.items():
        if k in (NO_AI, KEEP):
            if k == NO_AI and not v:
                e["by_hand"] = True  # it is named and nothing says it is empty: better one too many for a person to read
            wants(e, k, v)
        elif is_source(k):
            e["source"] = reach.source(v) or e["source"]
    n = got.get("Full name") or got.get("Name") or f"{got.get('First name', '')} {got.get('Last name', '')}"
    e["name"] = e["name"] or " ".join(n.split())
    a = re.findall(H.EMAIL, got.get("Email") or got.get("Email address") or "")
    e["email"] = e["email"] or (a[0].lower() if a else "")
    return "\n".join(out).strip()
