"""What a message in the jobs inbox seems to be: its files, which jobs it names, whose application it is, whether it is a pitch.
Only for sorting. Nothing here says anything about how good anyone is."""
import re

import papers

DOCS = (".pdf", ".docx", ".docm", ".doc", ".rtf", ".txt", ".odt", ".pages", ".md", ".html", ".htm")
PICTURES = (".jpg", ".jpeg", ".png", ".heic", ".tif", ".tiff", ".webp", ".bmp")
PROBABLY = "probably not an application"
RESUME = r"resum|résum|(?<![a-z])cv(?![a-z])|curriculum|currículum|lebenslauf|bewerbung"
LETTER = r"cover|letter|motivation|anschreiben|carta|lettre"
PERSONAL = set("""gmail googlemail outlook hotmail live msn passport yahoo ymail rocketmail icloud me mac aol aim proton protonmail pm gmx web mail email btinternet btopenworld btconnect sky talktalk virginmedia
ntlworld blueyonder tiscali plusnet orange wanadoo free laposte sfr neuf bbox numericable t-online freenet arcor libero virgilio alice tin comcast verizon att sbcglobal cox charter spectrum bellsouth earthlink optonline
frontier windstream centurylink juno netzero shaw rogers telus sympatico videotron bigpond optusnet iinet tpg xtra zoho fastmail hey tutanota tuta tutamail yandex qq 163 126 yeah sina sohu naver daum hanmail nate rediffmail uol bol terra ig
seznam centrum wp o2 onet interia op vp telia online telenor telenet skynet ziggo kpnmail kpnplanet planet home hetnet upcmail bluewin hispeed abv ukr posteo mailbox inbox rambler bk list eircom telefonica movistar""".split())

APPLYING = (r"\b(?:apply(?:ing)?|applied|application|applicant|candidate|resume|résumé|cv|cover letter|(?:be |get )?considered|interested in (?:working|(?:the|your|this|a) (?:[\w-]+ ){0,4}(?:job|role|position|opening|opportunity|vacancy|shift))|hire me|are you (?:still )?hiring|(?:taking|need(?:ing)?) (?:more )?(?:people|staff|help)\b|looking for (?:some )?(?:work|a (?:new )?job)|after (?:some|any) work|need (?:a|some) (?:new )?(?:job|work)|my experience"
            r"|years?(?:'|’)? (?:of )?experience|(?:any|open) (?:openings?|positions?|vacanc\w+|jobs?)|join(?:ing)? (?:your|the) (?:team|crew|shop|company)|part of (?:the|your) team|work (?:for|with) you|put my name (?:forward|down)|hat in the ring|help wanted|the (?:opening|vacancy|position|job ad)"
            r"|bewerb\w*|lebenslauf|stellenan\w+|arbeitsstelle|(?:suche|freie) (?:eine? )?(?:arbeit|stelle)\w*|unterlagen|postul\w+|candidature|embauch\w*|recrut\w*|(?:cherche|recherche) (?:un |du )?(?:emploi|travail|poste)|curr[ií]culum|trabajar (?:con|en|para)|(?:busco|buscando) (?:un )?(?:trabajo|empleo)|solicitud|vacantes?|candidatura|lavorare|lavoro|sollicit\w+|vacature)\b")
FEE = r"\bplacement fees?\b|\b(?:our|my|a|the) (?:[\w-]+ ){0,2}fees? (?:is|are|of|would)\b|\bfees? ?(?:of|is|:|at)? ?\d|\d ?(?:%|percent|per cent)(?: \w+){0,3} (?:fee|salary)|terms of business|\bcontingen(?:t|cy) (?:basis|fee|search)"
AGENCY = FEE + r"|\bour (?:client|candidate|candidates)\b|\bmy (?:client|candidate|candidates)\b|staffing solutions|\b(?:we are|we're|i'm|i am|i run|i work|calling|writing|here) (?:(?:for|at|with|from|in) )?(?:[\w&]+[ ,]+){0,4}(?:staffing|recruit(?:ing|ment)|employment) (?:agency|firm|partner|consult\w+|company|business)|\bi(?:'m| am) a recruiter\b|on behalf of (?:a|my|our) (?:client|candidate)|talent (?:pool|pipeline) of"
HELPER = r"\bjob ?cent(?:re|er)|\bwork coach|employment (?:support|advis\w+|specialist)|\b(?:support|social|case|key) ?worker|careers? (?:advis\w+|service)|probation|job coach|workforce (?:center|development)|rehabilitation|resettlement|pôle emploi|france travail|jobcoach|arbeitsagentur"
KIN = r"(?:son|daughter|wife|husband|partner|brother|sister|friend|mother|mum|mom|father|dad|nephew|niece|cousin|neighbou?r|boyfriend|girlfriend|grandson|granddaughter|colleague|student|roommate|flatmate|kid|child)"
OTHERS = (rf"\bmy (?:\w+ )?{KIN}(?:,? (?-i:[A-Z])[\w'-]+){{0,3}},? (?:and (?:I|me) (?:\w+ ){{0,2}}(?:apply|applying|want|would|looking|interested|both)\b|(?:would|wants?|wishes|needs?|hopes|has (?:no|applied|asked)|can|is (?:looking|applying|interested|keen|hoping|after|seeking|\d\d))\b)|\b(?:job|work|something|resume|résumé|cv|application|writing|asking|applying|position) (?:for|of|to \w+ for) my (?:\w+ )?{KIN}\b(?!'s (?:shop|bakery|business|company))|\b(?:i and|me and) my {KIN} (?:\w+ ){{0,2}}(?:apply|want|would|both)\b|\bboth (?:our |of our |the )?(?:resumes|résumés|cvs|applications)\b|\bboth of us\b"
          rf"|\b(?:his|her|their|our) (?:resumes?|résumés?|cvs?|applications?)\b|\bon behalf of (?!the\b)|\b(?:writing|applying|asking) for (?:him|her|my|someone|a friend)\b|\bmi (?:hij[oa]|marido|mujer|esposa|esposo|herman[oa]|amig[oa]) (?:quiere|busca)|\bmein(?:e)? (?:sohn|tochter|mann|frau|bruder|schwester|freund(?:in)?) (?:möchte|sucht|will)|\b(?:mon|ma) (?:fils|fille|mari|femme|frère|sœur|soeur|ami|amie) (?:cherche|voudrait|souhaite)")
REFERS = rf"\bmy (?:\w+ )?{KIN}\b|\b(?:candidate|applicant|resume|résumé|cv|applied|application)\b|\b(?:he|she|they)(?:'s|'re| is| are| would| wants?)\b.{{0,60}}\b(?:job|interested|apply|looking)|\bknows? (?:someone|somebody)|\bsomeone (?:who|came|called|dropped)"
CERTAIN = r"\b(?:(?:book|schedule|request|see|watch) (?:a|your|our) (?:free |quick |short )*demo|free trial|start your trial|unsubscribe|seo (?:services|audit)|rank (?:higher|first) on google)\b"
LISTY = r"\bunsubscribe\b|view (?:this (?:e-?mail|message) )?in (?:your|a) browser|manage (?:your )?(?:e-?mail )?preferences|newsletter abbestellen|vom newsletter abmelden|se désabonner|désinscri|darse de baja"
PITCH = CERTAIN + r"|\b(?:your|our|this|attached|the|an?) (?:\w+ )?invoice\b|\binvoice (?:no|number|#|attached|is|for)|\bpurchase order|\b(?:payment|account) (?:is )?(?:due|overdue|reminder)|\bremittance|\b(?:our|new) (?:price ?list|catalogue|catalog|brochure)|\bour (?:platform|software|solutions?|services|products?|prices|range|offer(?:s|ing)?)\b|\bwe (?:help|offer|supply|provide|sell|deliver) |\b\d+ ?% off\b|\bspecial (?:offer|price)|\bdiscount|\bwebinar|\bsponsor(?:ship)?\b|\bquotation\b|\border (?:confirmation|number|no\b)|\brechnung\b|\bfactur[ae]\b|\bpartnership\b"
PITCHY = r"(?i)\b(?:invoices?|inv[-_ ]?\d+|receipt|statement|remittance|quote|quotation|purchase order|p\.?o\.? \d+|rechnung|facture|factura|price ?list|catalogue|catalog|brochure|order (?:confirmation|\w*\d+))\b"
ROBOT = r"^(?:no[-_.]?reply|do[-_.]?not[-_.]?reply|notif\w*|billing|invoices?|accounts?|newsletters?|marketing|sales|offers|receipts?|mailer-daemon|postmaster)\b"
ASKS = r"\b(?:what|when|where|how|which|who|why|is|are|do|does|did|can|could|would|will|may|should|shall|have|has)\b"
WANTS_TO_KNOW = r"\b(?:let me know|tell me|like to know|wondering|wanted to ask|please confirm)\b[^.?!\n]{0,100}\b(?:pay|pays|paid|salary|wages?|hours|start|starts|shifts?|visa|sponsor\w*|parking|remote|deadline|accessible|interview)\b"
ARRANGE = r"\b(?:need|require|book|arrange|request|appreciate)\b[^.?!\n]{0,60}\b(?:interpreter|step[- ]free|wheelchair|ramp|ground floor|large print|caption\w*|extra time|accommodations?|adjustments?)\b"  # asked for once, in the first mail, and easily lost
JOBWORD = r"(?:jobs?|roles?|positions?|vacanc(?:y|ies)|openings?|posts?|work)"
WANTING = rf"\b(?:appl\w+|interested|consider\w*|{JOBWORD}|both|either|as well|also|too|opportunit\w+)\b"


def names_in(p, s):
    return bool(re.search(p, s, re.I))


def personal(d):
    """A mail provider's domain, in whatever country: hotmail.co.uk, gmx.at."""
    L = d.lower().split(".")
    return (L[-3] if len(L) > 2 and L[-2] in ("co", "com", "net", "org", "ne", "or") else L[-2] if len(L) > 1 else d) in PERSONAL


def decor(f):
    """A logo or a stamp in somebody's signature."""
    return names_in(r"^(?:image\d*|img\d{0,3}|logo\w*|\w*[-_ ]?logo|signature|icon\w*|banner|facebook|twitter|linkedin|instagram|x|outlook-\w+|spacer|att\d+|unnamed|smime|pgp\w*|~\w*)\.\w+$", f) or f.lower().endswith((".ics", ".vcf", ".p7s", ".asc", ".gif", ".sig"))


def fetched(n, files):
    """Is this attachment among the files, perhaps with its name cleaned up on the way?"""
    bare = lambda s: re.sub(r"[\W_]", "", s.replace("\\", "/").split("/")[-1].lower())
    return any(f == n or bare(f) == bare(n) for f, _ in files)


def sift(files):
    """(files whose words can be read here, files that can't be used, without the logos)."""
    docs = [(f, raw) for f, raw in files if f.lower().endswith(DOCS) and len(raw) > 20 and not decor(f)]
    return docs, [(f, raw) for f, raw in files if (f, raw) not in docs and not decor(f)]


# ---------------------------------------------------------------- which jobs

def fuse(s):
    return re.sub(r"(?i)\b(co|re|pre)[-‐‑](?=[a-z])", r"\1", str(s))


def jobs_named(b, fold, subject, body):
    """(the jobs it names, whether it may mean more of them than that). Only one job and no more is certain."""
    F, J = lambda s: " " + fold(fuse(s)) + " ", list(b.jobs.values())
    titles = {}
    for j in J:
        for t in {F(j["title"]), F(j["id"])}:
            titles.setdefault(t, []).append(j)

    def exact(hay):
        out = []
        for t in sorted(titles, key=len, reverse=True):  # "Senior Baker" is not also "Baker"
            if t in hay and t.strip():
                L = [j for j in titles[t] if j["status"] in ("open", "paused", "draft")] or titles[t]
                out += [j["id"] for j in L if j["id"] not in out]
                hay = hay.replace(t, " # ")
        return out
    was = r"(?i)\b(?:(?<!apply )(?<!applying )(?<!work )as|was|been|am|former|trained|qualified) (?:an? |the )?(?:[\w-]+ )?"
    parts = [F(x) for x in re.split(r"[.!?\n]+(?=\s|$)", body[:3000])]
    first, wants = exact(F(subject)), exact(" ".join(re.sub(was + r"(?=%s)" % "|".join(sorted((re.escape(t.strip()) for t in titles if t.strip()), key=len, reverse=True)), "# # ", p) + " . " for p in parts if re.search(WANTING, p)) if titles else "")
    any_ = exact(" . ".join(parts))
    L = list(dict.fromkeys(first + wants)) or any_
    live = [j for j in J if j["status"] in ("open", "paused", "draft")]
    several = re.search(rf"(?i)\b(both|all|either|any)(?: of)?(?: (?:the|your|these|those|two|three|open|current|other|of))* (?:jobs|roles|positions|vacanc\w+|openings|posts|job|role|position|opening)\b|\b(?:two|three|several|other) (?:of )?(?:your |the )?(?:jobs|roles|positions|vacancies|openings)\b", subject + "\n" + body[:3000])
    if not L:
        L = near_title(F, live, subject, body)
    elif first:  # "Driver or Baker", where one is called Part-time Driver, or "Baker (nights)" where there is a Night Baker too
        rest = F(subject)
        for t in sorted((t for j in first for t in (F(b.jobs[j]["title"]), F(j)) if t.strip()), key=len, reverse=True):
            rest = rest.replace(t, " # ")
        L += [j for j in near_title(F, live, rest, "") + near_title(F, live, subject, "", False) if j not in L]
    if several and len(live) > 1 and (len(L) != 1 or several[1] and several[1].lower() in ("both", "all") or "other" in several[0].lower()):
        return (L if len(L) > 1 or not several[1] or several[1].lower() not in ("both", "all") else [j["id"] for j in live][:6]), True
    return L, len(L) > 1


def near_title(F, live, subject, body, head=True):
    """ "driver job" for Part-time Driver: the last word of a title, or two of its words, where a job is spoken of."""
    core = lambda s: [w.rstrip("s") for w in F(s).split() if w.rstrip("s") not in ("the", "a", "an", "of", "and", "for", "job", "role", "position", "application", "part", "full", "time", "fulltime", "parttime", "temporary", "weekend", "m", "f", "d", "w")]
    say = [" ".join(core(subject))]
    for m in re.finditer(rf"(?=\b((?:\w+ ){{1,4}}){JOBWORD}\b)|\b(?:{JOBWORD}|apply|applying|application) (?:as|for|of) ((?:\w+ ){{1,5}})", F(body[:3000])):
        say.append(" ".join(core(m[1] or m[2])))
    for enough in (lambda T, W: len(set(T) & W) >= max(2, min(2, len(T))), lambda T, W: head and bool(T) and T[-1] in W):
        hit = [j["id"] for j in live if any(enough(core(j["title"]), set(w.split())) for w in say)]
        if hit:
            return hit
    return []


# ---------------------------------------------------------------- whose application

DULL = set("""resume resumes cv curriculum vitae lebenslauf bewerbung cover letter application applicant candidate profile summary personal professional career contact details objective experience work employment history education skills
about me my new final updated update current latest version copy draft signed scan scanned doc document file page pdf word the and for of in to a an job role position jan feb mar apr may jun jul aug sep oct nov dec january february march april june july august
september october november december english spanish french german norwegian portfolio reference references certificate certificates transcript head senior junior lead chief assistant associate manager director engineer developer designer analyst
accountant consultant coordinator administrator supervisor officer specialist technician operator driver baker chef cook waiter server bartender barista cashier teacher tutor nurse carer cleaner clerk sales customer service support marketing
operations project product software data finance human resources office general warehouse delivery retail store shop kitchen night day shift team street road avenue city county new york london oslo berlin paris madrid los angeles san francisco united kingdom states
key core statement qualified registered certified experienced skilled hard working dear sir madam hello hi private confidential recipe menu photo picture image img untitled template indeed linkedin""".split())


def a_persons(s):
    """The name in a line or a file's name, if it is one and nothing else."""
    s = re.sub(r"(?<=[a-zà-ÿ])(?=[A-ZÀ-Þ])", " ", re.sub(r"\.\w{1,5}$", "", s))
    L = [w for w in re.split(r"[\s_.\-–()\[\],+]+", s) if w and not re.search(r"\d", w)]
    L = [w for w in L if papers.bare(w).lower() not in DULL]
    return " ".join(L) if 2 <= len(L) <= 4 and all(re.fullmatch(r"[^\W\d_](?:[^\W\d_]|['’])+", w) and w[0].isupper() for w in L) else ""


def someone_else(fold, b, name, addr, f, t):
    """The name on a resume, if it is plainly not the name of who sent it."""
    mine = fold(papers.bare(name)).split()
    if len(mine) < 2 or "@" in name or addr and addr in t.lower():
        return ""
    top = [l for l in t[:2000].split("\n") if l.strip()][:3]
    if any(w in fold(papers.bare(" ".join(top))).split() for w in mine[:-1]):
        return ""
    for s in top[:1] + [f]:
        if fold(s) in {fold(j["title"]) for j in b.jobs.values()}:
            continue
        n = a_persons(s) if len(s) < 60 or s == f else ""
        L = fold(papers.bare(n)).split()
        if L:
            near = lambda x, y: x == y or 1 in (len(x), len(y)) and x[0] == y[0] or min(len(x), len(y)) >= 3 and x[:3] == y[:3]
            return "" if any(near(x, y) for x in L[:-1] for y in mine[:-1]) or set(L) & set(mine[:-1]) else n
    return ""


# ---------------------------------------------------------------- forms and job boards

def fields(t):
    """(name, address) out of a form that was mailed: "Name: ...", "Email: ..."."""
    g = lambda p: (re.search(rf"(?im)^[>*\s]*(?:{p})[*]*\s*(?:[:=]|\n)[*\s]*(\S[^\n]*?)[*\s]*$", t) or ["", ""])[1]
    n = g(r"(?:your |full |applicant'?s? |candidate'?s? )?name|nombre|nom|name und vorname") or " ".join(x for x in (g("first name|vorname|prénom"), g("last name|surname|family name|nachname")) if x)
    a = re.search(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+", g(r"(?:your )?e-?mail(?: address)?|correo(?: electrónico)?|courriel|reply to"))
    return ("" if "@" in n else n[:100]), a[0].lower() if a else ""


CAP = r"[^\W\d_a-zß-öø-ÿ]"
NAME = rf"({CAP}[\w'’.-]* (?:(?:{CAP}[\w'’.-]*|de|da|dos|del|la|le|van|von|der|den|bin|al|el) ){{0,3}}{CAP}[\w'’-]*)"


def applicant(fold, b, subject, body):
    """The name a job board or form gives in its notice."""
    titles = {fold(j["title"]) for j in b.jobs.values()}
    for p, t in ((rf"^\W*(?:[Nn]ew (?:application|applicant|candidate):? )?{NAME} (?:has |just |has just |is )?(?:applied|interested in|sent (?:you )?(?:an? )?application)\b", subject), (rf"\b(?:from|by) {NAME}\s*$", subject), (rf":\s*{NAME}\s*$", subject), (rf"(?m)^\W*{NAME} (?:has |just |has just )?applied\b", body)):
        m = re.search(p, t)
        if m and m[1][0].isupper() and fold(m[1]) not in titles and not any(fold(m[1]).startswith(x + " ") for x in titles) and not names_in(r"\b(?:candidates?|applicants?|applications?|new|someone)\b", m[1]):
            return m[1]
    return fields(body)[0]


def notice(fold, n, a, subject, body):
    """Mail from a job board or form this doesn't know by name."""
    host = a.split("@")[-1]
    if not (re.search(ROBOT + r"|^(?:forms?|form-\w+|jobs?|jobs?-\w+|alerts?|mailer|wordpress|system|applications?)\b", a) or fold(n) and " " not in fold(n) and fold(n) in host):
        return ""
    return (n or host) if names_in(r"\bnew .{0,20}(?:applica|candidate|submission|response|entry)|\bapplied (?:to|for)\b|form submission|\bapplication (?:received|from|for)\b", subject + "\n" + body[:500]) else ""


# ---------------------------------------------------------------- what they ask

def question(t):
    """What somebody asks in their first message, in their own words, so that it gets an answer."""
    out = []
    for s in re.findall(r"[^.?!\n]+(?:\n[^.?!\n]+)*\?|[^.?!\n]*(?:\n[^.?!\n]+)*[.!]?", t[:4000]):
        s = " ".join(s.split())
        if s.endswith("?") and names_in(ASKS, s) and not names_in(r"^(?:how are you|(?:looking for|need(?:ing)?|want) an?\b|why (?:me|am i|should you)\b|are you looking for)", s) or names_in(WANTS_TO_KNOW, s) or names_in(ARRANGE, s):
            out.append(s)
    return out
