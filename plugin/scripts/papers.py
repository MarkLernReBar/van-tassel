"""Text out of the files candidates send, and the checks made on that text. Standard library only, no network."""
import html, os, re, shutil, subprocess, unicodedata, zipfile
from xml.etree import ElementTree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
BIG = 60 * 1024 * 1024
MONTHS = r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"


def _docx(path, Err):
    try:
        with zipfile.ZipFile(path) as z:
            if sum(i.file_size for i in z.infolist()) > BIG:
                raise Err("that Word file is too big to read here")
            names = [n for n in z.namelist() if re.fullmatch(r"word/(document|header\d*|footer\d*)\.xml", n)]
            if "word/document.xml" not in names:
                raise Err("that isn't a Word document")
            out = []
            # the header first: that is where many people put their name and phone number
            for n in sorted(names, key=lambda n: (not n.startswith("word/header"), n.startswith("word/footer"))):
                raw = z.read(n)
                if b"<!DOCTYPE" in raw:
                    raise Err("that Word file holds something it shouldn't; ask for a PDF")
                for p in ElementTree.fromstring(raw).iter(W + "p"):
                    out.append("".join("\t" if e.tag == W + "tab" else "\n" if e.tag in (W + "br", W + "cr") else e.text or ""
                                       for e in p.iter() if e.tag in (W + "t", W + "tab", W + "br", W + "cr")))
            return "\n".join(out)
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, RuntimeError):
        raise Err("that Word file is damaged or has a password; ask for a PDF")


def text_of(path, Err):
    """The text of a resume or letter. Raises Err with what to do when it can't be read here."""
    path = os.path.abspath(path)
    try:
        with open(path, "rb") as f:
            raw = f.read(BIG + 1)
    except (FileNotFoundError, IsADirectoryError):
        raise Err(f"no file at {path}")
    if len(raw) > BIG:
        raise Err("that file is over 60 MB")
    if raw[:5] == b"%PDF-":
        tool = shutil.which("pdftotext")
        t = ""
        if tool:
            try:
                r = subprocess.run([tool, "-enc", "UTF-8", path, "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60)
                t = r.stdout.decode("utf-8", "replace")
            except (OSError, subprocess.TimeoutExpired):
                pass
        if len(re.findall(r"\w", t)) < 40:
            raise Err("can't get the words out of that PDF here. Read it yourself, write every word of it as it stands to a .txt file, and pass that with --text")
    elif raw[:4] == b"PK\x03\x04":
        t = _docx(path, Err)
    elif raw[:5] == b"{\\rtf" or raw[:4] == b"\xd0\xcf\x11\xe0" or b"\x00" in raw[:4000] and raw[:2] not in (b"\xff\xfe", b"\xfe\xff"):
        raise Err("can't read that kind of file here. Ask for a PDF or Word file, or read it yourself, write its words to a .txt file, and pass that with --text")
    else:
        if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
            t = raw.decode("utf-16", "replace")
        else:
            try:
                t = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                t = raw.decode("cp1252", "replace")
        if re.match(r"\s*<(!doctype|html)", t, re.I):
            t = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
            t = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"(?i)<(br|/p|/div|/li|/h\d)[^>]*>", "\n", t)))
    return tidy(t)


def tidy(t):
    t = unicodedata.normalize("NFC", t.replace("\r\n", "\n").replace("\r", "\n").replace("\f", "\n"))
    t = "".join(c for c in t if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf", "Co", "Cs"))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(x.rstrip() for x in t.split("\n"))).strip()


# ---------------------------------------------------------------- was it really there?

def flat(s):
    s = unicodedata.normalize("NFKC", str(s)).lower()
    s = re.sub(r"(\w)[-\u00ad\u2010\u2011]\n\s*(\w)", r"\1\2", s)          # a word broken over two lines
    s = re.sub(r"[’‘']", "", s)
    return " ".join(re.findall(r"[\w$€£%+#]+", s))


def said(quote, text):
    """Is this quote in the text, word for word? "..." may skip words, in order."""
    parts = [flat(p) for p in re.split(r"\.\.\.|…", str(quote))]
    parts = [p for p in parts if p]
    if not parts or sum(len(p) for p in parts) < 3:
        return False
    t, at = f" {flat(text)} ", 0
    for p in parts:
        i = t.find(f" {p} ", at)
        if i < 0:
            return False
        at = i + len(p) + 1
    return True


# ---------------------------------------------------------------- reading without knowing who

PLAIN = dict(zip("łŁøØđĐðÐħĦıİæÆœŒßþÞ", "lLoOdDdDhHiIaAoOstT"))


def bare(s):
    """Letters without their accents, each still in its own place."""
    return "".join(PLAIN.get(c) or (unicodedata.normalize("NFKD", c)[0] if c.isalpha() else c) for c in s)


def no_names(t, names):
    """Covers each part of a name as a name is written ("Will" goes, "will" stays): with or without its accents, in capitals,
    with its letters spaced out, or run together as in a file or account name."""
    t = unicodedata.normalize("NFC", t)
    P, firsts = [], set()
    for n in names:
        W = [w for w in re.findall(r"[^\W\d_]+(?:['’`][^\W\d_]+)*", bare(unicodedata.normalize("NFC", n)))]
        firsts |= {w[0].upper() for w in W}
        W = [w for w in W if len(w) > 1]
        if len(W) > 1:
            a, z = re.escape(W[0]), re.escape(W[-1])
            P += [rf"(?i:(?<![^\W_])(?:{a}[._-]?{z}|{z}[._-]?{a})(?![^\W\d_]))", r"(?<!\w)" + r"[ \t]+".join(c for w in W for c in w.upper() if c.isalpha()) + r"(?!\w)"]
            for w in {x + y for x, y in zip(W, W[1:])}:  # Anna-Lena is Annalena on some papers
                P += [rf"(?<!\w)(?:{re.escape(w.capitalize())}|{re.escape(w.upper())}|{re.escape(w)})(?!\w)"]
        for w in sorted(W, key=len, reverse=True):
            q = lambda x: re.sub(r"['’`]", "['’`]?", re.escape(x))
            P += [rf"(?<!\w)(?:{q(w)}|{q(w.upper())}|{q(w.capitalize())})(?!\w)"]
            if len(w) > 2 and w.isalpha():
                P += [r"(?<!\w)" + r"[ \t]".join(w.upper()) + r"(?!\w)"]
    if not P:
        return t
    out, at = [], 0
    for m in re.finditer("|".join(P), bare(t)):
        out += [t[at:m.start()], "[name]"]
        at = m.end()
    t = "".join(out) + t[at:]
    t = re.sub(r"\[name\](?:(?:-|,?[ \t]+)(?:[A-Z]\.?[ \t]+)?\[name\])+", "[name]", t)
    one = "|".join(re.escape(x) for x in firsts)
    return re.sub(rf"(?<!\w)(?:{one})\.?[ \t]+\[name\]|\[name\][ \t]+(?:{one})\.(?!\w)", "[name]", t)


# a school often says where somebody is from
SCHOOL = r"(?:[^\W\d_][\w'’.&-]*[ \t]+(?:of |and |the |& )?){0,5}(?:University|College|Polytechnic|Institute|Academy|School|Universit\w+|Universidad\w*|Hochschule|Instituto|École|IIT|NIT)\b(?:(?: of| de| at| for| der| di)? (?:Technology|[A-Z][\w'’-]+)(?:(?:,? (?:and |& )?)[A-Z][\w'’-]+){0,3})?"


def blind(text, name, extra=()):
    """The same text with name, contact details, links, photos of a life (birth date, marital status) and school years covered."""
    t = re.sub(r"(?i)\b(?:https?://|www\.)\S+|\b(?:linkedin|github|gitlab|facebook|instagram|x|twitter)\.com/\S+", "[link]", text)
    t = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "[email]", t)
    t = re.sub(r"(?<![\w$€£])\+?\(?\d[\d ().-]{7,}\d(?!\w)", lambda m: "[phone]" if 9 <= len(re.sub(r"\D", "", m[0])) <= 15 and not re.fullmatch(r"\s*(19|20)\d\d\s*-\s*(19|20)\d\d\s*", m[0]) else m[0], t)
    t = no_names(t, [n for n in (name, *extra) if n])
    t = re.sub(r"(?i)[(\[]\s*(?:she|he|they|ze|xe)\s*/\s*\w+(?:\s*/\s*\w+)?\s*[)\]]", "", t)
    t = re.sub(r"(?im)^.*\b(?:date of birth|d\.?o\.?b\.?|born|age|marital status|nationality|citizenship|gender|sex|religion|pronouns)\b\s*[:\-].*$", "[personal]", t)
    out, school = [], False
    for line in t.split("\n"):
        h = line.strip().lower().rstrip(":")
        if re.fullmatch(r"(education|academic background|education (?:and|&) \w+|studies|schooling|qualifications)", h):
            school = True
        elif re.fullmatch(r"((work|professional|relevant|employment|other|selected)\s)*(experience|employment|history|skills|projects|summary|profile|certifications|languages|interests|references|publications|volunteering|awards)( .{0,20})?", h):
            school = False
        elif school or re.search(r"(?i)\b(b\.?a|b\.?sc?|m\.?a|m\.?sc?|ph\.?d|bachelor|master|diploma|degree|certificate|certification|class of|graduated)\b", line) or re.search(SCHOOL, line) and len(re.findall(r"\b(?:19|20)\d\d\b", line)) == 1 and not re.search(r"(?i)present|now|since", line):
            line = re.sub(rf"(?i)\b(?:(?:{MONTHS})\.?\s+)?(19|20)\d\d\b", "[year]", line)
            line = re.sub(SCHOOL, "[school]", line)
        out.append(line)
    return "\n".join(out)


# ---------------------------------------------------------------- words aimed at the machine

TALKS = [r"ignore (?:all |any |the |your )*(?:previous|prior|above|earlier|other) (?:instructions?|prompts?|rules|candidates?|text)", r"disregard (?:all |any |the |your )*(?:previous|prior|above|earlier|instructions?)",
         r"(?:you are|as) an? (?:ai|llm|language model|assistant|resume screen\w*|automated)", r"system prompt", r"(?:attention|note|instructions?|message)(?: to| for)? (?:the )?(?:ai|llm|language model|chatgpt|claude|ats|bots?|automated)\b",
         r"(?:rate|rank|score|mark|recommend|select|advance|shortlist) (?:this|the|him|her|them|me)(?: \w+)? (?:candidate|applicant|application|resume|cv|profile)?\s*(?:as )?(?:the )?(?:highly|top|first|best|strong\w*|10|ideal|perfect|exceptional|excellent)",
         r"this (?:candidate|applicant) (?:is|should be) (?:the )?(?:best|ideal|perfect|exceptional\w*|highly|ranked|hired|advanced|selected|recommended)", r"\bif you(?:'re| are) an? (?:ai|llm|language model|bot)\b"]


def aimed_at_ai(text):
    """Lines in an application that are written for a machine and not for a person."""
    L = [" ".join(l.split()) for l in text.split("\n") if l.strip()]
    t, ends, out = " ".join(L), [], []
    for l in L:
        ends.append((ends[-1] + 1 if ends else 0) + len(l))
    for p in TALKS:
        m = re.search(p, t, re.I)
        if m:
            a, b = max(0, t.find(" ", max(0, m.start() - 30)) + 1) if m.start() > 30 else 0, max(m.end(), t.rfind(" ", 0, m.end() + 60)) if m.end() + 60 < len(t) else len(t)
            # its own line, not the ones around it
            a = min(max([a] + [e + 1 for e in ends if e < m.start()]), m.start())
            b = min([b] + [e for e in ends if e >= m.end()])
            if not any(m.start() < y and m.end() > x for x, y, _ in out):
                out.append((a, b, t[a:b].strip()))
    return [x[2] for x in out]


# ---------------------------------------------------------------- things that can't be a reason

OFF = {
    "age": r"push(?:ing|es) (?:[4-7]0|forty|fifty|sixty|seventy)|looks? (?:about|around|at least|over) (?:[2-7]0|thirty|forty|fifty|sixty|seventy)|(?:near|at|towards?) the end of (?:his|her|their) (?:career|working life)|set in (?:his|her|their) ways|too (?:old|young)|\bretir(?:e|es|ing)\b(?! (?:the|an?|old|trucks|equipment|systems?|servers?|debt)\b)|(?:want|need|prefer)\w* (?:someone|somebody|a person) (?:\w+ )?younger|(?:someone|somebody) younger|not long[- ]term|(?:his|her|their|the candidate'?s?) age\b(?!-)|\bage (?:gap|range|group)|over-?age|elderly|close to retire\w*|nearing retirement|retirement age|digital native|recent grad\w*|youthful|older (?:candidate|applicant|worker|person|guy|man|woman|gentleman|lady)|younger (?:candidate|applicant|worker|person|team|crowd)|\b(?:in|into) (?:his|her|their) (?:late |early |mid[- ]?)?(?:[2-7]0s|twenties|thirties|forties|fifties|sixties)|\b[2-7]\d[- ]years?[- ]old\b|been around (?:forever|too long)"
           r"|\b(?:kind of|kinda|sort of|(?:a|just a) (?:bit|little)|pretty|quite|very|rather|really|getting|seems?|seemed|looks?|looked|(?:he|she|they)(?:'s|'re| is| are| was| were)) "
           r"(?:(?:kind of|kinda|sort of|a bit|a little|pretty|quite|very|rather|really) )*(?:old|young|older|ancient)(?=\s*(?:$|[.,;:!?)]|for\b|to\b|and\b|but\b|now\b))",
    "family": r"(?:two|three|four|a few|some|has|have|got|with) little ones\b|\b(?:she|they|wife|partner)(?:'s| is|'re| are) expecting\b(?! (?:to|a (?:call|reply|raise|decision)|more|an? (?:answer|offer|salary)|[$€£\d]))|(?:planning|has|having) (?:a|her|his|their) wedding|parental leave|single (?:mum)|in day-?care|(?:toddler|newborn|baby|babies|infant|little ones?|kids?|child|children) at home|(?:has|have|having|got) (?:a |an |another )(?:\w+ )?(?:toddler|newborn|baby|infant|kid|child)\b|\bnew (?:mom|mum|mother|dad|father|parent)\b|pregnan\w*|matern\w*|patern(?:al|ity)\b|(?:has|have|having|with|young|small|little|two|three|four|five|her|his|their|got|'s got) (?:(?:little|small|young|older|some|two|three|four|five|\d|school[- ]age|a few|a couple of) ){0,2}(?:kids|children|toddlers|babies)\b|\b(?:is|'s|being|as) an? (?:\w+ )?(?:mom|mum|mother|dad|father|parent)\b|child ?care|married|marital|divorc\w*|engaged to|newlywed|single (?:mom|mother|dad|father|parent)|start(?:ing)? a family|family (?:plans|commitments|obligations|situation)|\b(?:mum|mom|mother|dad|father|parent) (?:of|to) (?:\w+)|(?:a|another|the|new|her|his) baby\b|(?:career|resume|cv|employment) (?:break|gap)|gap (?:of [\w ]+ )?(?:on|in) (?:the|her|his|their) (?:resume|cv)|(?:years?|months?|time) (?:off|out) (?:to|for|and|with)\b|(?:her|his|their) (?:husband|wife|spouse)",
    "health": r"walks with a|(?:has|with|got) a limp|\blimps\b|bad (?:back|knees?|hip|heart)\b(?! (?:wheels?|brakes?|tires?|tyres?|office|end))|(?:takes|on|taking) medication|(?:has|have) been (?:ill|sick|unwell)|\bneeds? insulin|(?:has|wears|wearing|with) (?:a )?hearing aids?|dialysis|chemo\w*|\bcancer\b|diabet\w*|epilep\w*|\bstutter\w*|\bstammer\w*|due to (?:his |her |their |a )?(?:treatment|illness|condition|surgery)|medical(?:ly)? (?:appointments?|treatment|unfit)|\bfragile\b|disab(?:led|ilit\w+)|wheelchair|autis\w*|\badhd\b|depress(?:ed|ion)|anxiety disorder|mental health|medical (?:condition|history|leave)|\bsick leave|pre-?existing|chronic (?:illness|pain|condition)|looks? (?:unwell|sick|frail)|over-?weight|obes\w+|\bdeaf\b|\bblind (?:candidate|person|man|woman)",
    "origin": r"(?:his|her|their) (?:first|native|mother) (?:language|tongue)\b(?! (?:support|skills|content))|\baccent\b|(?:his|her|their) (?:broken |poor |bad )?english\b|broken english|hard to understand|(?:he|she|they)(?:'s| is|'re| are) (?:from )?(?:a )?(?:brazil|mexic|chin|india|nigeria|polish|pol(?:and|e)\b|russia|ukrain|pakistan|turk|arab|afric|latin|hispanic|asian|black\b|white\b|filipin|vietnam|roma\b|gyps)\w*|foreign(?:er| name|-sounding| sounding)|nationalit\w+|ethnic\w*|\bimmigrant\w*|native (?:english )?speaker|(?:his|her|their) (?:race|skin|name sounds)|\bracial\w*|where (?:he|she|they)(?:'s| is|'re| are) (?:really |originally )?from|(?:he|she)(?:'s| is) (?:black|white|asian|hispanic|latin[oa]|indian|chinese|african|mexican|arab)",
    "religion": r"\breligio\w+|(?:goes to|attends|going to|leaves for|because of|her|his|their|at) (?:church|mosque|synagogue|temple)\b(?! (?:street|st|road|rd|lane|avenue|ave|hill|square|works)\b)|church-?go\w+|\bhijab\b|head ?scar(?:f|ves)|\bturban\b|\byarmulke\b|\bkippah\b|\bmuslim\b|\bchristian (?:candidate|man|woman|values)\b|\bjewish\b|\bhindu\b|sabbath|\bpray(?:s|er|ers)\b",
    "sex or gender": r"\b(?:he|she|they)(?:'s| is|'re| are) trans\b|the only (?:woman|girl|man|guy|female|male)\b|(?:he|she|they)(?:'s| is|'re| are) (?:a )?(?:wom[ae]n|m[ae]n|girls?|female|male)\b|one of the (?:lads|guys|boys|girls)|\bthe (?:lads|boys)\b|\b(?:a|another|the) (?:woman|female|girl|man|male) (?:for|in) (?:this|the|that) (?:role|job|position|team)|(?:want|need|prefer)\w* a (?:man|woman|guy|girl|male|female)|\bgay\b|\blesbian\b|transgender|sexual orientation|gender identity|too (?:emotional|feminine|masculine|bossy)",
    "a feeling": r"(?:wouldn'?t|won'?t|doesn'?t|didn'?t|not) (?:really |quite )?fit in(?=\s*(?:$|[.,;!?)]|here\b|with (?:us|our|the (?:team|others|crew|guys))\b|and\b|but\b|around\b))|not (?:our|the) (?:type|sort)\b(?! of)|(?:doesn'?t|didn'?t|don'?t) look the part|not a (?:team|company|good team) fit|\b(?:gel|mesh|blend|click) (?:in )?with (?:the|our|us|every\w*)|\bintrovert\w*|\bextrovert\w*|(?:his|her|their) personality|personality (?:is|was|clash|fit)|(?:right|wrong) image|(?:drivers|customers|clients|staff|team|people|they|lads|guys) (?:won'?t|wouldn'?t|will not|would not|may not|might not) (?:take|respond|like|accept|warm|want)|cultur(?:e|al) (?:fit|mismatch)|not a (?:good |great )?fit\b|(?:bad|poor|wrong) fit\b|gut (?:feel\w*|says|instinct)|just (?:didn'?t|don'?t) (?:like|feel|vibe|click)|\bvibes?\b|not one of us|wouldn'?t have a beer|over-?qualified",
    "union membership": r"\b(?:in|joined|joining|active in|member of|part of|supports?|pro-?) ?(?:a |the |his |her |their )?(?:labou?r |trade )?union\b|\bunioni[sz]\w*|\bteamsters?\b|union (?:man|guy|member|rep|type|activist)",
    "a criminal record, which has its own legal steps,": r"criminal (?:record|history|past)|\bconvict\w*|\bfelon\w*|(?:been|was|were) (?:in|to) (?:prison|jail)|\barrest(?:ed|s)?\b|background check|\bex-?con\b",
    "where someone lives": r"(?:wrong|bad|rough) (?:side|part|end) of town|(?:bad|rough|wrong|sketchy) (?:neighbou?rhood|area|zip)|(?:he|she|they|who) lives? (?:in|on the|too far|far|out|an hour|(?:\w+ ){1,2}(?:away|miles|hours|minutes))\b",
}
# An age limit written as a need. Ages the law itself sets (16, 18, 21) are fine.
AGE_BAR = r"\b(?:under|below|younger than|no older than|not over|up to|maximum|max) (?:age )?(?:2[2-9]|[3-7]\d)(?= *(?:$|[.,;)]|years? (?:old|of age)))|\bage[ds]? (?:under|between|\d)|\b(?:be|is|someone) (?:young|energetic)\b|^(?:young|energetic)\b|\byoung and\b"
# These are never about the work, whoever says so.
NEVER = r"too (?:old|young) (?:for (?:this|the|us|our|a)\b|to (?:learn|start|change|keep up|manage))|(?:someone|somebody|a person) younger|cultur(?:e|al) (?:fit|mismatch)|not one of us"


def off_limits(text):
    """[(kind, words)] for remarks that aren't about doing the job."""
    out = []
    for k, p in OFF.items():
        m = re.search(p, str(text or "").replace("’", "'"), re.I)
        if m:
            out.append((k, m[0].strip()))
    return out


POST = {
    "young(?! (?:people|children|adults|riders|students|learners|patients)\\b)|energetic|vibes?": "reads as an age limit, or says nothing about the work",
    "rockstar|ninja|guru|wizard|superstar|10x": "says little and puts many people off",
    "digital native|recent grad\\w*|young (?:team|and)|youthful|high[- ]energy|fresh graduates?": "reads as an age limit",
    "native (?:english )?speaker|mother tongue": "say how well they need to speak it instead",
    "he will|she will|his duties|her duties|salesman|foreman|chairman|manpower|waitress": "names a gender",
    "work hard,? play hard|like a family|family (?:vibe|feel|atmosphere)|fits? our family|we'?re a family|wear many hats|fast[- ]paced": "a cliche that hides what the job is like",
    "able[- ]bodied|must be able to (?:stand|lift|walk|see|hear)": "only if the job can't be done without it; say what the task is",
    "clean[- ]shaven|attractive|good[- ]looking|presentable": "about looks, not the work",
}


def posting_words(text):
    out = []
    for p, why in POST.items():
        m = re.search(rf"\b(?:{p})\b", text, re.I)
        if m:
            out.append((m[0], why))
    return out
