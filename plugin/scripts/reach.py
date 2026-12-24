"""Getting a job seen without paying: a feed for job boards, a sitemap, and words to paste. Every link says where it was put, so
the report can say where people came from. Nothing is sent or posted from here."""
import os, re
from datetime import date, datetime
from urllib.parse import quote
from xml.sax.saxutils import escape
import papers, place

MADE = "<!-- made by Van Tassel: rewritten or removed each time the site is written -->"
FIRST = "Rewritten each time the site is. To change the words, change the job.\n"
FROM = {"indeed": "Indeed", "linkedin": "LinkedIn", "facebook": "Facebook", "google": "Google", "job-board": "another job board", "notice-board": "notice board", "careers-page": "careers page"}
WORDS = {"indeed": "Indeed", "linkedin": "LinkedIn", "linked in": "LinkedIn", "facebook": "Facebook", "google": "Google", "ziprecruiter": "ZipRecruiter", "glassdoor": "Glassdoor", "instagram": "Instagram", "craigslist": "Craigslist",
         "notice board": "notice board", "noticeboard": "notice board", "another job board": "another job board", "careers page": "careers page", "friend": "word of mouth", "colleague": "word of mouth", "word of mouth": "word of mouth", "works there": "word of mouth", "works for you": "word of mouth"}
HEARD = "How I heard about this job:"
STATES = dict(x.split("=") for x in """alabama=AL|alaska=AK|arizona=AZ|arkansas=AR|california=CA|colorado=CO|connecticut=CT|delaware=DE|district of columbia=DC|florida=FL|georgia=GA|hawaii=HI|idaho=ID|illinois=IL|indiana=IN|iowa=IA|kansas=KS|kentucky=KY|louisiana=LA|maine=ME
|maryland=MD|massachusetts=MA|michigan=MI|minnesota=MN|mississippi=MS|missouri=MO|montana=MT|nebraska=NE|nevada=NV|new hampshire=NH|new jersey=NJ|new mexico=NM|new york=NY|north carolina=NC|north dakota=ND|ohio=OH|oklahoma=OK|oregon=OR|pennsylvania=PA|puerto rico=PR
|rhode island=RI|south carolina=SC|south dakota=SD|tennessee=TN|texas=TX|utah=UT|vermont=VT|virginia=VA|washington=WA|west virginia=WV|wisconsin=WI|wyoming=WY""".replace("\n", "").split("|"))
LAND = {"usa": "US", "united states": "US", "united states of america": "US", "uk": "GB", "united kingdom": "GB", "canada": "CA", "australia": "AU", "ireland": "IE", "new zealand": "NZ", "germany": "DE", "france": "FR", "spain": "ES", "italy": "IT", "netherlands": "NL", "norway": "NO", "sweden": "SE", "denmark": "DK", "india": "IN"}


# ---------------------------------------------------------------- where people came from

def source(s):
    """What someone said about where they saw the job, in the same few words each time. "" when it says nothing usable."""
    s = " ".join(str(s or "").split()).strip(" .,;:-")
    l = s.lower().replace("-", " ")
    hit = sorted((l.find(w), v) for w, v in WORDS.items() if re.search(rf"\b{w}", l))
    if hit:
        return hit[0][1]
    return "" if not re.search(r"\w", s) or len(s) > 40 or "@" in s or "{" in s or re.search(r"church|mosque|synagogue|temple|parish", l) or papers.off_limits(s) or papers.aimed_at_ai(s) else s


def link(to, j, src=""):
    """A form's link, with the job and the source in it where the link has a place for them."""
    return to.replace("{job}", quote(j["id"])).replace("{from}", quote(src))


def bare(to):
    return re.sub(r"[?&#][^?&#]*\{(?:job|from)\}", "", to)


def mail(to, j, src=""):
    L = ["Hello,", "", "I would like to apply. My " + place.cv(place.of(j)) + " is attached.", ""]
    for n, q in enumerate(j.get("questions") or [], 1):
        L += [f"{n}. {q['ask']}", "", ""]
    return f"mailto:{quote(to, safe='@')}?subject={quote(j['title'])}&body=" + "%0D%0A".join(quote(x) for x in L + [HEARD + " " + src])


def changed(H, b, j):
    return max([H.when(e) for e in b.events if e["do"] == "job" and e["job"] == j["id"] and e["id"] not in b.undone] or [j["made"]])


# ---------------------------------------------------------------- for machines

def places(j):
    """[(city, state, country)] as Indeed wants them, one entry for each, or [] if it can't be said."""
    if j.get("remote"):
        L = [LAND.get(c.strip().lower(), c.strip().upper()) for c in j.get("countries") or []] or [j.get("country") or ""]
        return [("Remote", "", c) for c in L if re.fullmatch("[A-Z]{2}", c)]
    if not j.get("place") or not j.get("country"):
        return []
    town, _, region = (x.strip() for x in j["place"].partition(","))
    return [(town, STATES.get(region.lower(), region) if j["country"] == "US" else region, j["country"])]


def feed(H, b, L, src, whole):
    """The format Indeed publishes at docs.indeed.com/job-sync-xml/xml-feed. Boards that take a feed mostly use the same names."""
    clean = lambda v: "".join(x for x in str(v) if x in "\t\n" or " " <= x < "\ud800" or "\ue000" <= x < "\ufffe" or x > "\uffff").replace("]]>", "]]]]><![CDATA[>")
    c = lambda t, v: f"<{t}><![CDATA[{clean(v)}]]></{t}>" if v else f"<{t}/>"
    out, left = [], []
    for j in L:
        P = places(j)
        if not P:
            left.append(j["title"])
        for n, (city, state, land) in enumerate(P):
            on = datetime.fromisoformat((j.get("opened") or j["made"]) + "T00:00:00")
            p, to = j.get("pay") or {}, j.get("apply") or b.cfg.get("apply") or ""
            cur = place.cur(b, j)
            m = {"USD": "$", "GBP": "£", "EUR": "€"}.get(cur, cur + " ")
            pay = " - ".join(f"{m}{v:g}" if v < 1e6 else f"{m}{v:.0f}" for v in dict.fromkeys(x for x in (p.get("min"), p.get("max")) if x)) + f" per {p.get('unit', 'YEAR').lower()}" if p else ""
            out.append("<job>\n" + "\n".join([c("title", j["title"]), c("date", (on.replace(tzinfo=H.ZONE) if H.ZONE else on).isoformat()), c("referencenumber", j["id"] + (f"-{land}" if len(P) > 1 else "")), c("requisitionid", j["id"]),
                       c("url", f"{b.cfg['site']}/{j['id']}.html?from={src}"), c("company", b.cfg["name"]), c("city", city), c("state", state), c("country", land), *([c("email", to)] if "@" in to and not to.startswith("https:") else []),
                       c("description", whole(b, j)), c("salary", pay), *([c("jobtype", {"FULL_TIME": "fulltime", "PART_TIME": "parttime"}[j["type"]])] if j.get("type") in ("FULL_TIME", "PART_TIME") else []),
                       *([c("expirationdate", j["apply_by"])] if j.get("apply_by") else []), *([c("remotetype", "Fully remote")] if j.get("remote") else [])]) + "\n</job>")
    return f'<?xml version="1.0" encoding="utf-8"?>\n{MADE}\n<source>\n' + "".join(x + "\n" for x in out) + "</source>\n", left


def sitemap(H, b, L):
    all_ = max([changed(H, b, j) for j in b.jobs.values()] or [str(H.today())])
    u = lambda f, d: f"<url><loc>{escape(b.cfg['site'] + '/' + f)}</loc><lastmod>{d}</lastmod></url>\n"
    return f'<?xml version="1.0" encoding="UTF-8"?>\n{MADE}\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + u("index.html", all_) + "".join(u(j["id"] + ".html", changed(H, b, j)) for j in L) + "</urlset>\n"


# ---------------------------------------------------------------- for people

def start(t, most):
    """The first whole sentences that fit."""
    out = ""
    for s in re.split(r"(?<=[.!?])\s+", " ".join((t or "").split())):
        if out and len(out) + len(s) > most:
            break
        out += " " * bool(out) + s
    return out


def adverts(H, b, j, facts):
    to = j.get("apply") or b.cfg.get("apply")
    form, n = to.startswith("https://"), b.cfg["name"]

    def at(src):
        if b.cfg.get("site"):
            return f"{b.cfg['site']}/{j['id']}.html?from={src}"
        return link(to, j, FROM[src]) if form else f"{to}, and say where you saw this"
    how = lambda src: ("Read it all and apply: " if b.cfg.get("site") else "Apply: " if form else "Write to ") + at(src)
    f = [x for x in facts if not x.startswith("Apply by")]
    by = f"Apply by {place.said(j['apply_by'], place.of(j))}.\n" if j.get("apply_by") else ""
    ul = lambda h, L: f"\n{h}\n" + "".join(f"- {x}\n" for x in L) if L else ""
    need = [m["what"] for m in j["musts"]]
    return "\n".join([FIRST, "=== LinkedIn ===\n", f"{j['title']} at {n}", *f, "", " ".join((j.get("about") or "").split()), ul("What you will do", j.get("do")) + ul("What we need to see", need) + ul("What you get", j.get("benefits")), by + how("linkedin"),
                      "\n\n=== Facebook group ===\n", f"{n} is hiring: {j['title']}", " · ".join(f), "", start(j.get("about"), 280), ul("We need someone who:", need), by + how("facebook"),
                      "\n\n=== Notice board ===\n", j["title"].upper(), n, *f, "", start(j.get("about"), 160), "", by + how("notice-board") + ("" if form or not b.cfg.get("site") else f"\nOr write to {to}"), ""])


def write(H, b, out, L, facts, whole):
    """The feed, the sitemap and the adverts. Returns the lines that say what is left to do."""
    at, say, ours, shut = b.cfg.get("site"), [], [], []
    if at:
        for f, src in (("indeed.xml", "indeed"), ("jobs.xml", "job-board")):
            x, shut = feed(H, b, L, src, whole)
            ours.append((f, x))
        ours.append(("sitemap.xml", sitemap(H, b, L)))
    for f in ("indeed.xml", "jobs.xml", "sitemap.xml"):
        p, mine = os.path.join(out, f), True
        if os.path.exists(p):
            with open(p, encoding="utf-8", errors="replace") as h:
                mine = MADE in h.read(400)
        if not mine:
            say.append(f"Left {f} as it was: somebody else made it")
        elif f in dict(ours):
            H.put(p, dict(ours)[f])
        elif os.path.exists(p):
            os.remove(p)
    d = os.path.join(b.root, "adverts")
    for j in L:
        H.put(os.path.join(d, j["id"] + ".txt"), adverts(H, b, j, facts(j)))
    for f in os.listdir(d) if os.path.isdir(d) else []:
        if f.endswith(".txt") and f[:-4] not in {j["id"] for j in L}:
            with open(os.path.join(d, f), encoding="utf-8", errors="replace") as h:
                mine = h.read(len(FIRST)) == FIRST
            if mine:
                os.remove(os.path.join(d, f))
    if not L:
        return say
    say.append("\nNothing is posted anywhere yet. By hand, and free (limits as published in December 2026):")
    if at:
        say += [f"- Google: once {at} is online, sign in to Google Search Console and give it {at}/sitemap.xml. Google decides what it lists, and when",
                f"- Indeed: ask them to take {at}/indeed.xml. They review it first and don't promise to list anything. The surer way is to post the job there yourself: 3 free in a calendar month in the US and a dozen other countries, 30 days each"]
        if shut:
            say.append(f"  Not in the feed, for want of a place and a country: {', '.join(shut)}")
        if any((j.get("apply") or b.cfg["apply"]).startswith("https:") for j in L):
            say.append("  The feed has no email address where people apply by form. Indeed asks for the one your account there uses, so tell them")
        say.append(f"- Other boards that take a feed: {at}/jobs.xml. It is Indeed's format. Ask each board, some want another or charge")
    else:
        say.append("- No sitemap, no feed for Indeed, and links that can't say where people came from, until it knows where the pages will be: config site=https://jobs.company.com, then site again")
    say += [f"- LinkedIn (one free post open at a time), Facebook groups, a notice board: paste from {os.path.join(d, L[0]['id'] + '.txt') if len(L) == 1 else d}",
            "What costs money: sponsoring or promoting a post, more LinkedIn posts at once, and some web hosts and addresses"]
    return say
