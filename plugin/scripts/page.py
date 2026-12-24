"""Everything on one private page: who is waiting, the board, each person, the numbers. No outside requests."""
import json, os

import place, sample


def write(H, b, out):
    apps = {}
    for x in b.apps.values():
        j, V = b.jobs[x["job"]], b.of(x)
        wait = bool(b.pending(x))
        apps[x["id"]] = {"who": x["who"], "name": b.name(x), "job": x["job"], "stage": x["stage"], "applied": x["applied"], "source": x["source"], "outcome": x["outcome"], "closed": x.get("closed"), "why": x.get("why"), "told": x["told"] or not H.owed(x), "path": x["path"],
                         "days": H.workdays(x["touched"], H.today()), "found": x["found"], "offer": x["offer"], "cur": H.record.coin(b, x["offer"] or {}, j),
                         # nobody reads a colleague's scorecard here while one is still owed
                         "sample": sample.status(b, x), "work": x["sample"].get("found", {}) if sample.on(x) and not sample.shut(b, x) else {},
                         "ivs": [{"name": v["name"], "who": b.team[v["who"]]["name"], "at": "" if v.get("work") else v["at"], "covers": v["covers"], "in": bool(v["cards"]), "card": v["cards"][-1] if v["cards"] and not wait else None} for v in sorted(V, key=lambda v: v["at"])], "wait": wait}
    data = {"name": b.cfg["name"], "today": str(H.today()), "todo": [[k, H.HEADS[k], v] for k, v in H.todo(b).items() if v and k != "set"], "apps": apps, "levels": H.LEVELS,
            "jobs": [{k: j.get(k) for k in ("id", "title", "status", "place", "remote", "musts", "stages", "openings")} for j in b.jobs.values()],
            "people": {i: {"emails": p.get("emails", []), "phone": p.get("phone"), "links": [u for u in p.get("links", []) if u.startswith(("https://", "http://"))], "notes": [dict(n, by=b.team.get(n["by"], {}).get("name", n["by"])) for n in p["notes"]]} for i, p in b.people.items()},
            "numbers": {j: H.numbers(b, [j], "0000") for j in b.jobs}}
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "look.css"), encoding="utf-8") as f:
        css = f.read()
    j = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    esc = b.cfg["name"].replace("&", "&amp;").replace("<", "&lt;")
    h = HTML.replace("%TITLE%", "Hiring at " + esc).replace("%CSS%", css + CSS).replace("%JS%", JS.replace("%DATA%", j))
    H.put(out, h)
    return len(h.encode())


HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>%TITLE%</title><style>%CSS%</style></head>
<body><header class="band"><h1 id="head"></h1><p class="by" id="sub"></p></header><nav id="nav" aria-label="Pages"></nav><main id="main"></main><script>%JS%</script></body></html>
"""

CSS = """
.band .by{margin:10px 0 0;font-size:17px;min-height:1.4em}.band{min-height:156px}
nav{display:flex;gap:4px;padding:0 max(16px,(100% - 1224px)/2);border-bottom:1px solid var(--line);overflow-x:auto;position:sticky;top:0;background:var(--bg);z-index:2}
nav a{padding:14px 13px;color:var(--dim);text-decoration:none;flex:none;font-weight:550;border-bottom:2px solid transparent;white-space:nowrap}nav a[aria-current]{color:var(--ink);border-color:var(--ink)}
main{max-width:1240px;margin:0 auto;padding:34px 20px 90px}main h2{margin:44px 0 6px}main h2:first-child{margin-top:0}h2 small{font:400 16px var(--text);color:var(--dim);margin-left:8px}
.dim{color:var(--dim)}.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,430px),1fr));gap:44px 64px}.two h2{margin:0 0 6px}
.li{display:block;padding:13px 0;border-top:1px solid var(--line);color:inherit;text-decoration:none}a.li:hover b{text-decoration:underline;text-underline-offset:3px}.li b{font-weight:600}.li span{display:block;color:var(--dim)}
.board{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(218px,1fr);gap:22px;overflow-x:auto;padding-bottom:14px;margin-top:20px}.board h3{font:550 15px var(--text);margin:0 0 10px;padding-bottom:9px;border-bottom:1px solid var(--edge);text-transform:capitalize}.board h3 i{font-style:normal;color:var(--dim);font-weight:400;margin-left:6px}
.card{display:block;background:var(--raise);border:1px solid var(--line);border-radius:var(--r);padding:12px 13px;margin-bottom:9px;color:inherit;text-decoration:none}.card:hover{border-color:var(--edge)}.card b{display:block;font-weight:600;margin-bottom:2px}.card span{color:var(--dim);font-size:15px}.card .need{color:var(--hot)}
.m{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,8fr);gap:6px 36px;padding:18px 0;border-top:1px solid var(--line)}.m p{margin:0}.m .q{color:var(--dim);margin-top:3px}.m .r{margin-top:12px}.m .r:first-child{margin-top:0}
.lv{display:inline-flex;gap:3px;margin-right:9px;vertical-align:.09em}.lv i{width:13px;height:6px;border-radius:2px;background:var(--line)}.lv i.on{background:var(--good)}
.fun{display:grid;grid-template-columns:120px minmax(0,1fr) 150px;gap:0 18px;align-items:center;margin-top:12px}.fun>*{padding:7px 0;text-transform:none}.fun .bar{height:20px;padding:0;background:var(--s1);border-radius:0 3px 3px 0;min-width:2px}
.bx{overflow-x:auto}table{border-collapse:collapse;width:100%;max-width:640px;margin-top:8px}th,td{text-align:right;padding:10px 0 10px 18px;border-top:1px solid var(--line);font-variant-numeric:tabular-nums}th:first-child,td:first-child{text-align:left;padding-left:0}th{color:var(--dim);font-weight:500;border:0}
@media(max-width:700px){.m{grid-template-columns:1fr}.fun{grid-template-columns:84px minmax(0,1fr) 92px}.band{min-height:128px}}
@media print{nav{display:none}}
"""

JS = r"""
const D=%DATA%,$=i=>document.getElementById(i),E=s=>String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt()+';'),U=encodeURIComponent,n1=(n,w)=>n+' '+w+(n==1?'':'s');
const day=s=>s?new Date(s.slice(0,10)+'T12:00').toLocaleDateString(undefined,{month:'short',day:'numeric',year:s.slice(0,4)==D.today.slice(0,4)?undefined:'numeric'}):'';
const A=Object.entries(D.apps).map(([id,a])=>({id,...a})),J=Object.fromEntries(D.jobs.map(j=>[j.id,j])),live=D.jobs.filter(j=>['open','paused'].includes(j.status)||A.some(a=>a.job==j.id&&!a.outcome));
const lv=n=>`<span class="lv" role="img" aria-label="${n} of 4">${[1,2,3,4].map(i=>`<i class="${i<=n?'on':''}"></i>`).join('')}</span>`;
const SH={yes:'Shown',partly:'Partly shown',no:'Not shown in their papers'};
const P={
today(){const n=D.todo.filter(t=>!['soon','old','unread','read','book','out'].includes(t[0])).reduce((s,t)=>s+t[2].length,0);return[n?n1(n,'person')
 .replace('persons','people')+(n==1?' is':' are')+' waiting on you':'Nobody is waiting on you',D.name+', '+day(D.today),D.todo.length?`<div class="two">${D.todo.map(([k,h,L])=>`<section><h2>${E(h)}<small>${L.length}</small></h2>${L.map(([t,i])=>{const s=t.indexOf(': ');return`<a class="li" href="#${D.apps[i]?'person/'+U(i):'today'}"><b class="${['complaint','wait','wrote','no','card','offer','back','late','pay'].includes(k)?'need':''}" style="color:inherit">${E(t.slice(0,s))}</b><span>${E(t.slice(s+2).replace(/^./,x=>x.toUpperCase()).replace(/\d{4}-\d\d-\d\d/g,day).replace(/ \([\w-]+\)$/,''))}</span></a>`}).join('')}</section>`).join('')}</div>`:'<p class="dim">Everyone who applied has heard from you.</p>']},
job(i){const j=J[i];if(!j)return P.today();const L=A.filter(a=>a.job==i),O=L.filter(a=>!a.outcome),C=L.filter(a=>a.outcome);
 return[j.title,[j.remote?'Remote':j.place,j.status,n1(L.length,'application')].filter(Boolean).join(', '),`<div class="board">${j.stages.map(s=>{const X=O.filter(a=>a.stage==s.name).sort((a,b)=>a.applied<b.applied?-1:1);return`<div><h3>${E(s.name)}<i>${X.length}</i></h3>${X.map(a=>{const v=a.ivs.filter(v=>!v.in),nx=v.find(v=>v.at.slice(0,10)>=D.today);return`<a class="card" href="#person/${U(a.id)}"><b>${E(a.name)}</b><span class="${!nx&&!a.offer&&a.days>s.days?'need':''}">${a.offer&&a.offer.sent&&!a.offer.answer?'Answer due '+day(a.offer.reply_by):nx?E(nx.name)+' '+day(nx.at):a.ivs.length&&!v.length?'All scorecards in':a.days>s.days?n1(a.days,'day')+' waiting':a.ivs.length?a.ivs.length-v.length+' of '+n1(a.ivs.length,'scorecard'):'Applied '+day(a.applied)}</span></a>`}).join('')}</div>`}).join('')}</div>
 ${C.length?`<h2>Closed<small>${C.length}</small></h2>${C.sort((a,b)=>a.closed<b.closed?1:-1).map(a=>`<a class="li" href="#person/${U(a.id)}"><b>${E(a.name)}</b><span>${E(a.outcome.replace(/^./,x=>x.toUpperCase()))} ${day(a.closed)}${a.why?': '+E(a.why):''}${a.told?'':' <span class="need" style="display:inline">not told</span>'}</span></a>`).join('')}`:''}`]},
person(i){const a=D.apps[i];if(!a)return P.today();const j=J[a.job],p=D.people[a.who],o=a.offer;return[a.name,[j.title,a.outcome||a.stage,'applied '+day(a.applied)+(a.source?' through '+a.source:'')].join(', '),
 `${a.wait&&a.ivs.some(v=>v.in)?`<p class="dim" style="margin-top:0">${a.ivs.filter(v=>v.in).length} of ${n1(a.ivs.length,'scorecard')} in. They open here once everyone has written theirs.</p>`:''}
 ${o&&o.pay?`<h2>Offer</h2><p>${E(new Intl.NumberFormat(undefined,{style:'currency',currency:a.cur,maximumFractionDigits:0}).format(o.pay))} a ${E((o.unit||'year').toLowerCase())}${o.start?', starting '+day(o.start):''}${o.sent?', sent '+day(o.sent):', not sent'}${o.answer?', '+E(o.answer):o.reply_by?', answer by '+day(o.reply_by):''}</p>`:''}
 <h2>What this job needs</h2>${(j.musts||[]).map(m=>{const f=a.found[m.key],R=a.ivs.filter(v=>v.card&&v.card.ratings[m.key]);return`<div class="m"><p><b>${E(m.what)}</b></p><div>${f?`<div class="r"><p>${SH[f.shown]}</p>${f.quote?`<p class="q">“${E(f.quote)}”</p>`:''}</div>`:''}${R.map(v=>{const r=v.card.ratings[m.key];return`<div class="r"><p>${r.score?lv(r.score)+E(D.levels[r.score]):'Not covered'}, ${E(v.who)}</p><p class="q">${E(r.why)}</p></div>`}).join('')}${a.work[m.key]&&a.work[m.key].quote?`<div class="r"><p>In their work sample</p><p class="q">“${E(a.work[m.key].quote)}”</p></div>`:''}${!f&&!R.length&&!(a.work[m.key]||{}).quote?'<p class="dim">Nothing yet</p>':''}</div></div>`}).join('')||'<p class="dim">No musts set for this job yet.</p>'}
 ${a.sample?`<h2>Work sample</h2><p>${E(a.sample.replace(/\d{4}-\d\d-\d\d/g,day).replace(/^./,x=>x.toUpperCase()))}</p>`:''}
 ${a.ivs.length?`<h2>Interviews</h2>${a.ivs.map(v=>`<div class="li"><b>${E(v.name)}, ${E(v.who)}</b><span>${v.at?day(v.at)+' '+E(v.at.slice(11)):'No meeting'}, ${v.card?'would '+(v.card.call=='yes'?'hire':'not hire')+(v.card.note?'. '+E(v.card.note):''):v.in?'scorecard in':'no scorecard yet'}</span></div>`).join('')}`:''}
 ${p.notes.length?`<h2>Notes</h2>${p.notes.slice().reverse().map(n=>`<div class="li"><b>${E(n.by)}, ${day(n.on)}</b><span>${E(n.text)}</span></div>`).join('')}`:''}
 <h2>Reach them</h2><p>${[...p.emails.map(e=>`<a style="color:inherit" href="mailto:${E(e)}">${E(e)}</a>`),E(p.phone),...p.links.map(l=>`<a style="color:inherit" rel="noreferrer" href="${E(l)}">${E(l.replace(/^https?:\/\//,''))}</a>`)].filter(Boolean).join('<br>')||'<span class="dim">No contact details</span>'}</p>`]},
numbers(){return['The numbers','Everyone who has applied',D.jobs.filter(j=>D.numbers[j.id].n).map(j=>{const r=D.numbers[j.id],m=r.stages[0][1]||1;return`<h2>${E(j.title)}<small>${n1(r.n,'application')}${r.hired?', '+r.hired+' hired':''}</small></h2><div class="fun">${r.stages.map(([s,n,d,k])=>`<span>${E(s.replace(/^./,x=>x.toUpperCase()))}</span><span class="bar" style="width:${100*n/m}%"></span><span class="dim">${n}${k>2?', '+n1(d,'day'):''}</span>`).join('')}</div>
 <div class="bx"><table><thead><tr><th>Where from</th><th>Applied</th><th>Past first stage</th><th>Hired</th></tr></thead><tbody>${r.sources.map(s=>`<tr><td>${E(s[0].replace(/^./,x=>x.toUpperCase()))}</td><td>${s[1]}</td><td>${s[2]}</td><td>${s[3]}</td></tr>`).join('')}</tbody></table></div>`}).join('')||'<p class="dim">Nothing to count yet.</p>']}};
function go(){let[p,...r]=location.hash.slice(1).split('/').map(decodeURIComponent);if(!P[p])p='today';const[h,s,b]=P[p](r[0]);$('head').textContent=h;$('sub').textContent=s;$('main').innerHTML=b;const at=p=='person'&&D.apps[r[0]]?'job/'+D.apps[r[0]].job:p=='job'?'job/'+r[0]:p;
$('nav').innerHTML=[['today','Today'],...live.map(j=>['job/'+j.id,j.title]),['numbers','Numbers']].map(([k,v])=>`<a href="#${k.split('/').map(U).join('/')}"${k==at?' aria-current="page"':''}>${E(v)}</a>`).join('');scrollTo(0,0)}
addEventListener('hashchange',go);go();
"""
