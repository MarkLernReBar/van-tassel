"""Candidates as Greenhouse, Lever, Ashby and Workable give them through their own connections (JSON), made into a table.
Built from their published descriptions. Fetching is the connector's job; this only reads what was saved."""
from datetime import datetime, timezone


WHY = "(left out because)"  # a column for those who can't come along, so that nobody goes missing without a word


def _no(name, why):
    return {"Name": name or "", WHY: why}


def _d(v):
    return v if isinstance(v, dict) else {}


def _vals(L):
    return ";".join(str(_d(x).get("value") or _d(x).get("url") or (x if isinstance(x, str) else "")) for x in L or [] if x)


def _ms(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return datetime.fromtimestamp(v / 1000, timezone.utc).strftime("%Y-%m-%d")
    return v or ""


def _row(**k):
    return {h: k.get(q) or "" for q, h in (("name", "Name"), ("email", "Email"), ("phone", "Phone"), ("links", "Links"), ("job", "Job"), ("stage", "Stage"), ("status", "Status"), ("why", "Reason"),
                                           ("applied", "Applied"), ("closed", "Closed"), ("hired", "Hired at"), ("source", "Source"))}


def greenhouse(c):
    who = dict(name=" ".join(str(c.get(k) or "") for k in ("first_name", "last_name")).strip() or c.get("name"), email=_vals(c.get("email_addresses") or c.get("emails")),
               phone=_vals((c.get("phone_numbers") or [])[:1]), links=_vals((c.get("website_addresses") or []) + (c.get("social_media_addresses") or [])))
    if not c.get("applications"):
        yield _no(who["name"], "no applications in the file for them")
    for a in c.get("applications") or []:
        a = _d(a)
        jobs = [_d(j).get("name") for j in a.get("jobs") or [] if _d(j).get("name")]
        if a.get("prospect") and not jobs:
            yield _no(who["name"], "never applied: someone they had an eye on")
            continue
        st = a.get("status")
        yield _row(**who, job="\n".join(jobs), stage=_d(a.get("current_stage")).get("name"), status="" if st == "converted" else st, why=_d(a.get("rejection_reason")).get("name"),
                   applied=a.get("applied_at"), closed=a.get("rejected_at") if st == "rejected" else "", source=_d(a.get("source")).get("public_name"))


def ashby(a):
    c, st = _d(a.get("candidate")), a.get("status")
    if not c.get("name") or st == "Lead":
        yield _no(c.get("name"), "never applied: a lead" if st == "Lead" else "the file doesn't say who applied")
        return
    why = _d(a.get("archiveReason")).get("text")
    yield _row(name=c.get("name"), email=_d(c.get("primaryEmailAddress")).get("value") or _vals(c.get("emailAddresses")), phone=_d(c.get("primaryPhoneNumber")).get("value"), links=_vals(c.get("socialLinks")),
               job=_d(a.get("job")).get("title"), stage="" if st in ("Archived", "Hired") else _d(a.get("currentInterviewStage")).get("title"), status=st, why=why, applied=a.get("createdAt"),
               closed=a.get("archivedAt") if st == "Archived" else "", source=_d(a.get("source")).get("title"))


def workable(c):
    row = _row(name=c.get("name") or f"{c.get('firstname') or ''} {c.get('lastname') or ''}".strip(), email=c.get("email"), phone=c.get("phone"), links=_vals(c.get("social_profiles")), job=_d(c.get("job")).get("title"),
               stage=c.get("stage"), status="disqualified" if c.get("disqualified") else "", why=c.get("disqualification_reason"), applied=c.get("created_at"), closed=c.get("disqualified_at"), hired=c.get("hired_at"), source=c.get("domain"))
    row.update({h: c[k] for h, k in (("Cover letter", "cover_letter"), ("Summary", "summary")) if isinstance(c.get(k), str)})
    yield row


def lever(o, look, Err):
    arch, st = _d(o.get("archived")), o.get("stage")
    why = arch.get("reason")
    why = _d(why) or look.get(why) or why
    if isinstance(why, str) and why:
        raise Err("Lever says why someone was archived with a code, and hires are archived too. Save its archive reasons in the same file: {\"opportunities\": [...], \"archive_reasons\": [...], \"stages\": [...], \"postings\": [...]}")
    hired = _d(why).get("type") == "hired" or str(_d(why).get("text")).lower() == "hired"
    stage = _d(st).get("text") or _d(look.get(st) if isinstance(st, str) else None).get("text")
    jobs = []
    for a in o.get("applications") or []:
        p = _d(a).get("posting") if isinstance(a, dict) else None
        t = _d(p).get("text") or _d(look.get(p) if isinstance(p, str) else None).get("text")
        if t:
            jobs.append(t)
    yield _row(name=o.get("name"), email=";".join(x for x in o.get("emails") or [] if isinstance(x, str)), phone=_vals((o.get("phones") or [])[:1]), links=_vals(o.get("links")), job="\n".join(dict.fromkeys(jobs)), stage=stage,
               status="hired" if arch and hired else "archived" if arch else "", why="" if hired else _d(why).get("text"), applied=_ms(o.get("createdAt")), closed=_ms(arch.get("archivedAt")), source=(o.get("sources") or [""])[0] or o.get("origin"))


def table(x, Err):
    """Rows, or None when it isn't one of theirs. Pages saved one after another in a list are fine."""
    L, look, todo = [], {}, [x]
    while todo:
        y = todo.pop(0)
        if isinstance(y, list):
            todo = list(y) + todo
        elif isinstance(y, dict):
            if isinstance(y.get("applications", []), (list, type(None))) and ("email_addresses" in y or "applications" in y and "first_name" in y):
                L.append(greenhouse(y))
            elif isinstance(y.get("candidate", ""), (dict, type(None))) and ("currentInterviewStage" in y or "archiveReason" in y or isinstance(y.get("job"), dict) and "title" in y["job"]):
                L.append(ashby(y))
            elif isinstance(y.get("job", ""), (dict, type(None))) and ("disqualified" in y or "firstname" in y):
                L.append(workable(y))
            elif isinstance(y.get("emails", ""), (list, type(None))) and ("stage" in y or "archived" in y) and "createdAt" in y:
                L.append(("lever", y))
            elif "candidate_id" in y and "applied_at" in y and "current_stage" in y:
                raise Err("those are Greenhouse applications, which don't say whose they are. Save the candidates list instead: it has each person's applications in it")
            elif "id" in y and "text" in y:
                look[y["id"]] = y
            else:
                todo = [v for v in y.values() if isinstance(v, (list, dict))] + todo
    if not L:
        return None
    return [r for g in L for r in (lever(g[1], look, Err) if isinstance(g, tuple) else g)]
