"""Reads a spreadsheet: CSV, TSV, Excel (.xlsx) or a JSON list. From Horseman CRM, same author and license."""
import csv, io, json, re, zipfile, zlib
from collections import Counter
from datetime import datetime, timedelta
from xml.etree import ElementTree

import systems

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
BIG = 200 * 1024 * 1024
MOST = 3_000_000  # cells and marks. A small file can unpack into billions
WHY = systems.WHY
TOO_BIG = "that file is too big to read here. Split it, or save only the sheet you need as CSV"


def key(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


# ---------------------------------------------------------------- reading files

def _col(ref):
    n = 0
    for ch in re.match(r"[A-Z]*", ref or "")[0]:
        n = n * 26 + ord(ch) - 64
    return n - 1


def _xlsx(path, sheet, Err):
    """Rows of one sheet as text, with real dates. Only the standard library."""
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise Err("that Excel file is damaged; open it and save it again")
    with z:
        if sum(i.file_size for i in z.infolist()) > BIG:
            raise Err(TOO_BIG)
        have = set(z.namelist())

        def xml(n):
            if n in have and z.getinfo(n).file_size > BIG // 20:
                raise Err(TOO_BIG)
            try:
                raw = z.read(n) if n in have else None
                if raw and b"<!DOCTYPE" in raw:
                    raise Err("that Excel file holds something it shouldn't; save it again as CSV")
                return ElementTree.fromstring(raw) if n in have else None
            except (ElementTree.ParseError, zipfile.BadZipFile, RuntimeError) as x:
                raise Err("can't read that Excel file (%s). If it has a password, remove it first" % x)

        def each(n, tag):
            """One row at a time, so that a big sheet doesn't have to fit in memory."""
            if n not in have:
                return
            left, up = MOST, []
            try:
                with z.open(n) as f:
                    if b"<!DOCTYPE" in f.read(1 << 16):
                        raise Err("that Excel file holds something it shouldn't; save it again as CSV")
                with z.open(n) as f:
                    for what, e in ElementTree.iterparse(f, ("start", "end")):
                        if what == "start":
                            up.append(e)
                            left -= 1
                            if left < 0:
                                raise Err(TOO_BIG)
                            continue
                        up.pop()
                        if e.tag == tag:
                            yield e
                            e.clear()
                            if up:
                                up[-1].clear()
            except (ElementTree.ParseError, zipfile.BadZipFile, RuntimeError) as x:
                raise Err("can't read that Excel file (%s). If it has a password, remove it first" % x)
        book = xml("xl/workbook.xml")
        if book is None:
            raise Err("that isn't an Excel workbook; save it as .xlsx or CSV")
        rels = {r.get("Id"): r.get("Target", "") for r in (xml("xl/_rels/workbook.xml.rels") if "xl/_rels/workbook.xml.rels" in have else [])}
        names = []
        for s in book.iter(NS + "sheet"):
            rid = next((v for k, v in s.attrib.items() if k.endswith("}id")), None)
            t = rels.get(rid, "").lstrip("/")
            names.append((s.get("name"), t if t.startswith("xl/") else "xl/" + t))
        pick = [t for n, t in names if n == sheet] or ([t for n, t in names if key(n) == key(sheet)] if sheet else [names[0][1]] if names else [])
        if not pick:
            raise Err("no sheet called '%s'. It has: %s" % (sheet, ", ".join(n for n, _ in names)))
        pr = book.find(NS + "workbookPr")
        base = datetime(1904, 1, 1) if pr is not None and pr.get("date1904") in ("1", "true") else datetime(1899, 12, 30)
        # a rich-text cell is several runs; the phonetic guides beside Japanese names are not part of the text
        text = lambda e: "".join(t.text or "" for r in ([e] + list(e.findall(NS + "r"))) for t in r.findall(NS + "t"))
        shared = [text(e) for e in each("xl/sharedStrings.xml", NS + "si")]
        st, isdate = xml("xl/styles.xml"), []
        if st is not None:
            fm = {int(f.get("numFmtId")): f.get("formatCode", "") for f in st.iter(NS + "numFmt")}
            for x in st.findall(NS + "cellXfs/" + NS + "xf"):
                n = int(x.get("numFmtId", 0))
                code = re.sub(r'"[^"]*"|\\.|\[[^\]]*\]', "", fm.get(n, ""))
                isdate.append(14 <= n <= 17 or n == 22 or 27 <= n <= 36 or 50 <= n <= 58 or bool(re.search(r"[yd]", code, re.I)))
        rows, cells = [], 0
        for r in each(pick[0], NS + "row"):
            row = []
            for c in r.findall(NS + "c"):
                i = _col(c.get("r"))
                i = len(row) if i < 0 else i
                if i > 2000:
                    continue
                row += [""] * (i + 1 - len(row))
                ty, v = c.get("t"), c.findtext(NS + "v")
                if ty == "inlineStr":
                    e = c.find(NS + "is")
                    v = text(e) if e is not None else ""
                elif ty == "s":
                    v = shared[int(v)] if v and v.isdigit() and int(v) < len(shared) else ""
                elif ty == "b":
                    v = "yes" if v == "1" else "no"
                elif ty == "e":
                    v = ""
                elif v and ty in (None, "n"):
                    try:
                        f = float(v)
                        k = int(c.get("s", 0))
                        if k < len(isdate) and isdate[k] and 0 < f < 2958466:
                            d = base + timedelta(seconds=round(f * 86400))
                            v = d.strftime("%Y-%m-%d") if f == int(f) else d.strftime("%Y-%m-%d %H:%M")
                        else:
                            v = str(int(f)) if f == int(f) and abs(f) < 1e15 else repr(round(f, 9)) if abs(f) < 1e15 else v
                    except (ValueError, OverflowError):
                        pass
                row[i] = v or ""
            rows.append(row)
            cells += len(row) + 1
            if cells > MOST or len(rows) > 200_000:
                raise Err(TOO_BIG)
        return rows, [n for n, _ in names]


def _text(raw):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace").lstrip("\ufeff")
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1")


def read_table(path, sheet, Err):
    """(columns, rows as dicts with their line number, sheet names)"""
    with open(path, "rb") as f:
        raw = f.read(BIG // 2 + 1)
    if len(raw) > BIG // 2:
        raise Err(TOO_BIG)
    sheets, grid = [], None
    if raw[:4] == b"PK\x03\x04":
        try:
            grid, sheets = _xlsx(path, sheet, Err)
        except (zlib.error, NotImplementedError, TypeError, ValueError, KeyError, IndexError, OSError, EOFError) as x:
            raise Err("that Excel file is damaged (%s); open it and save it again" % x)
    elif raw[:4] == b"\xd0\xcf\x11\xe0":
        raise Err("that is an old .xls file, or one with a password. Open it and save it as .xlsx or CSV")
    elif raw[:5] == b"%PDF-" or b"\x00" in raw[:2000].replace(b"\x00\x00", b"\x00") and raw[:2] not in (b"\xff\xfe", b"\xfe\xff"):
        raise Err("that isn't a spreadsheet. It takes CSV, TSV, .xlsx or a JSON list")
    else:
        text = _text(raw).replace("\x00", "")
        if text.lstrip()[:1] in "[{" and text.strip():
            try:
                x = json.loads(json.dumps(json.loads(text), ensure_ascii=False).encode("utf-8", "replace"))
                known = systems.table(x, Err)
                if known is not None:
                    x = known
                if isinstance(x, dict):
                    L = [v for v in x.values() if isinstance(v, list)]
                    x = next((v for v in L if any(isinstance(r, dict) for r in v)), [] if L and not any(L) else [x])
                flat = lambda v: ";".join(map(flat, v)) if isinstance(v, list) else json.dumps(v) if isinstance(v, dict) else "" if v is None else ("yes" if v else "no") if isinstance(v, bool) else str(v)
                # what a nested part calls a thing never replaces what the person is called
                x = [{**{q: w for k, v in r.items() if isinstance(v, dict) for q, w in v.items()}, **{k: v for k, v in r.items() if not isinstance(v, dict)}} for r in x if isinstance(r, dict)]
                heads = list(dict.fromkeys(str(k) for r in x for k in r))
                grid = [heads] + [[flat(r.get(h)) for h in heads] for r in x]
            except ValueError:
                pass
        if grid is None:
            csv.field_size_limit(2 ** 31 - 1)
            tries = []
            for d in ",;\t|":  # the separator that gives the most columns, most evenly
                try:
                    g = list(csv.reader(io.StringIO(text, newline=""), delimiter=d))
                except csv.Error:
                    continue
                w = Counter(len(r) for r in g[:200] if any(c.strip() for c in r))
                n, k = max(w.items(), key=lambda x: (x[0] > 1, x[1], x[0])) if w else (0, 0)
                tries.append(((n > 1) * k, n, g))
            if not tries:
                raise Err("can't read that file as a table; save it again as CSV")
            grid = max(tries, key=lambda x: (x[0], x[1]))[2]
    grid = [(n, [str(c) for c in r]) for n, r in enumerate(grid, 1) if any(str(c).strip() for c in r)]
    if not grid:
        return [], [], sheets
    # some exports open with a title or a few lines of notes; the header is the first row as wide as the table
    full = [sum(1 for c in r if c.strip()) for _, r in grid[:60]]
    wide = Counter(len(r) for _, r in grid[:60]).most_common(1)[0][0]
    start = next((k for k in range(min(20, len(full))) if full[k] >= max(1, min(wide, max(full)) * 0.6)), 0)
    heads, seen = [], Counter()
    for h in grid[start][1]:
        h = re.sub(r"\s+", " ", h).strip()
        seen[h] += 1
        heads.append("%s (%d)" % (h, seen[h]) if h and seen[h] > 1 else h)
    bare = lambda v: v[1:] if v[:1] == "'" and v[1:2] and v[1] in "=+-@" else v  # the quote that keeps a cell from running as a formula
    rows = [(n, {h: bare(r[i].strip()) if i < len(r) else "" for i, h in enumerate(heads) if h}) for n, r in grid[start + 1:]]
    return [h for h in heads if h], rows, sheets
