"""The careers pages: one for the list, one for each open job, ready for any web host. Nothing about candidates goes in them."""
import html, json, os, re
from urllib.parse import quote

E = lambda s: html.escape(str(s or ""), quote=True)
MADE = "<!-- made by Van Tassel: rewritten or removed each time the site is written -->"
KIND = {"FULL_TIME": "Full time", "PART_TIME": "Part time", "CONTRACTOR": "Contract", "TEMPORARY": "Temporary", "INTERN": "Internship", "VOLUNTEER": "Volunteer", "PER_DIEM": "Per diem"}

CSS = """
body{font-size:17px;line-height:1.55}main,header.top{max-width:760px;margin:0 auto;padding:0 22px}
header.top{padding-top:26px;padding-bottom:26px}header.top a{color:inherit;text-decoration:none;font-weight:600}
main{padding-top:44px;padding-bottom:110px}h1{font-size:clamp(38px,8vw,60px)}h2{font-size:27px;margin:46px 0 12px}
.facts{margin:16px 0 0;color:var(--dim)}.lede{font-size:19px;margin:34px 0 0;white-space:pre-line}
ul{padding-left:20px;margin:0}li{margin:8px 0;padding-left:4px}li::marker{color:var(--edge)}
.jobs{list-style:none;padding:0;margin:44px 0 0;border-top:1px solid var(--line)}.jobs li{margin:0;padding:0;border-bottom:1px solid var(--line)}
.jobs a{display:block;padding:22px 0;color:inherit;text-decoration:none}.jobs b{font:500 27px/1.15 var(--display);display:block}.jobs a:hover b{text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:5px}.jobs span{color:var(--dim)}
.go{display:inline-block;margin-top:46px;background:var(--night);color:var(--bone);text-decoration:none;font-weight:600;padding:15px 26px;border-radius:var(--r)}.go:hover{background:var(--night2)}
.small{color:var(--dim);font-size:15px;margin-top:18px;max-width:62ch}
@media(prefers-color-scheme:dark){.go{background:var(--bone);color:var(--night)}.go:hover{background:#fff}}
"""


def page(b, title, desc, body, ld=None):
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "look.css"), encoding="utf-8") as f:
        css = re.sub(r"--mark:url\(\"[^\"]*\"\)", "--mark:none", f.read())
    j = "" if not ld else '<script type="application/ld+json">%s</script>' % json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c")
    return (f'<!DOCTYPE html>\n<html lang="en"><head>{MADE}<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{E(title)}</title><meta name="description" content="{E(desc)}">'
            f'<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><style>{css}{CSS}</style>{j}</head><body>{body}</body></html>\n')


def where(j):
    s = j.get("place") or ""
    return (f"Remote, {', '.join(j['countries'])}" if j.get("countries") else "Remote") if j.get("remote") else s


def address(j):
    """"Akron, Ohio" is a town and a region. The country has to be there for Google to list the job at all."""
    town, _, region = j["place"].partition(",")
    a = {"@type": "PostalAddress", "addressLocality": town.strip()}
    if region.strip():
        a["addressRegion"] = region.strip()
    if j.get("country"):
        a["addressCountry"] = j["country"]
    return a


def listing(b, j, H):
    """schema.org JobPosting, as Google's job search reads it."""
    p = lambda L: "<ul>%s</ul>" % "".join(f"<li>{E(x)}</li>" for x in L)
    d = f"<p>{E(j.get('about'))}</p><p>What you will do</p>{p(j.get('do', []))}<p>What we need to see</p>{p(m['what'] for m in j['musts'])}"
    if j.get("remote"):
        d += "<p>This job is fully remote" + (f", for people who live in: {E(', '.join(j['countries']))}" if j.get("countries") else "") + ".</p>"
    x = {"@context": "https://schema.org/", "@type": "JobPosting", "title": j["title"], "description": d, "datePosted": j.get("opened") or j["made"],
         "identifier": {"@type": "PropertyValue", "name": b.cfg["name"], "value": j["id"]}, "hiringOrganization": dict({"@type": "Organization", "name": b.cfg["name"]}, **({"sameAs": b.cfg["website"]} if b.cfg.get("website") else {}))}
    if j.get("type"):
        x["employmentType"] = j["type"]
    if j.get("apply_by"):
        end = H.datetime.fromisoformat(j["apply_by"] + "T23:59:59")
        x["validThrough"] = (end.replace(tzinfo=H.ZONE) if H.ZONE else end).isoformat()
    if j.get("remote"):
        x["jobLocationType"] = "TELECOMMUTE"
        if j.get("countries"):
            x["applicantLocationRequirements"] = [{"@type": "Country", "name": c} for c in j["countries"]]
    elif j.get("place"):
        x["jobLocation"] = {"@type": "Place", "address": address(j)}
    if j.get("pay"):
        q = {"@type": "QuantitativeValue", "unitText": j["pay"].get("unit", "YEAR")}
        lo, hi = j["pay"].get("min"), j["pay"].get("max")
        q.update({"minValue": lo, "maxValue": hi} if lo and hi and lo != hi else {"value": lo or hi})
        x["baseSalary"] = {"@type": "MonetaryAmount", "currency": b.cur, "value": q}
    return x


def write(H, b, out):
    L = sorted((j for j in b.jobs.values() if j["status"] == "open" and not (j.get("apply_by") and j["apply_by"] < str(H.today()))), key=lambda j: j["title"])
    to = b.cfg.get("apply")
    if L and not to:
        raise H.Oops("nowhere to apply yet: config apply=jobs@company.com (or a form's https link)")
    os.makedirs(out, exist_ok=True)
    n = b.cfg["name"]
    top = f'<header class="top"><a href="index.html">{E(n)}</a></header>'
    for j in L:
        facts = " · ".join(E(x) for x in (where(j), KIND.get(j.get("type")), H.money(j["pay"], b.cur) if j.get("pay") else None, f"Apply by {H.date.fromisoformat(j['apply_by']):%B} {int(j['apply_by'][8:])}" if j.get("apply_by") else None) if x)
        ul = lambda h, L: f"<h2>{h}</h2><ul>{''.join(f'<li>{E(x)}</li>' for x in L)}</ul>" if L else ""
        if "@" in to and not to.startswith("https://"):
            go = f"mailto:{quote(to, safe='@')}?subject={quote(j['title'])}&body={quote('Hello,' + chr(10) + chr(10) + 'I would like to apply. My resume is attached.' + chr(10) + chr(10))}"
            how = f"Attach your resume. If the button doesn’t open your mail, write to {E(to)} with “{E(j['title'])}” as the subject."
        else:
            go, how = to, ""
        steps = [p["name"] for p in j["plan"]]
        body = (f'{top}<main><h1>{E(j["title"])}</h1><p class="facts">{facts}</p><p class="lede">{E(j.get("about"))}</p>{ul("What you will do", j.get("do"))}{ul("What we need to see", [m["what"] for m in j["musts"]])}'
                f'{ul("Good to have, not required", j.get("good_to_have"))}{ul("What you get", j.get("benefits"))}' + (f'<h2>How we decide</h2><p>Everyone who gets that far has the same {H.many(len(steps), "conversation")}: {E(", ".join(steps))}. We look only at the list above.</p>' if steps else "") +
                f'<a class="go" href="{E(go)}">Apply</a>' + (f'<p class="small">{how}</p>' if how else "") + (f'<p class="small">{E(b.cfg["notice"])}</p>' if b.cfg.get("notice") else "") + "</main>")
        H.put(os.path.join(out, j["id"] + ".html"), page(b, f"{j['title']} at {n}", f"{j['title']}, {where(j)}", body, listing(b, j, H)))
    rows = "".join(f'<li><a href="{E(j["id"])}.html"><b>{E(j["title"])}</b><span>{" · ".join(E(x) for x in (where(j), KIND.get(j.get("type")), H.money(j["pay"], b.cur) if j.get("pay") else None) if x)}</span></a></li>' for j in L)
    H.put(os.path.join(out, "index.html"), page(b, f"Jobs at {n}", f"Open jobs at {n}", f'{top}<main><h1>{"Work with us" if L else "No open jobs right now"}</h1>' + (f'<p class="lede">{E(b.cfg["about"])}</p>' if b.cfg.get("about") else "") + (f'<ul class="jobs">{rows}</ul>' if L else "") + "</main>"))
    keep, gone = {j["id"] + ".html" for j in L} | {"index.html"}, []
    for f in os.listdir(out):
        if f.endswith(".html") and f not in keep:
            with open(os.path.join(out, f), encoding="utf-8", errors="replace") as h:
                if MADE in h.read(400):  # never someone else's page
                    gone.append(f)
    for f in gone:
        os.remove(os.path.join(out, f))
    print(f"Wrote {out}: {H.many(len(L), 'open job')}" + (f". Removed {', '.join(gone)}" if gone else ""))
    print("It holds nothing about candidates, so it can be public. Put the folder on any web host, and replace what is there each time")
