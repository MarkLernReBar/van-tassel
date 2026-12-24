"""The careers pages: one for the list, one for each open job, ready for any web host. Nothing about candidates goes in them."""
import html, json, os, re
import place, reach

E = lambda s: html.escape(str(s or ""), quote=True)
MADE, H = reach.MADE, None  # H is hire.py, set by write
KIND = {"FULL_TIME": "Full time", "PART_TIME": "Part time", "CONTRACTOR": "Contract", "TEMPORARY": "Temporary", "INTERN": "Internship", "VOLUNTEER": "Volunteer", "PER_DIEM": "Per diem"}

CSS = """
body{font-size:17px;line-height:1.55}main,header.top{max-width:760px;margin:0 auto;padding:0 22px}
header.top{display:flex;flex-wrap:wrap;gap:4px 24px;justify-content:space-between;padding-top:18px;padding-bottom:18px}header.top a{color:inherit;text-decoration:none;font-weight:600;padding:8px 0}header.top a+a{font-weight:400;color:var(--dim)}header.top a:hover{text-decoration:underline;text-underline-offset:4px}
main{padding-top:40px;padding-bottom:96px}main a:not(.go){color:inherit;text-underline-offset:4px;text-decoration-thickness:1px}h1{font-size:clamp(38px,8vw,60px)}h2{font-size:27px;margin:44px 0 12px}
.facts{list-style:none;padding:0;margin:18px 0 0;display:flex;flex-wrap:wrap;gap:2px 26px;color:var(--dim)}.facts li{margin:0;padding:0}.facts .pay{color:var(--ink);font-weight:600}
.lede{font-size:19px;margin:30px 0 0;white-space:pre-line;max-width:62ch}.up{margin:22px 0 0}.up a{display:inline-block;padding:8px 0}
main p,main li{max-width:66ch}ul,ol{padding-left:22px;margin:0}li{margin:8px 0;padding-left:4px}li::marker{color:var(--dim)}
.jobs{list-style:none;padding:0;margin:40px 0 0;border-top:1px solid var(--line)}.jobs li{max-width:none;margin:0;padding:0;border-bottom:1px solid var(--line)}
main .jobs a{display:block;padding:22px 0;text-decoration:none}.jobs b{font:500 27px/1.15 var(--display);display:block;margin-bottom:4px}.jobs a:hover b{text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:5px}.jobs span{color:var(--dim);word-spacing:.08em}
.apply{margin-top:52px;border-top:1px solid var(--line)}.apply h2{margin-top:36px}.go{display:inline-block;margin-top:28px;background:var(--night);color:var(--bone);text-decoration:none;font-weight:600;padding:15px 30px;border-radius:var(--r)}.go:hover{background:var(--night2)}
.small{color:var(--dim);font-size:15px;margin:18px 0 0}.paper{display:none}
@media(max-width:560px){main{padding-top:20px;padding-bottom:64px}.facts{display:block}.facts li{margin:3px 0}.go{display:block;text-align:center}}
@media(prefers-color-scheme:dark){.go{background:var(--bone);color:var(--night)}.go:hover{background:#fff}}
@media print{@page{margin:15mm 17mm}:root:root{color-scheme:light;--bg:#fff;--ink:#000;--dim:#333;--line:#999}body{font-size:10.5pt;line-height:1.36}main,header.top{max-width:none;padding:0}main p,main li{max-width:none}main{padding-top:4mm}h1{font-size:28pt}h2{font-size:14pt;margin:5mm 0 1.5mm;break-after:avoid}.facts{display:flex}.lede{font-size:12pt;margin-top:4mm}li{margin:.7mm 0;break-inside:avoid}.apply{margin-top:5mm}.apply h2{margin-top:4mm}.go,.up,.screen,header.top a+a{display:none}.paper{display:block}.small{font-size:9pt;margin-top:3mm}}
"""

# Someone who came by a link that says where it was put keeps that with them: on to the next page, and into the mail or the
# form, where they can see it and change it. Nothing is stored, and nobody is told.
CARRY = """(function(){var p=new URLSearchParams(location.search),f=p.get("from")||"";if(/google_jobs/.test(p.get("utm_source")||""))f="google";f=f.toLowerCase().replace(/[^a-z0-9 -]/g,"").slice(0,30);if(!f)return;
var n=%s[f]||f.replace(/-/g," ");document.querySelectorAll("a[data-with]").forEach(function(a){a.href=a.getAttribute("data-with").replace("FROMHERE",encodeURIComponent(n))});
document.querySelectorAll("a[data-on]").forEach(function(a){a.href=a.getAttribute("href")+"?from="+encodeURIComponent(f)})})()""" % json.dumps(reach.FROM)


def page(b, title, desc, body, ld=None, at=""):
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "look.css"), encoding="utf-8") as f:
        css = re.sub(r"--mark:url\(\"[^\"]*\"\)", "--mark:none", f.read())
    if not re.search("[\u0100-\u02ba\u1e00-\u1eff\u20a0-\u20ab\u20ad-\u20c0]", title + body):  # most pages don't need the letters of other alphabets
        css = "\n".join(l for l in css.split("\n") if not (l.startswith("@font-face") and "U+100-2BA" in l[:200]))
    j = "" if not ld else '<script type="application/ld+json">%s</script>' % json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c")
    own = f'<link rel="canonical" href="{E(b.cfg["site"] + "/" + at)}"><meta property="og:url" content="{E(b.cfg["site"] + "/" + at)}">' if b.cfg.get("site") else ""
    return (f'<!DOCTYPE html>\n<html lang="en"><head>{MADE}<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{E(title)}</title><meta name="description" content="{E(desc)}">{own}'
            f'<meta property="og:type" content="website"><meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><style>{css}{CSS}</style>{j}</head><body>{body}<script>{CARRY}</script></body></html>\n')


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


def whole(b, j):
    """All that the page says about the job, for those who copy it."""
    p = lambda h, L: f"<p>{h}</p><ul>{''.join(f'<li>{E(x)}</li>' for x in L)}</ul>" if L else ""
    d = f"<p>{E(j.get('about'))}</p>{p('What you will do', j.get('do'))}{p('What we need to see', [m['what'] for m in j['musts']])}{p('Good to have, not required', j.get('good_to_have'))}"
    if j.get("pay"):
        d += f"<p>Pay: {E(H.money(j['pay'], place.cur(b, j)))}</p>"
    d += p("What you get", j.get("benefits"))
    if j.get("remote"):
        d += "<p>This job is fully remote" + (f", for people who live in: {E(', '.join(j['countries']))}" if j.get("countries") else "") + ".</p>"
    return d


def listing(b, j):
    """schema.org JobPosting, as Google's job search reads it."""
    d = whole(b, j)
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
        x["baseSalary"] = {"@type": "MonetaryAmount", "currency": place.cur(b, j), "value": q}
    return x


def facts(b, j):
    return [x for x in (where(j), KIND.get(j.get("type")), H.money(j["pay"], place.cur(b, j)) if j.get("pay") else None, f"Apply by {place.said(j['apply_by'], place.of(j))}" if j.get("apply_by") else None) if x]


def write(h, b, out):
    global H
    H = h
    L = sorted((j for j in b.jobs.values() if j["status"] == "open" and not (j.get("apply_by") and j["apply_by"] < str(H.today()))), key=lambda j: j["title"])
    if not all(j.get("apply") or b.cfg.get("apply") for j in L):
        raise H.Oops("nowhere to apply yet: config apply=jobs@company.com (or a form's https link)")
    os.makedirs(out, exist_ok=True)
    n = b.cfg["name"]
    top = lambda more: f'<header class="top"><a href="index.html" data-on>{E(n)}</a>{more}</header>'
    for j in L:
        cv = place.cv(place.of(j))
        F, pay, to = facts(b, j), H.money(j["pay"], place.cur(b, j)) if j.get("pay") else None, j.get("apply") or b.cfg["apply"]
        ul = lambda h, L, t="ul": f"<h2>{h}</h2><{t}>{''.join(f'<li>{E(x)}</li>' for x in L)}</{t}>" if L else ""
        ask, form = [q["ask"] for q in j.get("questions") or []], to.startswith("https://")
        go = (lambda src: reach.link(to, j, src)) if form else (lambda src: reach.mail(to, j, src))
        how = "" if form else f"<p class=\"small screen\">Attach your {cv}. If the button doesn’t open your mail, write to {E(to)} with “{E(j['title'])}” as the subject{', and answer the questions above' if ask else ''}.</p>"
        steps = [p["name"] for p in j["plan"]]
        body = (f'{top("<a href=index.html data-on>All jobs</a>")}<main><h1>{E(j["title"])}</h1><ul class="facts">{"".join(f"""<li{" class=pay" if x == pay else ""}>{E(x)}</li>""" for x in F)}</ul><p class="up"><a href="#apply">How to apply</a></p><p class="lede">{E(j.get("about"))}</p>{ul("What you will do", j.get("do"))}{ul("What we need to see", [m["what"] for m in j["musts"]])}'
                f'{ul("Good to have, not required", j.get("good_to_have"))}{ul("What you get", j.get("benefits"))}' + (f'<h2>How we decide</h2><p>Everyone who gets that far has the same {H.many(len(steps), "conversation") if len(steps) > 1 else "conversation"}: {E(", ".join(steps))}. We look only at the list above.</p>' if steps else "") +
                '<section class="apply" id="apply" aria-labelledby="how"><h2 id="how">How to apply</h2>' + (f"<p>{'The form asks you to answer' if form else 'In your email, answer'} {'this' if len(ask) == 1 else 'these'}, in your own words:</p><ol>{''.join(f'<li>{E(x)}</li>' for x in ask)}</ol>" if ask else "") +
                f'<a class="go" href="{E(go("careers page" if form else ""))}" data-with="{E(go("FROMHERE"))}">{"Open the form" if form else "Apply by email"}</a>{how}' + f'<p class="small paper">{E("Apply at " + reach.bare(to) if form else f"Send your {cv} to " + to + ", with “" + j["title"] + "” as the subject")}{E(". This page: " + b.cfg["site"] + "/" + j["id"] + ".html") if b.cfg.get("site") else ""}</p>' +
                (f'<p class="small">{E(b.cfg["notice"])}</p>' if b.cfg.get("notice") else "") + "</section></main>")
        H.put(os.path.join(out, j["id"] + ".html"), page(b, f"{j['title']} at {n}", ", ".join([j["title"]] + F), body, listing(b, j), j["id"] + ".html"))
    rows = "".join(f'<li><a href="{E(j["id"])}.html" data-on><b>{E(j["title"])}</b><span>{E(" · ".join(facts(b, j)))}</span></a></li>' for j in L)
    H.put(os.path.join(out, "index.html"), page(b, f"Jobs at {n}", f"Open jobs at {n}", f'{top("")}<main><h1>{"Work with us" if L else "No open jobs right now"}</h1>' + (f'<p class="lede">{E(b.cfg["about"])}</p>' if b.cfg.get("about") else "") + (f'<ul class="jobs">{rows}</ul>' if L else "") + "</main>", at="index.html"))
    keep, gone = {j["id"] + ".html" for j in L} | {"index.html"}, []
    for f in os.listdir(out):
        if f.endswith(".html") and f not in keep:
            with open(os.path.join(out, f), encoding="utf-8", errors="replace") as h:
                if MADE in h.read(400):  # never someone else's page
                    gone.append(f)
    for f in gone:
        os.remove(os.path.join(out, f))
    print(f"Wrote {out}: {H.many(len(L), 'open job')}" + (f". Removed {', '.join(gone)}" if gone else ""))
    for j in L:
        for g in place.pay_gaps(b, j):
            print(f"CHECK {j['title']}: {g}")
    print("It holds nothing about candidates, so it can be public. Put the folder on any web host, and replace what is there each time")
    for l in reach.write(H, b, out, L, lambda j: facts(b, j), whole):
        print(l)
