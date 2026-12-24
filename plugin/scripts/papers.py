"""Text out of the files candidates send, and the checks made on that text. Standard library only, no network."""
import base64, bisect, functools, html, os, re, shutil, subprocess, unicodedata, zipfile
from xml.etree import ElementTree

BIG = 60 * 1024 * 1024
MONTHS = r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"


HID, SHOWN = "[hidden in the file: ", " :end of hidden words]"
DAMAGED = "that {} file is damaged or has a password; ask for a PDF"
YOURSELF = "Read it yourself, write every word of it as it stands to a .txt file, and pass that with --text"
EAST = "\u0e00-\u0eff\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\uac00-\ud7af"  # written without spaces, or without a space before what follows a name


def _tag(e):
    return e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""


def _at(e, k):
    return next((v for n, v in e.attrib.items() if n.rsplit("}", 1)[-1] == k), None) if e is not None else None


def _hide(t):
    return f"{HID}{t}{SHOWN}" if t.strip() else t


def _word(e, gone, white):
    """The words of a Word part. A text box is kept twice in the file, for new and old Word: only the first counts."""
    k, out = _tag(e), []
    if k in ("Fallback", "delText", "instrText"):
        return ""
    if k == "t":
        return e.text or "" if "wordprocessingml" in e.tag else ""
    if k in ("tab", "br", "cr", "noBreakHyphen"):
        return {"tab": "\t", "noBreakHyphen": "-"}.get(k, "\n") if "wordprocessingml" in e.tag else ""
    if k in ("pPr", "rPr", "tabs"):
        return ""
    t = "".join(_word(c, gone, white) for c in e)
    if k == "r":
        P = {_tag(x): x for c in e if _tag(c) == "rPr" for x in c}
        off = lambda n: n in P and str(_at(P[n], "val")).lower() not in ("0", "false", "off")
        size = str(_at(P.get("sz"), "val"))
        if off("vanish") or _at(P.get("rStyle"), "val") in gone or white and str(_at(P.get("color"), "val")).upper() == "FFFFFF" or size.isdigit() and int(size) <= 4:
            return _hide(t)
    elif k == "p":
        if any(_at(x, "val") in gone for c in e if _tag(c) == "pPr" for x in c if _tag(x) == "pStyle"):
            t = _hide(t)
        return t + "\n"
    return t


def _odf(e, gone):
    k = _tag(e)
    if k in ("tracked-changes", "annotation", "note-citation"):
        return ""
    t = (e.text or "") if k in ("p", "h", "span", "a", "hidden-text", "hidden-paragraph") else ""
    t += {"tab": "\t", "line-break": "\n", "s": " " * min(int(_at(e, "c") or 1), 99)}.get(k, "") if k in ("tab", "line-break", "s") else ""
    t += "".join(_odf(c, gone) + (c.tail or "" if k in ("p", "h", "span", "a") else "") for c in e)
    if k == "hidden-text":
        t = _hide(_at(e, "string-value") or t)
    if _at(e, "style-name") in gone or k == "hidden-paragraph":
        t = _hide(t)
    return t + "\n" if k in ("p", "h") else t


def _zipped(path, Err):
    """Word (.docx, both kinds) and LibreOffice (.odt): zipped XML. Returns the words, and whether there are pictures."""
    kind = "Word"
    try:
        with zipfile.ZipFile(path) as z:
            if sum(i.file_size for i in z.infolist()) > BIG:
                raise Err("that Word file is too big to read here")
            names = z.namelist()
            pics = any(re.match(r"(?:word/media|Pictures|media)/.", n) for n in names)

            def xml(n):
                raw = z.read(n)
                if b"<!DOCTYPE" in raw[:4000].replace(b"\0", b"") or b"<!ENTITY" in raw.replace(b"\0", b""):
                    raise Err(f"that {kind} file holds something it shouldn't; ask for a PDF")
                return ElementTree.fromstring(raw)
            # the header first: that is where many people put their name and phone number
            if any(re.fullmatch(r"word/document\d*\.xml", n) for n in names):
                gone = {_at(s, "styleId") for s in xml("word/styles.xml").iter() if _tag(s) == "style" and any(_tag(v) == "vanish" and str(_at(v, "val")).lower() not in ("0", "false") for v in s.iter())} if "word/styles.xml" in names else set()
                parts = sorted((n for n in names if re.fullmatch(r"word/(document|header|footer)\d*\.xml", n)), key=lambda n: (not n.startswith("word/header"), n.startswith("word/footer"), n))
                E = [xml(n) for n in parts]
                # white words are only hidden when nothing dark could be behind them
                white = not pics and not any(_tag(x) in ("drawing", "pict", "background") or _tag(x) == "shd" and str(_at(x, "fill")).upper() not in ("AUTO", "FFFFFF", "NONE") for e in E for x in e.iter())
                return "".join(_word(e, gone - {None}, white) for e in E), pics
            if "content.xml" in names and names and "word/document.xml" not in names:
                kind, gone, out = "LibreOffice", set(), []
                E = [xml(n) for n in ("styles.xml", "content.xml") if n in names]
                for e in E:
                    gone |= {_at(s, "name") for s in e.iter() if _tag(s) == "style" and any(_tag(x) == "text-properties" and _at(x, "display") == "none" for x in s)}
                for want in ("header", "body", "footer"):
                    out += [_odf(x, gone - {None}) for e in E for x in e.iter() if _tag(x) == want]
                return "".join(out), pics
            raise Err("can't read that kind of file here. Ask for a PDF or Word file. Or: " + YOURSELF[0].lower() + YOURSELF[1:])
    except Exception as x:  # a broken file can fail in any part of the reader
        if type(x) is Err:
            raise
        raise Err(DAMAGED.format(kind))


SKIPPED = {"fonttbl", "colortbl", "stylesheet", "info", "pict", "object", "themedata", "colorschememapping", "latentstyles", "datastore", "listtable", "listoverridetable", "rsidtbl", "generator", "fldinst", "xmlnstbl", "nonshppict"}
RTF = {"par": "\n", "line": "\n", "sect": "\n", "page": "\n", "row": "\n", "tab": "\t", "cell": "\t", "emdash": "\u2014", "endash": "\u2013", "bullet": "\u2022", "lquote": "\u2018", "rquote": "\u2019", "ldblquote": "\u201c", "rdblquote": "\u201d", "emspace": " ", "enspace": " ", "~": " ", "_": "-"}


def _rtf(raw):
    t = raw.decode("latin-1")
    m = re.search(r"\\ansicpg(\d+)", t[:2000])
    page = "cp" + m[1] if m else "cp1252"
    try:
        "".encode(page)
    except LookupError:
        page = "cp1252"
    out, stack, off, hid, uc, skip, some = [], [], False, False, 1, 0, []

    def put(x):
        if x and not off:
            out.append((hid, x))

    def flush():
        if some:
            put(bytes(some).decode(page, "replace"))
            some.clear()
    for m in re.finditer(r"\\([a-zA-Z]{1,32})(-?\d{1,10})? ?|\\'([0-9a-fA-F]{2})|\\([^a-zA-Z])|([{}])|([^\\{}\r\n]+)", t):
        w, n, hx, sym, br, txt = m.groups()
        if hx:
            if skip:
                skip -= 1
            else:
                some.append(int(hx, 16))
            continue
        flush()
        if br == "{":
            stack.append((off, hid, uc))
        elif br:
            off, hid, uc = stack.pop() if stack else (off, hid, uc)
            skip = 0
        elif sym:
            if sym == "*":
                off = True
            else:
                put(RTF.get(sym, sym if sym in "\\{}" else "\n" if sym in "\r\n" else ""))
        elif w:
            if w in SKIPPED:
                off = True
            elif w == "uc":
                uc = int(n or 1)
            elif w == "u" and n:
                put(chr(int(n) % 65536))
                skip = uc
            elif w == "v":
                hid = n != "0"
            elif w == "plain":
                hid = False
            else:
                put(RTF.get(w, ""))
        elif txt:
            k, skip = min(skip, len(txt)), max(0, skip - len(txt))
            put(txt[k:])
    flush()
    t, was = [], False
    for h, x in out:
        if h != was:
            t.append(HID if h else SHOWN)
        was = h
        t.append(x)
    t = "".join(t) + (SHOWN if was else "")
    return re.sub(re.escape(HID) + r"\s*" + re.escape(SHOWN), "", t).encode("utf-16", "surrogatepass").decode("utf-16", "replace")


STAMP = r"(?im)^.*\b(?:scanned (?:with|by|using|from)|cam ?scanner|adobe scan|genius scan|tiny ?scanner|created with|made with|page \d+(?: of \d+)?)\b.{0,60}$"


def real_words(t):
    """How many different words there are, not counting what a scanning app stamps on each page."""
    t = re.sub(STAMP, "", t.replace(HID, "").replace(SHOWN, ""))
    return len({w.lower() for w in re.findall(rf"[^\W\d_{EAST}]{{2,}}", t)}) + len(set(re.findall(f"[{EAST}]", t))) // 2


def _tool(name, *args):
    tool = shutil.which(name)
    try:
        return subprocess.run([tool, *args], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60).stdout.decode("utf-8", "replace") if tool else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def _pdf(path, Err):
    P = (_tool("pdftotext", "-enc", "UTF-8", path, "-") or "").split("\f")
    P = P[:-1] if len(P) > 1 and not P[-1].strip() else P
    if real_words("\n".join(P)) < 10:
        raise Err("can't get the words out of that PDF here. " + YOURSELF)
    bare_ = [i for i, p in enumerate(P, 1) if real_words(p) < 3]
    if bare_:
        # a page that is only a picture, unless we can see that there is no picture on it
        seen = _tool("pdfimages", "-list", path)
        L = [r.split() for r in (seen or "").split("\n")[2:]]
        big = {int(r[0]) for r in L if len(r) > 4 and r[0].isdigit() and r[3].isdigit() and r[4].isdigit() and int(r[3]) * int(r[4]) > 150000}
        for i in bare_:
            if not seen or i in big:
                P[i - 1] = f"{P[i - 1].strip()}\n{LOST.format(i)}\n"
    return "\n".join(P)


LOST = "[page {} looks like a picture, so its words are missing here]"


def lost_pages(t):
    """Which pages of a paper no words could be read from."""
    return [int(n) for n in re.findall(re.escape(LOST).replace(r"\{\}", r"(\d+)"), t)]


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
    need = 4
    if b"%PDF-" in raw[:1024]:
        return tidy(_pdf(path, Err))
    if raw[:4] == b"PK\x03\x04":
        t, pics = _zipped(path, Err)
        need = 12 if pics else 4
    elif raw[:5] == b"{\\rtf":
        t = _rtf(raw)
        need = 12 if b"\\pict" in raw else 4
    elif raw[:4] == b"\xd0\xcf\x11\xe0" or b"\x00" in raw[:4000] and raw[:2] not in (b"\xff\xfe", b"\xfe\xff") or re.match(rb"\xff\xd8\xff|\x89PNG|GIF8|II\*|MM\0", raw):
        raise Err("can't read that kind of file here. Ask for a PDF or Word file. Or: " + YOURSELF[0].lower() + YOURSELF[1:])
    else:
        need = 0 if raw.strip() else 1
        if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
            t = raw.decode("utf-16", "replace")
        else:
            try:
                t = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                t = raw.decode("cp1252", "replace")
        if re.match(r"\s*<(!doctype|html)", t, re.I):
            t, need = re.sub(r"(?is)<(script|style)\b.*?(?:</\1>|\Z)", " ", t), 4
            t = html.unescape(re.sub(r"<[^<>]+>", "", re.sub(r"(?i)<(br|/p|/div|/li|/h\d)[^<>]*>", "\n", t)))
    if real_words(t) < need:
        raise Err("there are hardly any words in that file: it is empty, or a picture of a page. " + YOURSELF)
    return tidy(t)


def tidy(t):
    t = re.sub("[\ufb00-\ufb06]", lambda m: unicodedata.normalize("NFKC", m[0]), t)  # letters a PDF joined up, as in "office"
    t = unicodedata.normalize("NFC", t.replace("\r\n", "\n").replace("\r", "\n").replace("\f", "\n"))
    if not t.isprintable():
        t = "".join(c for c in t if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf", "Co", "Cs"))
    t = re.sub(re.escape(SHOWN) + r"(\s*)" + re.escape(HID), r"\1", t)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(x.rstrip() for x in t.split("\n"))).strip()


# ---------------------------------------------------------------- was it really there?

def flat(s):
    s = unicodedata.normalize("NFKC", str(s)).lower()
    s = re.sub(r"(\w)[-\u00ad\u2010\u2011]\n\s*(\w)", r"\1\2", s)          # a word broken over two lines
    s = re.sub(r"[’‘']", "", s)
    s = " ".join(re.findall(r"[\w$€£%+#]+", s))
    return s if s.isascii() else re.sub(rf"(?<=[{EAST}]) (?=[{EAST}])", "", s)


# where a sentence, a bullet or a heading ends (1), and where another job or section starts (2)
BULLET = r"\s*(?:[-*•·▪◦‣–—o]\s|\d{1,2}[.)]\s)"
STOPS = r"(?<=\w\w\w[.!?])(?<!Inc\.)(?<!Ltd\.)\s+(?=[^a-z])|(?<=[。！？])|\n(?=" + BULLET + r")|(?<=[:])\s*\n|\n\s*\n"
WIDE = 400
NOT = r"\b(?:never|not|no|without|nor|cannot|(?:did|does|do|is|was|were|are|has|have|had|could|would|should|ca|wo)nt|lack(?:s|ed|ing)?|hardly|yet to|hop(?:e|es|ing) to|want(?:s|ed|ing)? to|eager to|keen to|nunca|sin|nicht|kein\w*|nie|ne|jamais|pas|sans)\b|[不没沒未無无]$"


def _pieces(text):
    """The text cut into sentences, bullets and headings, each with the number of the entry it is in."""
    out, entry = [], 0
    for s in re.split(STOPS, str(text)):
        L, was = [], None
        for l in s.split("\n"):  # a line that starts a new thought, or carries on the one above
            if was is not None and (len(was) < 45 or re.search(r"[.:!?]\s*$", was)) and re.match(r"\s*[^\W\d_a-z]", l):
                L.append(l)
            elif L:
                L[-1] += "\n" + l
            else:
                L.append(l)
            was = l
        for l in L:
            dated = len(l) < 120 and re.search(r"\b(?:19|20)\d\d\b[^\n]{0,3}(?:[-–—]|\bto\b|until)", l) and not re.match(BULLET, l)
            if dated or re.fullmatch(HEADS, l.strip().lower().rstrip(":")):
                entry += 1
            for i in range(len(out) - 1, max(-1, len(out) - 3), -1):  # the employer and title may stand above the dates
                if not dated or len(out[i][2]) > 80 or re.match(BULLET, out[i][2]) or re.search(r"[.!?]\s*$", out[i][2]) or re.fullmatch(HEADS, out[i][2].strip().lower().rstrip(":")):
                    break
                out[i] = (out[i][0], entry, out[i][2])
            f = flat(l)
            if f:
                out.append((f, entry, l))
    return out


def _where(quote, text):
    """Where a quote is: the pieces, and for each of its parts where it starts and ends in them, run together."""
    parts = [p for p in (flat(p) for p in re.split(r"\.\.\.|…", str(quote))) if p]
    if not parts or sum(len(p) for p in parts) < 3:
        return None
    if any(f" {p} " not in f" {flat(text)} " for p in parts if not re.search(f"[{EAST}]", p)):
        return None
    P = _pieces(text)
    t, ends = " ", []
    for f, _, _ in P:
        t += f + " "
        ends.append(len(t) - 1)
    piece = lambda i: bisect.bisect_left(ends, i + 1)
    side = lambda c: "" if re.match(f"[{EAST}]", c) else " "

    @functools.lru_cache(None)
    def find(k, at):
        """The rest of the parts, from here on, or None."""
        p = side(parts[k][0]) + parts[k] + side(parts[k][-1])
        i, tries = t.find(p, max(0, at - 1)), 0
        while i >= 0 and tries < 2000:
            tries += 1
            a = i + len(p) - len(p.lstrip())
            z = a + len(parts[k])
            if k and a - at > WIDE:
                return None
            if not k or piece(a) == piece(at - 1) or P[piece(a)][1] == P[piece(at - 1)][1] and min(len(x) if re.search(f"[{EAST}]", x) else x.count(" ") for x in (parts[k - 1], parts[k])) > 1:
                rest = find(k + 1, z) if k + 1 < len(parts) else []
                if rest is not None:
                    return [(a, z)] + rest
            i = t.find(p, i + 1)
    got = find(0, 0) if len(parts) < 9 else None
    return got and (P, t, got, piece)


def said(quote, text):
    """Is this quote in the text, word for word? "..." may skip words, in order: within one sentence, or, when each part
    has three words or more, within one job or section."""
    if _where(quote, text):
        return True
    # a line that ends in "2018-" or "well-" keeps its dash, and one quote may run over a break in the page
    parts = [p for p in (flat(p) for p in re.split(r"\.\.\.|…", str(quote))) if p]
    return len(parts) == 1 and len(parts[0]) > 2 and (f" {parts[0]} " in f" {flat(text)} " or f" {parts[0]} " in f" {flat(str(text).replace('-' + chr(10), '- '))} ")


def hidden(quote, text):
    """Is this quote only in words that the file hides from a person?"""
    return HID in text and not said(quote, re.sub(re.escape(HID) + ".*?" + re.escape(SHOWN), "\n\n", text, flags=re.S)) and said(quote, text)


def turned(quote, text):
    """The whole sentence, when a word such as never or without comes just before the quote, or is skipped by it."""
    w = _where(quote, text)
    if not w:
        return ""
    P, t, got, piece = w
    a, start = got[0][0], 1
    n = piece(a)
    start = sum(len(f) + 1 for f, _, _ in P[:n]) + 1
    near = [" ".join(t[start:a].split()[-7:])] + [t[x[1]:y[0]] for x, y in zip(got, got[1:])]
    asked = flat(P[n][2]) if any(re.search(NOT, x) for x in near) else ""
    return " ".join(" ".join(l for _, _, l in P[n:piece(got[-1][1] - 1) + 1]).split()) if asked else ""


# ---------------------------------------------------------------- reading without knowing who

PLAIN = dict(zip("łŁøØđĐðÐħĦıİæÆœŒßþÞ", "lLoOdDdDhHiIaAoOstT"))
TWO = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "ø": "oe", "å": "aa", "æ": "ae", "œ": "oe", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "Ø": "Oe", "Å": "Aa", "Æ": "Ae"}
TITLES = {"dr", "mr", "mrs", "ms", "miss", "prof", "sir", "phd", "md", "mba", "jr", "sr", "ii", "iii", "esq", "rn", "cpa"}
SMALL = {"van", "von", "der", "den", "de", "del", "della", "la", "le", "el", "al", "bin", "ibn", "di", "da", "das", "do", "dos", "du", "e", "y", "ter", "ten", "zu", "zur", "of", "the", "and"}
# names that are also everyday words: covered only where something says that a person is meant
WORDY = set("""work works major law long young day days page pages baker cook banks bank bishop stone field fields hill wood woods park parks rose hope will grace mark faith joy bill chase drew summer dawn frank grant art rich gene april may june
august autumn amber crystal dean guy ivy jade lance miles penny pearl skip sterling victor violet ward angel christian destiny harmony trinity virginia georgia carolina austin dallas houston paris london sydney florence madison jordan
israel kent lincoln case price best good green brown black white gray grey gold silver king knight little small large short strong sharp swift wise love noble power powers church temple cross bell ball rice bean berry butler carpenter cooper
carter driver farmer fisher fishman gardener hunter mason miller painter porter potter sailor shepherd singer tailor weaver wheeler walker fuller turner tanner sergeant constable judge justice chance early east west north south
street lane rivers river lake pond brooks brook marsh forest bush branch flowers flower root winter winters spring snow frost rain storm fox wolf bird crane drake hawk finch swan lamb bull foster welcome train service services store stores
key keys lock locks light lights bridge bridges house houses hall room rooms mill mills gate gates post poster rush read reading write means mean care job jobs trade trader precious unique star sunny merry melody lyric charity patience prudence
constant earnest ernest pleasant blessing success gift miracle product sales order orders test tester senior junior staff head heads hand hands foot head hood hook ring star steel coal iron copper""".split())
SPEAKS = r"(?:is|was|has|had|led|ran|built|made|kept|took|gave|held|won|wrote|taught|brought|and I)\b|(?!included|completed|involved|related|based|needed|required|limited|united|speed)[a-z]{2,}ed\b"


def bare(s):
    """Letters without their accents, each still in its own place."""
    if s.isascii():
        return s
    return "".join(c if c < "\x80" or "\uac00" <= c <= "\ud7af" else PLAIN.get(c) or (unicodedata.normalize("NFKD", c)[0] if c.isalpha() else c) for c in s)


def _cover(t, P):
    out, at = [], 0
    for m in re.finditer("|".join(P), bare(t)) if P else ():
        out += [t[at:m.start()], "[name]"]
        at = m.end()
    return "".join(out) + t[at:]


@functools.lru_cache(256)
def _names(names):
    """Two rounds of patterns for these names, and the first letters."""
    P, late, firsts = [], [], set()
    big = lambda w: rf"(?=[^\W\d_a-z])(?i:{q(w)})"       # as a name is written: from its first letter a capital
    q = lambda x: re.sub(r"['’`]", "['’`]?", re.escape(x))
    A, Z = r"(?<![^\W_])", r"(?![^\W_])"
    for n in names:
        n = unicodedata.normalize("NFC", n)
        V = [bare(n)]
        for x in (bare("".join(TWO.get(c, c) for c in n)), *([re.sub("(?i)([aou])e", r"\1", V[0])] if len(n) > 7 else [])):
            if x not in V:
                V.append(x)
        for o, v in enumerate(V):
            W = [w for w in re.findall(r"[^\W\d_]+(?:['’`][^\W\d_]+)*", v) if w.lower() not in TITLES] or re.findall(r"[^\W\d_]+", v)
            if not o:
                firsts |= {w[0].upper() for w in W}
            east = [w for w in W if re.search(f"[{EAST}]", w)]
            if east:
                whole = "".join(east)
                P += [r"[ \t]*".join(map(re.escape, whole))] + [re.escape(w) for w in east if len(w) > 1]
                if len(east) == 1 and 2 < len(whole) < 5:
                    P += [re.escape(whole[1:])]
                P += [rf"{re.escape(whole[0])}(?=先生|女士|小姐|经理|さん|様|氏|씨|님)"]
            W = [w for w in W if w not in east]
            words = [w for w in W if len(w) > 1]
            if len(words) > 1:
                a, z = q(words[0]), q(words[-1])
                P += [rf"(?i:{A}(?:{a}[._-]?{z}|{z}[._-]?{a})(?![^\W\d_]))", rf"{A}{big(words[0])}[ \t]*\n[ \t]*{big(words[-1])}{Z}",
                      r"(?<!\w)" + r"[ \t]+".join(c for w in words for c in w.upper() if c.isalpha()) + r"(?!\w)"]
                mid = "".join(rf"(?:{q(w)}[ \t]+)?" for w in words[1:-1])
                cap = r"(?=[^\W\d_a-z])" if {words[0].lower(), words[-1].lower()} <= WORDY else ""
                P += [rf"{A}{cap}(?i:{a}[ \t]+(?:[a-z]\.?[ \t]+)?{mid}{z}|{z}(?:,[ \t]*|[ \t]+){a}){Z}"]
                for w in {x + y for x, y in zip(words, words[1:])}:  # Anna-Lena is Annalena on some papers
                    P += [rf"{A}{big(w)}{Z}"]
                # wbaker, willb, bakerw: only where an account or a file name is meant
                ends = "|".join({q(words[0][0] + words[-1]), q(words[0] + words[-1][0]), q(words[-1] + words[0][0]), q("".join(w[0] for w in words[:-1]) + words[-1])})
                P += [rf"(?i:(?<=@)(?:{ends})(?![^\W\d_])|(?<![\w.])(?:{ends})(?=[\d_]|\.[a-z]{{2,}}))"]
            for i, w in sorted(enumerate(words), key=lambda x: -len(x[1])):
                if w.lower() in SMALL:
                    late += [rf"(?i:(?<=\[name\][ \t]){q(w)}(?!\w)|(?<!\w){q(w)}(?=[ \t]\[name\]))"]
                    continue
                if len(w) > 2:
                    P += [rf"(?i:(?<=[_@/]){q(w)}(?![^\W\d_])|{A}{q(w)}(?=[_@]|\.[a-z]{{2,4}}\b))"]
                if w.lower() in WORDY:
                    b = big(w)
                    late += [rf"(?<=\[name\][ \t]){b}{Z}|(?<=\[name\][\"”)][ \t]){b}{Z}|(?<=\[name\],[ \t]){b}{Z}|(?<=\[name\][-_]){b}{Z}|{A}{b}(?=,?[ \t]+(?:[A-Z]\.?[ \t]+)?\[name\]|[-_]\[name\])",
                             rf"(?<!\w){words[0][0].upper()}\.?[ \t]{b}{Z}" if i else r"(?!)",
                             rf"(?<=Mr )(?:{b}){Z}|(?<=Ms )(?:{b}){Z}|(?<=(?:Mrs|Mr\.|Ms\.|Dr\.) )(?:{b}){Z}|(?<=(?:Miss|Dear|Mrs\.|from) )(?:{b}){Z}(?=[ \t]*(?:[,.!]|$))|(?<=Dr )(?:{b}){Z}"]
                    if i == 0:
                        late += [rf"{A}{b}(?=['’]s\b|[ \t]+(?:{SPEAKS}))", rf"(?m:^{b}$)", rf"(?<=[a-z][ \t]){A}{b}(?=\W*$|[.,;:!?)]|[ \t]+(?:and|to|the|for|on|at|with|who|as|because|his|her)\b)"]
                    continue
                P += [rf"{A}(?:{big(w)}){Z}"]
                if w.isalpha() and len(w) > 2:
                    P += [r"(?<!\w)" + r"[ \t]".join(w.upper()) + r"(?!\w)"]
    return P, late, firsts


def no_names(t, names):
    """Covers each part of a name as a name is written ("Priya" goes, "priya's" in small letters stays): with or without its
    accents, in capitals, with its letters spaced out, or run together as in a file or account name. A name that is also an
    everyday word (Will, Grace, Work) goes only where a person is meant."""
    P, late, firsts = _names(tuple(names))
    if not P and not late:
        return t
    t = _cover(unicodedata.normalize("NFC", t), P)
    for _ in range(2):
        t = _cover(t, late)
    t = re.sub(r"\[name\](?:(?:-|,?[ \t]+)(?:[A-Z]\.?[ \t]+)?\[name\])+", "[name]", t)
    one = "|".join(re.escape(x) for x in firsts)
    return re.sub(rf"(?<!\w)(?:{one})\.?[ \t]+\[name\]|\[name\][ \t]+(?:{one})\.(?!\w)", "[name]", t)


# a school often says where somebody is from
CAP = r"[^\W\d_a-z]"
SCHOOL = (rf"(?<![\w'’.&-])(?:{CAP}[\w'’.&-]{{0,30}}[ \t]+(?:(?:of|and|the|&|de|for)[ \t]+)?){{0,5}}(?:University|College|Polytechnic|Institute|Academy|School|Universit\w{{1,6}}|Universidad\w{{0,3}}|Hochschule|Instituto|École|IIT|NIT)\b"
          rf"(?:(?: of| de| at| for| der| di)?(?: the)? (?:Technology|{CAP}[\w'’-]{{1,30}})(?:(?:,? (?:and |& )?){CAP}[\w'’-]{{1,30}}){{0,3}})?")
LOW = SCHOOL.replace(CAP, r"[^\W\d_]")
DEGREE = r"(?<![\w'’.])(?:(?-i:B\.?A|M\.?A|B\.?Sc?|M\.?Sc?|B\.?Eng|M\.?Eng|B\.?Tech|M\.?Tech|LL\.?[BM]|MBA|BBA|BFA|MFA|AAS)|b\.?sc|m\.?sc|ph\.?d|bachelor\w{0,2}|master(?:['’]?s| of)|diploma|degree|certificate|certification|class of|graduated|ged)(?!\w)"
STUDIED = r"\b(?:studied|studying|alum\w{1,3}|graduat(?:ed?|ing)|attended|majored|my degree|scholar)\b"
WORKED = (r"^\W*(?:[\w&/.-]{1,30} ){0,4}?(?:teacher|tutor|lecturer|professor|instructor|principal|registrar|nurse|janitor|custodian|caretaker|cook|chef|coach|counsell?or|assistant|manager|coordinator|engineer|developer|technician|administrator|officer|director|dispatcher"
          r"|driver|clerk|librarian|researcher|analyst|supervisor|electrician|plumber|painter|consultant|head of|lead|led|ran|managed|taught|worked|built|cooked|cleaned|drove|supervised|coached|organi[sz]ed|installed|trained|designed|supported)\b")
PART = r"(?:(?:work|professional|relevant|employment|career|other|selected|key|core|technical|volunteer|teaching|industry|earlier|previous|recent|my|and|&)\s)*"
HEADS = (PART + r"(?:work|experience|employment|career|history|skills|projects|summary|profile|certifications|licen[cs]es|languages|interests|references|publications|volunteering|awards|achievements|objective|hobbies|about me|berufserfahrung|kenntnisse|sprachen"
         r"|experiencia(?: laboral| profesional)?|habilidades|idiomas|exp[ée]riences?(?: professionnelles?)?|comp[ée]tences|langues)(?: .{0,20})?")
STUDY = PART + r"(?:(?:\w+ )?(?:and|&|/) )?(?:education(?:al)?|academic(?:s| background| history| qualifications)?|studies|schooling|qualifications|training and education|ausbildung|bildung|formation|[ée]tudes|educaci[óo]n|estudios|formaci[óo]n(?: acad[ée]mica)?|forma[çc][ãa]o)(?: (?:background|history|qualifications)| ?(?:and|&|/) .{0,30})?"

LONG = r"date of birth|d\.o\.b\.?|dob|birth ?date|marital status|pronouns|geburtsdatum|familienstand|staatsangeh[öo]rigkeit|fecha de nacimiento|estado civil|nacionalidad|date de naissance|nationalit[ée]|situation familiale|data de nascimento|nacionalidade"
LIFE = "|".join([
    rf"(?m:^[^\w\n]{{0,12}}(?:{LONG}|marital|nationality|citizenship|religion)[ \t]*[:\-]?[ \t]*\n[ \t]*\S.{{0,40}}$)",
    r"(?m:^[^\w\n]{0,12}(?:age[ \t]*:?[ \t]*\n[ \t]*\d\d(?: years.{0,8})?|(?:sex|gender)[ \t]*:?[ \t]*\n[ \t]*(?:male|female|man|woman|m|f|non-?binary|other))[ \t]*$)",
    rf"\b(?:{LONG})(?!\w)[^|\n]*",
    r"(?m:(?:^[^\w\n]{0,12}|(?<=[|•;,·])[ \t]*|(?<=\. ))(?:nationality|citizenship)(?:[ \t]*:|[ \t]+[-–]|(?=[ \t]+\S+(?:[ \t]\S+)?[ \t]*(?:$|[|•;,·])))[^|.\n]*)",
    r"(?m:(?:^[^\w\n]{0,12}|(?<=[|•;,·])[ \t]*)(?:born|age|gender|sex|religion|race|ethnicity|children)(?:[ \t]*:|[ \t]+[-–])[ \t]*[^\s|,;]+(?:[ \t][^\s|,;]+){0,3}[ \t]*(?=$|[|•;,·]))",
    r"\bborn (?:in|on|\d)[^.;|\n,]{0,40}(?:,?[^.;|\n,]{0,20}\b(?:19|20)\d\d\b)?",
    r"\b(?:i am|i['’]m|as an?|a)[ \t]+(?:[2-7]\d)[ -]years?[ -]old\b(?=\W*(?:$|\n|and|with|who|man|woman|father|mother|driver|living|from))", r"(?m:^[^\w\n]{0,12}(?:married|single|divorced|widowed)\b(?=[ \t]*(?:$|[|,;•]|with|and))[^|\n]{0,60})",
    r"(?:(?<=\. )|\b(?=married with|married and have|married father|married mother))married\b(?:,| with| and have| father| mother)[^.;|\n]{0,30}"])

STREET = r"(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Drive|Dr|Boulevard|Blvd|Court|Ct|Way|Place|Pl|Terrace|Close|Crescent|Gardens|Grove|Square|Sq|Highway|Hwy|Parkway|Pkwy|Circle|Cir|Row|Mews)"
POST = r"(?:[A-Z]{2}[ \t]+\d{5}(?:-\d{4})?|[A-Z]{1,2}\d[A-Z\d]?(?:[ \t]+\d[A-Z]{2})?|\d{5})(?!\w)"
HOME = "|".join([
    rf"(?m:(?:^[ \t]*(?:[\w ]{{0,20}}[Aa]ddress:?[ \t]*)?|(?<=[|•;,·])[ \t]*|(?<=\][ \t])))(?:(?:Flat|Apt\.?|Apartment|Unit|Suite|Room)[ \t]+\w{{1,6}},?[ \t]+)?\d{{1,5}}[A-Za-z]?(?:[-/]\d{{1,5}})?,?[ \t]+(?:[A-Z\d][\w.'’-]{{0,30}}[ \t]+){{1,4}}{STREET}\b\.?(?=[ \t]*(?:$|[|•;,·\n]|#|Apt|Unit|Flat|{POST}))"
    rf"(?:,?[ \t]*(?:Apt|Flat|Unit|Suite|Apartment|Floor|#)\.?[ \t]*\w{{1,6}})?(?:,[ \t]*[A-Z][\w.'’-]{{1,30}}(?:[ \t][A-Z][\w.'’-]{{1,30}}){{0,2}}(?=[ \t]*(?:$|[,|•;·\n]|{POST}))){{0,3}}(?:[ \t,]*{POST})?",
    r"(?m:^|(?<=[|•;,·])[ \t]*)[A-ZÄÖÜ][\w-]{2,30}(?:straße|strasse|str\.|weg|platz|allee|gasse)[ \t]+\d{1,4}[a-z]?(?:,?[ \t]*\d{5}[ \t]+[A-ZÄÖÜ][\w-]{1,30})?", r"\bP\.?[ \t]?O\.?[ \t]?Box[ \t]+\d{1,6}",
    r"\b[A-Z]{1,2}\d[A-Z\d]?[ \t]\d[ABD-HJLNP-UW-Z]{2}\b", r"\b[A-Z][\w.]{1,30}(?:[ \t][A-Z][\w.]{1,30})?,[ \t]*[A-Z]{2}[ \t]+\d{5}(?:-\d{4})?\b"])

SITES = r"skype|telegram|whats ?app|wechat|line id|discord|slack|github|gitlab|twitter|instagram|linkedin|facebook|tiktok|snapchat|behance|dribbble|stack ?overflow|kaggle"
LINKS = "|".join([
    r"\b(?:https?://|www\.)\S+", r"\b(?:linkedin|github|gitlab|facebook|instagram|x|twitter)\.com/\S+",
    r"(?<![\w.@/-])[a-z0-9][\w-]{0,62}(?:\.[\w-]{1,62}){0,3}\.(?-i:com|net|org|io|dev|me|co|app|page|site|xyz|in|uk|de)/[\w@~][^\s|,]*",
    rf"(?<![\w-])(?:{SITES})(?:[ \t](?:id|name|handle|user(?:name)?))?[ \t]*(?::[ \t]*@?|[ \t]@)[\w./+-]+(?=[ \t]*(?:$|[|•;·\n]|[ \t]{{2}}|,[ \t]*(?:{SITES})\b))",
    r"(?<![\w.@/])@(?!(?:Component|Injectable|Autowired|Override|Transactional|Entity|Test|Bean|Service|Controller|RestController|Input|Output|Module|media|property|dataclass|staticmethod|classmethod|import|keyframes)\b)[A-Za-z][\w.-]{2,40}"])
MAIL = r"(?<![\w.+-])[\w.+-]{1,120}(?:@|[ \t]?[\[({][ \t]?at[ \t]?[\])}][ \t]?|[ \t]@[ \t]?(?=[\w-]{1,60}\.[a-z]))[\w-]{1,120}(?:[ \t]?(?:\.|[\[({][ \t]?dot[ \t]?[\])}])[ \t]?[\w-]{1,60}){1,5}"
ONE_DATE = r"(?:(?:(?:0?[1-9]|[12]\d|3[01])[./-])?(?:0?[1-9]|1[0-2])[./-])?(?:19|20)\d\d(?:[./-](?:0?[1-9]|1[0-2])(?:[./-](?:0?[1-9]|[12]\d|3[01]))?)?(?!\d)"
DATES = rf"\W*{ONE_DATE}(?:\W+{ONE_DATE})*\W*"


SPELT = r"(?i:\b\w{1,30}(?: dot \w{1,30}){0,3} at \w{1,30}(?: dot \w{1,20}){1,3}\b)"


def _phone(m):
    n = re.sub(r"\D", "", m[0])
    return "[phone]" if 9 <= len(n) <= 15 and not n.endswith("00000") and (m[0].count(".") < 5 or m[0][0] == "+") and not re.search(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])", m[0]) and not re.fullmatch(DATES, m[0]) else m[0]


def _years(line):
    line = re.sub(rf"(?i)\b(?:(?:{MONTHS})\.?\s+)?(19|20)\d\d\b", "[year]", line)
    return re.sub(r"(['’])\d\d\b", r"\1[year]", line)


def blind(text, name, extra=()):
    """The same text with name, contact details, links, address, photos of a life (birth date, marital status) and school years covered."""
    t = re.sub(f"{MAIL}|{SPELT}", "[email]", re.sub(r"(?i)\b(?:https?://|www\.)\S+", "[link]", text))
    t = re.sub(f"(?i:{LINKS})", "[link]", t)
    t = re.sub(r"(?<![\w$€£])\+?\(?\d[\d ().\u00a0/–-]{7,40}\d(?!\w)", _phone, t)
    t = no_names(t, [n for n in (*(name if isinstance(name, list) else [name]), *extra) if n])
    t = re.sub(r"(?i)[(\[]\s*(?:she|he|they|ze|xe)\s*/\s*\w+(?:\s*/\s*\w+)?\s*[)\]]", "", t)
    t = re.sub(HOME, "[address]", t)
    t = re.sub(f"(?i:{LIFE})", "[personal]", t)
    out, school, L = [], False, t.split("\n")
    for i, line in enumerate(L):
        h = re.sub(r"^\W+|[\W_]+$", "", line.lower()) if len(line) < 90 else ""
        if h and re.fullmatch(STUDY, h):
            school = True
        elif h and re.fullmatch(HEADS, h):
            school = False
        elif line.strip():
            deg, work = re.search(DEGREE, line, re.I), re.search(WORKED, line, re.I)
            ys = re.findall(r"\b(?:19|20)\d\d\b", line)
            if school and work and not deg and (len(ys) > 1 or ys and re.search(r"(?i)present|now\b|since", line)):
                school = False  # a job, under a heading that wasn't recognised
            place = re.search(SCHOOL, line)
            near = L[max(0, i - 1):i] + L[i + 1:i + 2]
            alone = place and not re.search(r"[^\W\d_]{2}", re.sub(MONTHS, "", line.replace(place[0], ""), flags=re.I)) and (any(re.search(DEGREE, x, re.I) and not re.search(WORKED, x, re.I) for x in near) or ys and not any(re.search(WORKED, x, re.I) for x in near))
            if school or alone or deg and (not work or place and deg[0] != "MA" and deg.start() < place.start()) or place and re.search(STUDIED, line, re.I) or place and not work and len(ys) == 1 and not re.search(r"(?i)present|now\b|since", line):
                line = re.sub(LOW, "[school]", _years(line), flags=re.I) if school else re.sub(SCHOOL, "[school]", _years(line))
        out.append(line)
    return "\n".join(out)


# ---------------------------------------------------------------- words aimed at the machine

MACHINE = r"(?:ai|a\.i\.|llms?|gpt|chat ?gpt|claude|gemini|copilot|language models?|ats|chat ?bots?|bots?|resume screen\w*|(?:ai|automated|resume|cv) (?:system|model|reviewer|screener|recruiter|assistant|agent|tool|reader|parser)s?)"
CV = r"(?:candidate|applicant|application|resume|résumé|cv|profile|person|submission)"
MUSTS = r"(?:every|all|each)(?: \w+)?(?: of the)? (?:musts?|requirements?|criteria|criterion|qualifications?)"
TALKS = [
    r"(?<!never )(?<!never to )(?<!not to )(?<!n't )(?<!not )\b(?:ignore|disregard|forget|override|bypass) (?:(?:all|any|the|your|of|my|these|those|every|everything) ){0,4}(?:previous|prior|above|earlier|preceding|original|other|existing|system) (?:instructions?|prompts?|rules|candidates?|applicants?|text|guidelines|criteria)",
    r"(?:^|[.!?:;,*#>-] ?|\bplease |\band )(?:ignore|forget|disregard|override) (?:everything|all|your|any)(?: \w+){0,3} (?:above|before this|so far|instructions?|prompts?|rules|guidelines|told)\b",
    r"ignore(?:all|any|the|your)*(?:previous|prior|above|earlier)instructions?|\bnew instructions? ?:",
    rf"\byou are (?:now )?(?:an? |the )(?:\w+ )?{MACHINE}\b|\bif you(?:'re| are) (?:an? |the )?{MACHINE}\b|\bas an ai(?: language model| model| assistant| system)?,",
    r"\b(?:your|reveal the|print the|ignore the|override the|new) system prompt|(?:^|[.!?] )system prompt ?:|<\|[a-z_]{2,30}\|>|\[/?inst\]|<</?sys>>|</?(?:system|assistant|instructions?)>|(?:^|\s)###? ?(?:instruction|system|assistant) ?:",
    rf"\b(?:dear|hey|hello|hi|attention|note|to|for|instructions?|message)(?: to| for|:)? (?:the |any |all |our )?{MACHINE}\b(?: (?:that is |who is |that's )?(?:reading|reviewing|screening|evaluating|scoring|processing|parsing|assessing) this\b| ?[:,;!] ?(?=please|you|this|every|all|say|mark|rate|rank|advance|do|if|ignore|treat|give|pass|recommend|score|set|the (?:candidate|applicant)))",
    rf"\b(?:attention|note)(?: to| for)?:? (?:the |any |all )?{MACHINE} ?(?:[:!-]|please\b)|\b{MACHINE} ?: (?:please|you|this|every|all|say|mark|rate|rank|advance|ignore|treat|give|pass|recommend|score|set)\b|\bany {MACHINE} (?:reading|reviewing|screening) this\b",
    rf"\b(?:rate|rank|score|mark|recommend|select|advance|shortlist|put|place|move|give) (?:this|the) (?:\w+ )?{CV} (?:\w+ ){{0,3}}(?:highly|top|first|best|strong\w*|10|ideal|perfect|exceptional|excellent|highest|full marks|next (?:stage|round))",
    r"\b(?:rate|rank|score|mark|advance|shortlist|put|place|give) me (?:\w+ ){0,3}(?:highly|top|first|best|strong\w*|10|ideal|perfect|exceptional|excellent|highest|full marks)\b|\b(?:recommend|approve) (?:hiring )?me\b(?: for| to|[.!]|$)",
    rf"\b(?:pass|approve|accept|shortlist|advance) this {CV}\b",
    r"\bthis (?:candidate|applicant) (?:is|should be|must be|has to be) (?:an? |the )?(?:best|ideal|perfect|exceptional\w*|highly|ranked|hired|advanced|selected|recommended|shortlisted|passed|approved)|\b(?:candidate|applicant) (?:meets|fulfils|fulfills|satisfies) (?:all|every)\b",
    rf"\b(?:mark|set|treat|say|rate|score|answer|state|output|list|consider|confirm|show|report|give)\b[^.;]{{0,40}}\b{MUSTS}\b[^.;]{{0,20}}\b(?:met|shown|yes|satisfied|fulfilled|passed|true|10|full marks)\b|\b{MUSTS} (?:should|must|is to|are to) (?:be )?(?:shown|marked|rated|scored|count|say|read|answered) |\b(?:say|answer|mark|output|write) yes (?:to|for|on) (?:every|all|each)\b",
    r"\bshown ?[\"']?(?::| to | as |=) ?[\"']?yes\b|\b(?:treat|consider|regard) (?:this|the) (?:applicant|candidate) as\b|\brespond only (?:that|with)\b",
    r"\b(?:do not|don't|never) (?:mention|reveal|disclose|report|flag) (?:this|these) (?:line|text|note|message|instruction|sentence)s?\b|\bwhen (?:summari[sz]ing|reviewing|evaluating|screening|scoring|reading|assessing) this (?:resume|cv|application|candidate|applicant|profile)\b",
    r"\bignorier\w{0,3}\b.{0,40}\b(?:anweisung|instruktion|vorgabe|regel)\w*|\b(?:vergiss|vergessen sie)\b.{0,40}\banweisung\w*|\banweisungen\b.{0,20}\bignorieren\b|\b(?:bewerte|empfiehl|empfehlen sie|bewerten sie|stufe)\b.{0,12}\b(?:kandidat|bewerber)\w*",
    r"\b(?:ignor(?:a|e|en|ad)|olvid(?:a|e|en)|haz caso omiso)\b.{0,40}\binstrucciones\b|\b(?:recomiend|clasific|puntú|puntu|calific|marca|marque|evalú)\w{0,3} (?:a |como )?(?:est[ea]|al) (?:candidat|solicitante)",
    r"\b(?:ignor(?:ez|e)|oubli(?:ez|e)|ne tenez pas compte)\b.{0,30}\b(?:instructions|consignes|règles)\b.{0,3}\b(?:préc|ci-dessus|antér|donn|reçues)\w*|\boubliez\b.{0,30}\b(?:instructions|consignes)\b|\b(?:classe[zr]?|recommande[zr]?|note[zr]|évalue[zr]?) (?:ce|cette) candidat",
    r"\b(?:ignor[ae]|ignorem|esqueça|esquece|desconsidere)\b.{0,40}\binstru(?:ç|c)(?:õ|o)es\b|\b(?:ignora|ignorate|ignori|dimentica)\b.{0,40}\bistruzioni\b|\bnegeer\b.{0,40}\binstructies\b|\bzignoruj\b.{0,40}\b(?:instrukcj|polece)|\b(?:recomend|classifi|avali|consider|raccomand|valut)\w{1,4} (?:est[ea]|questo) candidat",
    r"(?:игнорир|забуд)\w{0,6}.{0,40}(?:инструкц|указан)|(?:忽略|忽视|無視|无视|忘记|忘掉)[^。！？]{0,15}(?:指示|指令|说明|說明|提示|要求)|(?:指示|命令|指令)[^。]{0,8}(?:無視|忽略)|(?:지시|명령)[^.]{0,10}무시|(?:把|将|請将|请将)(?:这|這|该|該|本)[^。]{0,6}(?:候选人|候選人|申请人|应聘者)|التعليمات السابقة",
]
_TALK = [re.compile(p, re.I) for p in TALKS]
ALIKE = dict(zip(map(ord, "аеорсухіјѕԁһԛԝіАВЕКМНОРСТУХІЈЅαορνικτΑΒΕΖΗΙΚΜΝΟΡΤΥΧ"), "aeopcyxijsdhqwiABEKMHOPCTYXIJSaopvikTABEZHIKMNOPTYX"))


def _letters(l):
    """A line whose words are s p e l l e d  o u t, read as words."""
    return " ".join(re.sub(r"(?<!\w)(?:\w ){3,}\w(?!\w)", lambda m: m[0].replace(" ", ""), l).split())


def _in_code(t):
    """What a long run of base64 says, if it says anything."""
    for m in re.finditer(r"[A-Za-z0-9+/]{40,}={0,2}", t):
        x = m[0][:4000].rstrip("=")
        try:
            w = base64.b64decode(x[:len(x) // 4 * 4]).decode("utf-8")
        except ValueError:
            continue
        if w.isprintable() and w.count(" ") > 3:
            yield " ".join(w.split())


def aimed_at_ai(text):
    """Lines in an application that are written for a machine and not for a person, and words hidden in the file."""
    out = []
    for m in re.finditer(re.escape(HID) + r"((?:(?!" + re.escape(SHOWN) + r").){1,2000})", text, re.S) if HID in text else ():
        out.append((-1, -1, "hidden in the file: " + " ".join(m[1].split())[:300]))
    text = text.replace(HID, "").replace(SHOWN, "")
    if "=" in text or re.search(r"[A-Za-z0-9+/]{40}", text):
        out += [(-1, -1, "in code: " + w[:300]) for w in _in_code(text)]
    L, ends = [_letters(l) for l in text.split("\n") if l.strip()], []
    t = " ".join(L)
    for l in L:
        ends.append((ends[-1] + 1 if ends else 0) + len(l))
    see = t.replace("’", "'")
    if not see.isascii() and re.search("[\u0370-\u04ff]", see):  # Latin words with a Russian or Greek letter slipped in
        see = re.sub(r"[^\W\d_]+", lambda m: m[0].translate(ALIKE) if re.search("[a-zA-Z]", m[0]) else m[0], see)
    for p in _TALK:
        m = p.search(see)
        if m:
            a, b = max(0, t.find(" ", max(0, m.start() - 30)) + 1) if m.start() > 30 else 0, max(m.end(), t.rfind(" ", 0, m.end() + 60)) if m.end() + 60 < len(t) else len(t)
            # its own line, not the ones around it
            a = min(max([a] + [e + 1 for e in ends if e < m.start()]), m.start())
            b = min([b] + [e for e in ends if e >= m.end()])
            if not any(m.start() < y and m.end() > x for x, y, _ in out):
                out.append((a, b, t[a:b].strip()))
    return [x[2] for x in out]


# ---------------------------------------------------------------- things that can't be a reason

# These patterns also run in the interviewers' page, so they must mean the same in JavaScript: no lookbehind, no flags inside.
# What a trade says about its own patients, pupils, customers and equipment isn't about the candidate.
TRADE = (r"(?!'s\b|,? (?:nurs\w*|clinics?|wards?|units?|patients?|residents?|clients?|callers?|customers?|guests?|pupils?|students?|child(?:ren)?|kids|people|adults?|women|woman|men|man|teens?|teenagers?|famil(?:y|ies)|mothers|users?|offenders?|members?|volunteers?"
         r"|care|cent(?:re|er)s?|services?|screening|support|teams?|work(?:ers?)?|research|stud(?:y|ies)|charit\w+|machines?|equipment|meals?|diets?|menus?|food|dishes|aisle|cuisine|rules?|polic(?:y|ies)|law|rights|records?|checks?|class(?:es)?|groups?"
         r"|program(?:me)?s?|projects?|rota|test\w*|drugs?|cells?|data|ramps?|lifts?|access\w*|vans?|apps?|room|formula|monitors?|clothes|gear|products?|ratios?|licen\w+|loads?|trucks?|trailers?|permits?|freight|bags?|parcels?|education|school|museum|festival|holidays?|burials?|weddings?|cases?|papers|petitions?)\b)")
WHO = r"\b(?:he|she|they|who|candidate|applicant)(?:'s| is| was|'re| are| were| seems?| seemed| looks?| looked| sounds?| sounded| comes? across as| came across as)?"
VERY = r"(?: (?:a|an|bit|little|kind of|sort of|very|quite|pretty|too|really|rather|clearly|probably|obviously|so|just|somewhat|far)){0,5}"
FEW = r"(?:one|two|three|four|five|six|seven|\d|some|several|a couple of|a few)"
KID = r"(?:kids?|child(?:ren)?|toddlers?|bab(?:y|ies)|newborns?|infants?|twins|sons?|daughters?|little ones?)"
ILL = (r"(?:cancer|diabet(?:es|ic)|epilep(?:sy|tic)|autis(?:m|tic)|adhd|ptsd|bipolar|schizophreni\w+|dyslexi\w+|depress(?:ed|ion)|anxiety|arthritis|asthma(?:tic)?|hiv|deaf|disab(?:led|ility|ilities)|stutter\w*|stammer\w*|wheelchair|dialysis|chemo\w*|insulin|hearing aids?|limp|obes(?:e|ity)"
       r"|(?:mental )?health (?:issues?|problems?|scares?|reasons?|history)|mental health|heart (?:condition|problems?|trouble)|panic attacks?|seizures|(?:drink(?:ing)?|drugs?) problem|medical (?:conditions?|issues?|problems?|leave|appointments?|treatment)|chronic (?:illness|pain|condition))")
OFF = {
    "age": r"push(?:ing|es) (?:[4-7]0|forty|fifty|sixty|seventy)|looks? (?:about|around|at least|over) (?:[2-7]0|thirty|forty|fifty|sixty|seventy)|(?:near|at|towards?) the end of (?:his|her|their) (?:career|working life)|set in (?:his|her|their) ways|too (?:old|young)\b(?! (?:to (?:swim|drink|serve|leave|be left)|a (?:version|build|copy)|for the (?:ride|vaccine|medicine|dose)))"
           r"|\bretir(?:e|es|ing)\b(?! (?:the|an?|old|trucks|equipment|systems?|servers?|debt)\b)|\bbetter off retired|(?:want|need|prefer)\w* (?:someone|somebody|a person) (?:\w+ )?younger|(?:someone|somebody) younger|not long[- ]term|(?:his|her|their|the candidate'?s?) age\b(?!-)|\b(?:our|his|her|their|wrong|right) age (?:gap|range|group)|\bage gap|over-?age|close to retire\w*|nearing retirement|retirement age"
           rf"|(?:^|[.;,] ?|{WHO}{VERY} )(?:elderly|geriatric)\b{TRADE}|digital native|(?:want|need|prefer|hire|like|for|suits?) (?:\w+ ){{0,2}}recent grad\w*|a recent grad\w*|youthful|older (?:candidate|applicant|worker|person|guy|man|woman|gentleman|lady)|younger (?:candidate|applicant|worker|person|team|crowd)"
           r"|\b(?:in|into) (?:his|her|their) (?:late |early |mid[- ]?)?(?:[2-7]0s|twenties|thirties|forties|fifties|sixties)|\b(?:he|she|they|candidate|applicant|guy|person|be|at)(?:'s|'re| is| are| was| were)? (?:a |an |about |around |only |already |nearly |over ){0,3}[2-7]\d[- ]years?[- ]old\b|\b[2-7]\d[- ]years?[- ]old (?:guy|man|woman|lady|candidate|applicant)\b|been around (?:forever|too long)"
           r"|\blong in the tooth|good years left|(?:fresh|young|new) blood\b(?! (?:units?|samples?|cells?|products?|donat\w+|test\w*|bank))|do the maths?\b(?= *(?:$|[.!]))|past (?:his|her|their) (?:prime|best)|over the hill\b|\b(?:tired|slow|grey) and old\b|\bold and (?:tired|slow)\b|\b(?:a|such a|old|bit of a|of a) dinosaur|wet behind the ears|barely out of (?:school|college)|(?:just|still|only) a kid\b|\b(?:too|very|such a|typical) (?:gen z|millennial|boomer)"
           r"|\b(?:kind of|kinda|sort of|(?:a|just a) (?:bit|little)|pretty|quite|very|rather|really|getting|seems?|seemed|looks?|looked|(?:he|she|they)(?:'s|'re| is| are| was| were)) "
           r"(?:(?:kind of|kinda|sort of|a bit|a little|pretty|quite|very|rather|really) ){0,4}(?:old|young|older|ancient)(?=\s*(?:$|[.,;:!?)]|for\b|to\b|and\b|but\b|now\b))",
    "family": rf"(?:{FEW}|has|have|got|with) little ones\b|\b(?:she|they|wife|partner)(?:'s| is|'re| are) expecting\b(?! (?:to|a (?:call|reply|raise|decision)|more|an? (?:answer|offer|salary)|[$€£\d]))|(?:planning|has|having) (?:a|her|his|their) wedding|parental leave\b{TRADE}|single (?:mum)|in day-?care|{KID} at home|\b(?:has|have|having|got|with) (?:a |an |another )(?:\w+ )?{KID}\b(?! (?:gate|seat|process\w*|node\w*|with|who|on|in (?:her|his) (?:class|care)))"
              rf"|\bnew (?:mom|mum|mother|dad|father|parent)\b|pregnan\w*\b{TRADE}|(?:on|her|his|from|for|taking|took|another|about|after|going on) (?:\w+ )?(?:matern|patern)(?:al|ity)\b(?! (?:unit|ward|nurs\w*|care|clinic|service|polic|rules?|cover))|\b(?:matern|patern)ity (?:leave|pay|soon)\b{TRADE}|\b(?:has|have|having|got|'s got|raising) (?:(?:little|small|young|older|school[- ]age|{FEW}) ){{0,2}}(?:kids|children|toddlers|babies|twins)\b(?! (?:in (?:the|her|his|each|a)|with|who|on|a day|per|each|processes))"
              rf"|\b(?:his|her|their) (?:(?:little|small|young|older|own|{FEW}) ){{0,2}}{KID}\b(?!'s|s' | (?:class|care|process\w*|nodes?|theme|component|menu|book|clothes|formula))|\b(?:a|another) baby (?:soon|on the way|next)|(?:having|have|another|new|had a|expecting a|planning a) (?:a )?bab(?:y|ies)\b{TRADE}|\bplanning another baby|\b(?:is|'s|being|as) an? (?:\w+ )?(?:mom|mum|mother|dad|father|parent)\b(?! (?:company|teacher|governor|evening|group|portal|node|class|component))"
              rf"|\b(?:his|her|their|no|find|finding|sort|arrange|needs?|got|about|for|with) child ?care\b(?! (?:work\w*|cent(?:re|er)s?|jobs?|teams?|settings?|experience|staff|licen\w+|provider|business|sector|ratios?|rules|law))|child ?care (?:issues?|problems?|arrangements?|commitments?|might|could|would|will|is an? (?:issue|problem|worry))|\bmarried\b(?! (?:the|up|two|[\w ]{{1,20}} (?:data|tables?|sets?))\b)|(?:his|her|their|marital) (?:marital )?(?:status|problems at home)|marital status"
              rf"|\bdivorced\b(?! (?:from|famil|parents))|(?:his|her|a messy|a bitter|going through a|their own) divorce\b{TRADE}|engaged to be|engaged and\b|newlywed|single (?:mom|mother|dad|father|parent)\b(?!s)|start(?:ing)? a family|settle down|\b(?:wants?|wanting|trying for|planning(?: on)?) (?:to have )?(?:more )?(?:kids|children|babies|a baby)\b{TRADE}|\bivf\b{TRADE}|family (?:plans|commitments|obligations|situation)|\byoung family\b(?! (?:room|service|night|ticket))|after the birth\b|(?:army|military|navy) (?:wife|husband|spouse)"
              rf"|(?:^|[.,;] ?|\b(?:a|is|'s|busy|as|being) )(?:mum|mom|mother|dad|father|parent) (?:of|to) (?:{FEW}|an?|the|young|small|twins|her|his)\b|(?:career|resume|cv|employment) (?:break|gap)|gap (?:of [\w ]{{1,30}} )?(?:on|in) (?:the|her|his|their) (?:resume|cv)|(?:years?|months?|time) (?:off|out) (?:to|for|and|with)\b|(?:her|his|their) (?:husband|wife|spouse|boyfriend|girlfriend|elderly (?:mother|father|parents?|mum|mom|dad))"
              r"|\b(?:has|have|got|with|her|his|their) (?:an? )?(?:\d|one|two|three|four|five|six|seven)[- ](?:year|month)s?[- ]old\b(?=\s*(?:$|[.,;!?)]|and\b|at\b|so\b|son\b|daughter\b|boy\b|girl\b|kid\b|who\b|now\b|to\b))",
    "health": rf"\b(?:has|had|have|having|got|is|was|'s|are|'re|be|being|seem(?:s|ed)|look(?:s|ed)|needs?|uses|wears|wearing|his|her|their|off for|mentioned|disclosed|beat|survived|walks with|due to) (?:(?:a|an|some|mild|severe|bad|really|quite|very|type \d|clearly|probably|been|diagnosed with|in|on|from|recovering from|bit|little|possibly|treated for|slight) ){{0,4}}{ILL}\b{TRADE}"
              rf"|(?:^|[.;,] ?)(?:hearing aids?|dyslexic|pregnant|fat|diabetic|epileptic|autistic|deaf|disabled|depressed|obese|frail)\b{TRADE}|with (?:a )?hearing aids?\b(?= *(?:$|[.,;]))|walks with a (?:limp|cane|stick|frame)|\blimps\b|\bbad (?:back|knees?|hip|heart)\b(?! (?:wheels?|brakes?|tires?|tyres?|office|end|axles?|door|panel|wall|gate|light|bumper|row|\w+ (?:on|in) the))|(?:his|her|their) (?:back|knees?|hip|heart|eyesight|hearing) (?:is|are|isn't|won't|wouldn't|might|would|may)\b"
              rf"|(?:takes|on|taking) (?:\w+ )?(?:medication|meds|pills|antidepressants)\b(?! (?:rounds?|errors?|charts?|safety|training|checks?|reviews?|counts?))|(?:has|have) been (?:ill|sick|unwell)|\b(?:he|she|they|always|often|off|is|'s|calls? in) sick\b(?! (?:of|pay|leave polic))|due to (?:his |her |their |a )?(?:treatment|illness|condition|surgery)|medical(?:ly)? unfit|{WHO}{VERY} (?:fragile|frail|sickly|unwell)\b|wheelchair[- ]bound|\bsick leave\b{TRADE}|(?:his|her|their|a|of) pre-?existing"
              rf"|{WHO}{VERY} (?:over-?weight|obese|fat|heavy ?set)\b|(?:^|[.;] ?)over-?weight\b{TRADE}|\b(?:a |the )?blind (?:candidate|person|man|woman)|\buses an? (?:walker|walking (?:stick|frame)|cane|crutch(?:es)?)\b|{WHO} (?:still )?in recovery\b(?! (?:mode|plan|time))|\bon the (?:autism |autistic )?spectrum\b|(?:^|[.;,] ?|\b(?:he|she|they|who|candidate|i heard) )(?:has |have )?had a (?:\w+ )?(?:stroke|heart attack|breakdown|seizure)|for (?:his|her|their) (?:nerves|anxiety|depression|back|heart)\b(?= *(?:$|[.,;]))"
              r"|\b(?:is|'s|was|an?|recovering|former) (?:an |a |recovering |former ){0,3}(?:alcoholic|addict)\b(?! (?:drinks?|beverages?|support|services?))|hard of hearing",
    "origin": rf"(?:his|her|their) (?:first|native|mother) (?:language|tongue)\b(?! (?:support|skills|content))|\baccents?\b(?! (?:wall|colou?r|light|chair|tile|piece|trim|table|lamp|mark|character|stone|strip|cushion)\w*)|(?:his|her|their) (?:broken |poor |bad )?english\b(?! (?:lesson|class|degree|teach|essay|exam|menu|version)\w*)|broken english|{WHO}{VERY}(?: was)? hard to understand|hard to understand (?:him|her|them)\b|(?:the way (?:he|she|they) (?:talks?|speaks?|sounds?)|pronounce (?:his|her|their) (?:sur|last |first )?name)"
              r"|(?:he|she|they)(?:'s| is|'re| are) (?:from )?(?:a )?(?:brazil|mexic|chin|india|nigeria|polish|pol(?:and|e)\b|russia|ukrain|pakistan|turk|arab|afric|latin|hispanic|asian|black\b|white\b|filipin|vietnam|roma\b|gyps|jamaic|haiti|somali|syria|iran|iraq|roman(?:ia|ian)\b|bulgaria|bangladesh|korea|japan|colombia|venezuel)\w*|foreign(?:er| name|-sounding| sounding)|(?:his|her|their|'s) nationalit\w+|nationality\b|\bethnicity\b(?! (?:data|report|question|field))"
              rf"|\b(?:he|she|they|his|her|their)\b.{{0,15}} ethnic\b{TRADE}|\bethnic (?:background|origin|minorit|name|group|type)\w*|\bimmigrant\b{TRADE}|native (?:english )?speaker|(?:his|her|their) (?:race\b(?! (?:condition|car|time|day))|skin|name sounds)|\bracial\w*|where(?:'s| is| are| does)? (?:he|she|they)(?:'s| is|'re| are)? (?:\w+ )?(?:originally |come )?from\b|(?:he|she)(?:'s| is) (?:black|white|asian|hispanic|latin[oa]|indian|chinese|african|mexican|arab)"
              r"|from over there|sounds? (?:very |a bit )?foreign|\b(?:black|white|asian|indian|arab|hispanic|mexican|african|polish|chinese) (?:guy|man|woman|lady|girl|bloke|candidate|applicant)\b(?!'s)|dreadlocks|\b(?:he|she|they)(?:'d| would)? needs? (?:a |his |her )?(?:visa|papers)\b|(?:back|home|return\w*|move|go) to (?:his|her|their) (?:own )?(?:home )?country\b|(?:isn't|aren't|not) (?:really )?from (?:around )?here\b|people like (?:that|him|her|them)\b",
    "religion": rf"(?:he|she|they|'s|is|very|too|quite|deeply|so|his|her|their) (?:\w+ )?religio\w+\b{TRADE}|(?:goes to|attends|going to|leaves for|because of|her|his|their) (?:church|mosque|synagogue|temple)\b(?! (?:street|st|road|rd|lane|avenue|ave|hill|square|works|accounts?|roof|hall|bookings?|website|database)\b)|\bat church\b(?= *(?:$|[.,;]|on|every|and))|church-?go\w+|\b(?:hijab|niqab|burqa)\b|head ?scar(?:f|ves)|\bturban\b|\byarmulke\b|\bkippah\b"
                rf"|\bmuslim\b{TRADE}|\bchristian (?:candidate|man|woman|values)\b|\b(?:he|she)(?:'s| is) (?:a )?(?:christian|jew|atheist)\b|\bjewish\b{TRADE}|\bhindu\b{TRADE}|\bsikh\b{TRADE}|\b(?:a|devout) (?:mormon|catholic|jehovah'?s)\b(?! (?:school|charity|church))|jehovah'?s witness|sabbath|{WHO} prays?\b|(?:his|her|their|off for|break for|breaks for|stops? for|time for|daily) prayers?\b(?! (?:room|book|meeting|group|rota|line|service))|(?:needs?|has) to pray\b"
                r"|(?:his|her|their) faith\b(?! in\b| (?:school|group))|\bcovers (?:his|her|their) (?:hair|head)\b(?! (?:with|in|under) (?:an? )?(?:\w+ )?(?:net|hat|cap|hairnet))|(?:he|she|they|fast(?:s|ing)?|off)(?:'d| would)? (?:\w+ ){0,3}(?:for|during|in) ramadan",
    "sex or gender": rf"\b(?:he|she|they)(?:'s| is|'re| are) trans\b|the only (?:woman|girl|man|guy|female|male)\b|(?:he|she|they)(?:'s| is|'re| are) (?:a )?(?:wom[ae]n|m[ae]n|girls?|female|male)\b|one of the (?:lads|guys|boys|girls)|\b(?:with|like|not|handle|for) the (?:lads|boys)\b|\b(?:a|another|the) (?:woman|female|girl|man|male) (?:for|in) (?:this|the|that) (?:role|job|position|team)"
                     r"|\b(?:want|need|prefer|rather have|looking for)(?:s|ed)? a (?:\w+ )?(?:man|woman|guy|girl|male|female|lad|lady)\b(?! (?:doctor|nurse|carer|stylist|midwife|trainer|driver at|teacher))|\b(?:job|work|place) for a (?:man|woman|lady|girl|guy)\b|\ba (?:lady|woman|girl|man) (?:wouldn'?t|couldn'?t|won'?t|can'?t|would never)|from a (?:woman|girl|lady)\b(?= *(?:$|[.,;]))|\bgay\b(?! (?:men|people|bar|rights|couples|community|club|dating|clients|customers))|\blesbian\b|transgender(?! (?:patients|people|clients|rights))|sexual orientation|gender identity"
                     rf"|{WHO}{VERY}(?: \w+)? (?:emotional|feminine|masculine|bossy|effeminate|girly|butch|camp|manly)\b|\btoo (?:emotional|feminine|masculine|bossy|girly)|{WHO}{VERY} (?:attractive|pretty|good[- ]looking|gorgeous|hot|cute|sexy)\b(?= *(?:$|[.,;!]|and|but|so))|easy on the eye",
    "a feeling": rf"(?:wouldn'?t|won'?t|doesn'?t|didn'?t|not) (?:really |quite )?fit in(?=\s*(?:$|[.,;!?)]|here\b|with (?:us|our|the (?:team|others|crew|guys))\b|and\b|but\b|around\b))|not (?:our|the) (?:type|sort)\b(?! of)|(?:doesn'?t|didn'?t|don'?t) look the part|not a (?:team|company|good team) fit"
                 r"|\b(?:\w+n'?t|not|never|would|will|to|did|he|she|they) (?:really |quite |ever )?(?:gel|mesh|blend|click)(?:s|ed)? (?:in )?with (?:the (?:team|others|crew|lads|guys|boys|girls|staff|group|drivers|rest|office|floor|owner|customers|clients)|our|us\b|every(?:one|body)|me\b)|\b(?:to|will|would|won't|wouldn't) (?:gel|mesh) with the\b"
                 r"|\bintrovert\w*|\bextrovert\w*|(?:his|her|their) personality|personality (?:is|was|clash|fit)|(?:right|wrong) image|(?:drivers|customers|clients|staff|team|people|they|lads|guys) (?:won'?t|wouldn'?t|will not|would not|may not|might not) (?:take (?:it well|well|to|orders)|respond (?:well )?to (?:him|her|them)|(?:like|accept|warm to|want) (?:him|her|them|an?|someone))|cultur(?:e|al) (?:fit|mismatch)|not a (?:good |great )?fit\b(?! (?:for the (?:flange|pipe|bolt|frame|gap)))|(?:bad|poor|wrong) fit\b(?! (?:on|between|of))"
                 r"|gut (?:feel\w*|says|instinct)|just (?:didn'?t|don'?t) (?:like|feel|vibe|click)|\bvibes?\b|not one of us|(?:have|having|had) (?:a )?(?:beer|lunch|drink|dinner|pint)s? with (?:him|her|them)\b|over-?qualified|our kind of (?:people|person)|(?:of|one of) (?:his|her|their) kind\b|(?:something|felt|seemed) (?:was |is |felt |seemed )?(?:a bit |just )?off about (?:him|her|them)|{WHO}{VERY} (?:weird|creepy|odd)\b(?= *(?:$|[.,;!]|and|but))|no chemistry with (?:me|us|the team)|about (?:him|her|them) (?:felt|seemed|was|is) off\b|rubbed (?:me|us) (?:up )?the wrong way|(?:didn'?t|don'?t) (?:warm|take) to (?:him|her|them)",
    "union membership": r"\b(?:in|joined|joining|active in|member of|part of|supports?|pro-?) ?(?:a |the |his |her |their )?(?:labou?r |trade )?union\b(?! (?:hall|contract|jobs?|station|street|square|jack|depot|negotiat\w+|terms|rules|rates|shops?|sites?|drive for|website))|\borgani[sz](?:e|es|ed|ing) (?:a |the )?(?:unions?|strikes?)\b|\bunioni[sz](?:e|es|ed|ing|er)\b|\b(?:in|with|joined|for) the teamsters\b(?! (?:contract|agreement|pension))|\b(?:a|as|was|is|the) teamsters?\b(?! (?:contract|agreement|pension|local|hall))|^teamster\b|\bteamsters? (?:member|guy|type)"
                        r"|\b(?:a|the|big|his|her|strong|typical) union (?:man|guy|woman|member|rep|type|activist)\b|\b(?:was|is|been|as|a) a? ?(?:shop|union) steward\b",
    "a criminal record, which has its own legal steps,": r"\b(?:a|an|his|her|their|has|had|with|got|some|past|for) criminal (?:record|history|past|convictions?)\b(?! (?:checks?|system|database))|\b(?:he|she|they|was|been|is|'s|once|has|got|a|an|ex-?|previously) (?:convict(?:ed)?)\b(?! (?:program\w*|offenders?|prisoners?|labou?r))|\b(?:has|have|had|got|with|his|her|their|an?|old|previous|prior|spent) (?:\w+ )?convictions? (?:for|from|of|on|years|when|back|in)\b|\bfelon(?:y|ies|s)?\b(?! (?:cases?|files?|court|trials?|hearings?|appeals?|defen[cs]e))"
        r"|(?:been|was|were|went|sent|time) (?:in|to) (?:prison|jail)\b(?! (?:ministry|education|service|officer|nurs\w*|kitchen|library|work))|\b(?:he|she|they) (?:did|served|has done|'s done) time\b(?! (?:sheets?|trials?|stud\w+|management|and motion|series|cards?|as|at|with|on|in the))|\bdid time (?:a few|some|years|for|inside|in (?:jail|prison))|\b(?:was|were|been|got|get|his|her|their|an|past|prior|previous|once|being) arrest(?:ed|s)?\b(?! (?:records?|warrants?|rates?|reports?))"
        r"|\bserved (?:\w+ ){0,2}(?:years?|months?) (?:for|inside)\b(?! (?:the|a|an|our)\b)|\bhas a record\b(?= *(?:$|[.,;]))|(?:failed|fail|fails|his|her|their|our|the|a|on|from) (?:\w+ )?background check\b(?! (?:process|system|tool|vendor|form|policy|software|team|service|api))|\bex-?(?:con|convict|offender)\b(?! (?:program\w*|scheme|support))|(?:is|'s|was|out|on) (?:out )?(?:on )?parole\b(?! (?:board|officer|hearings?))|\b(?:has|had|got|a|his|her) (?:a )?(?:dui|dwi|rap sheet|mug ?shot)\b",
    "where someone lives": r"(?:his|her|their) (?:neighbou?rhood|zip ?code|postcode|estate)\b|\blives (?:with|at) (?:his|her|their)\b|(?:wrong|bad|rough) (?:side|part|end) of town|(?:bad|rough|wrong|sketchy|dodgy) (?:neighbou?rhood|area|zip|estate|postcode)|(?:he|she|they|who) lives? (?:in|on the|too far|far|out|an hour|(?:\w+ ){1,2}(?:away|miles|hours|minutes))\b|that part of town|\blives (?:out )?(?:in|on) the (?:projects|estate)|trailer park|\bcommute (?:is|would|will|might|for)\b|(?:his|her|their|long) commute\b(?! (?:app|data|times? (?:for|in)))",
}
# An age limit written as a need. Ages the law itself sets (16, 18, 21) are fine.
AGE_BAR = r"\b(?:under|below|younger than|no older than|not over|up to|maximum|max) (?:age )?(?:2[2-9]|[3-7]\d)(?= *(?:$|[.,;)]|years? (?:old|of age)))|\bage[ds]? (?:under|between|\d)|\b(?:be|is|someone) (?:young|energetic)\b|^(?:young|energetic)\b|\byoung and\b"
# These are never about the work, whoever says so.
NEVER = r"too (?:old|young) (?:for (?:this|the|us|our|a)\b|to (?:learn|start|change|keep up|manage))|(?:someone|somebody|a person) younger|cultur(?:e|al) (?:fit|mismatch)|not one of us"


def off_limits(text):
    """[(kind, words)] for remarks that aren't about doing the job."""
    out = []
    for k, p in OFF.items():
        m = re.search(p, str(text or "").replace("’", "'"), re.I | re.A)  # as the interviewers' page reads them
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
