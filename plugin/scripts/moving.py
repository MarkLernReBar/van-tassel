"""Bringing people over: what a row of somebody else's file says about how it ended, whose row it is, and whether it is here.
H is hire.py, handed in."""
import collections, os, re
import papers, whois

H = None
# headers only our own export has: they say what a plain table can't
OURS = {"who": "Van Tassel Person", "jid": "Van Tassel Job", "stages": "Job Stages", "must": "Must", "told": "Told", "no_ai": "Asked For No AI", "keep": "Kept For Other Jobs"}
BLANK = ("", "-", "--", "none", "n/a", "na", "null", "nil")
NO = BLANK + ("no", "false", "0", "n")
HIRED = ("hired", "hire", "placed")
STILL = r"(?:not|never|un|no longer)[ -]?(?:yet )?(?:withdr|archiv|reject|disqual|closed)\w*"
LEFT = r"withdr|dropped out|pulled out|no longer interested|(?:offer|job) (?:was )?(?:declined|refused|turned down|rejected)|(?:declined|refused|rejected|turned down) (?:by candidate|(?:the |our )?(?:offer|job)\b)|candidate (?:has )?(?:declined|refused)"
OUT = r"reject|disqual|unqualified|declin|closed|not (?:be )?(?:hired|selected|chosen|suitable|qualified|successful|considered|moving|proceeding|progress\w*|shortlisted|a (?:fit|match))|turned down|unsuccessful|no hire|passed over|screened out|knocked out|eliminated|dismissed|offer (?:was )?(?:withdrawn|rescinded)"
OPEN = r"active\b.*|open|live|new|current|ongoing|pending|applied|sourced|on hold|unarchived|shortlisted|(?:[\w-]+ )?interview\w*|(?:phone )?screen\w*|(?:in|under) (?:process|progress|review|consideration)|review\w*|offer(?:ed)?(?: (?:sent|out|made|extended|accepted))?"
THEY_LEFT = r"(?:(?:the )?(?:candidate|applicant)|they|he|she)?(?: has)? ?(?:withdrew|withdrawn|withdraws|self[- ]withdrawn)(?: (?:themselves|(?:their |his |her |the )?(?:application|candidacy)))?(?: from (?:the |our )?(?:(?:hiring|interview|recruiting|recruitment|application|selection) )?(?:process|consideration|role|position|job))?"


def says(v):
    """What a status means: hired, withdrew, rejected, out (it ended, but not how), open, or None when that isn't clear."""
    v = " ".join(v.lower().split()).rstrip(".")
    if v in HIRED:
        return "hired"
    if re.match(STILL, v) or re.fullmatch(OPEN, v):
        return "open"
    if re.search(r"offer (?:was )?(?:withdrawn|rescinded)", v):
        return "rejected"
    return "withdrew" if re.search(LEFT, v) else "rejected" if re.search(OUT, v) else "out" if "archiv" in v else None


def ending(status, stage, why, closed, taken):
    """(how it ended or None, a status nobody could make out). status and why are lists of (header, value). The reason counts only
    as a whole: "Hired another candidate" is a no, and "Withdrew from the till course" is no withdrawal."""
    S, odd = set(), None
    for h, v in status:
        l = v.lower().strip()
        flag = next((how for w, how in (("disqual", "rejected"), ("reject", "rejected"), ("archiv", "out"), ("withdr", "withdrew"), ("hired", "hired")) if w in h), None)
        if l in ("yes", "true", "1", "y", "x"):
            S.add(flag or "rejected")  # a column that only says whether they are out
        elif l not in NO:
            m = says(v) or (flag if re.search(r"\d", l) else None)
            S.add(m or "")
            odd = odd or (None if m else v)
    if re.fullmatch(r"hired|rejected|archived|disqualified|withdrawn|withdrew|not hired|not selected|turned down", stage):
        S.add(says(stage))
    word = next((v for _, v in why if v.lower().strip() not in BLANK), "").lower().strip().rstrip(".")
    how = next((k for k in ("hired", "withdrew", "rejected", "out") if k in S), None)
    if taken and how in (None, "out"):
        how = "hired"
    if not how and (closed or "open" not in S and not odd and any(v.lower().strip() not in BLANK and re.search("reject|archiv|disqual|decline", h) for h, v in why)):
        how = "out"
    if how in ("rejected", "out") and re.fullmatch(THEY_LEFT, word):
        how = "withdrew"  # Greenhouse files these under rejected
    if how == "out":
        how = "hired" if word in HIRED else "rejected"
    if not how and not odd and any(v.lower().strip() in ("no", "n") and re.fullmatch("(?:.* )?(?:status|outcome|state)", h) for h, v in status):
        odd = "no"
    return how, None if how else odd


def one_name(n, mails, turned):
    """The name as it is said. turned: most names in this file are written "Ek, Ann"."""
    n = " ".join(n.split())
    parts = [p for p in re.split(r"\s*,\s*", n) if p]
    while len(parts) > 1 and re.fullmatch(whois.AFTER, parts[-1]):
        parts.pop()
        if len(parts) == 1:
            return n
    full = [p for p in parts if " " in p]
    if len(parts) > 2 or re.search(r"\S\s*;\s*\S|\S (?:&|\+|/|\||and) \S", n) or len(parts) == 2 and len(full) == 2 and (mails > 1 or not turned):
        raise H.Oops(f"\"{n}\" looks like more than one person. Give each a row")
    return f"{parts[1]} {parts[0]}" if len(parts) == 2 else n


def exact(x, on):
    return bool(x["guessed"]) if on is None else x["on"] == on and not x["guessed"]


def loose(x, on):
    """One of the two has no date, so they may be the same."""
    return on is None or bool(x["guessed"])


class Known:
    """Who is here, and which of their applications: before this file, and as its rows are read."""
    def __init__(self, b):
        self.P, self.mail, self.name, self.A = {}, collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
        self.by_row = collections.defaultdict(list)
        self.mine, self.apart, self.by_name, self.rows = {}, [], [], set()
        for i, p in b.people.items():
            self.put(i, p["name"], p.get("emails", []), p.get("phone"), p.get("was"), p.get("also", []))
        for x in b.apps.values():
            self.A[x["who"], x["job"]].append({"on": x["applied"], "guessed": x.get("guessed"), "open": not x["outcome"], "old": True, "used": False})
            self.by_row[x.get("row")].append(self.A[x["who"], x["job"]][-1])

    def put(self, i, name, mails, phone, was=None, also=()):
        p = self.P.setdefault(i, {"id": i, "name": name, "mails": [], "phones": set(), "was": was})
        for m in mails:
            if m not in p["mails"]:
                p["mails"].append(m)
                self.mail[m].append(i)
        p["phones"] |= whois.digits(phone)
        for n in (name, *also):
            if i not in self.name[whois.key(n)]:
                self.name[whois.key(n)].append(i)

    def whose(self, name, mails, phone, was, jobs, on, how):
        """The id of who this row is about, or None for someone new."""
        k, tel = whois.key(name), whois.digits(phone)
        if was:  # our own export says who is who
            i = self.mine.get(was) or next((i for i in self.name[k] if i == was or self.P[i]["was"] == was), None)
            if i:
                return i
        share = list(dict.fromkeys(i for m in mails for i in self.mail[m]))
        near = sorted((i for i in share if whois.alike(self.P[i]["name"], name)), key=lambda i: whois.key(self.P[i]["name"]) != k)
        if near and (not was or whois.key(self.P[near[0]]["name"]) == k and near[0] not in self.mine.values()):
            if whois.key(self.P[near[0]]["name"]) != k:
                self.by_name.append(f"{name} and {self.P[near[0]]['name']}, one address")
            return near[0]
        if share and not was:
            self.apart.append(f"{name} and {self.P[share[0]]['name']} share an address")
        if mails and not was and tel:  # typed twice, the first time without an address
            i = next((i for i in self.name[k] if tel & self.P[i]["phones"]), None)
            if i and not self.P[i]["mails"]:
                self.by_name.append(f"{name}, there twice with one phone number")
                return i
            if i:
                self.apart.append(f"{name} and another {name}, one phone number")
        if mails or was:
            return None
        L = [self.P[i] for i in self.name[k]]
        L = [p for p in L if not (tel and p["phones"]) or tel & p["phones"]]
        L.sort(key=lambda p: (bool(p["mails"]), bool(p["phones"]) != bool(tel)))
        # several of that name: the one who applied for this, then, and each once, so that the same file twice adds nobody
        for fits in (lambda x: not x["used"] and exact(x, on), lambda x: exact(x, on), lambda x: not x["used"] and loose(x, on), lambda x: not how and x["open"]):
            at = [p for p in L if any(fits(x) for j in jobs for x in self.A.get((p["id"], j), []))]
            if at:
                break
        L = [p for p in L if tel & p["phones"]] or at or (L if len(L) == 1 else [])
        if not L:
            if self.name[k]:
                self.apart.append(f"another {name}")
            return None
        if not tel & L[0]["phones"]:
            self.by_name.append(f"{name}, taken as {L[0]['id']}" + (f" ({L[0]['mails'][0]})" if L[0]["mails"] else ""))
        return L[0]["id"]

    def use(self, row):
        for x in self.by_row[row]:
            x["used"] = True

    def seat(self, who, job, on, how, ours):
        """Is this application here? "here", "open" (another one of theirs is still going) or "" for a new one."""
        L, row = self.A[who, job], (who, job, on, how)
        left = [x for x in L if x["old"] and not x["used"]]
        seen = row in self.rows
        self.rows.add(row)
        x = next((x for x in left if exact(x, on)), None) or next((x for x in left if loose(x, on) and (ours or not seen)), None)
        if x:
            x["used"] = True
            return "here"
        if seen and not ours:
            return "here"
        if not how and not ours and any(x["open"] for x in L):
            return "open"
        L.append({"on": on, "guessed": on is None, "open": not how, "old": False, "used": True})
        return ""




def letter(b, who, n, t):
    """Keeps a letter that came as a cell in a table. Returns the event."""
    t = papers.tidy(t)
    p = os.path.join(b.root, "papers", who, f"letter-{n}.txt")
    H.put(p, t + "\n")
    return {"do": "paper", "who": who, "paper": f"letter-{n}", "kind": "letter", "name": f"letter-{n}.txt", "sum": H.sum_of(t)}


def kept_words(p):
    """What someone said about being kept, in one cell and back."""
    k = p.get("keep")
    return f"{'yes' if k['yes'] else 'no'}; until {k['until'] or '-'}; said {k['on']}; {k['how']}" if k else None


def kept_back(s):
    m = re.fullmatch(r"(yes|no); until (\d{4}-\d\d-\d\d|-); said (\d{4}-\d\d-\d\d); (.+)", s, re.S)
    return {"yes": m[1] == "yes", "until": None if m[2] == "-" else m[2], "on": m[3], "how": m[4]} if m else None
