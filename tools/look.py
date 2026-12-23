#!/usr/bin/env python3
"""Builds plugin/scripts/look.css and the icon's SVG from look.src.css and the fonts beside it: python3 tools/look.py"""
import base64, math, os, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")


def tassel(cord=True):
    """The mark: a cord, a lit ellipse (the family's ember) and a fall of threads, drawn as edges of light."""
    n, out = 13, []
    for i in range(n):
        u = i / (n - 1) * 2 - 1                    # -1 .. 1 across the skirt
        x0, x1 = 200 + u * 52, 200 + u * 78
        y1 = 566 - 14 * u * u - (i % 3) * 7
        light = .95 - .72 * abs(u + .35) / 1.35    # lit from the left
        out.append("<path d='M%.0f %.0fC%.0f %.0f %.0f %.0f %.0f %.0f' stroke-opacity='%.2f'/>" % (x0, 238 + 13 * math.sqrt(1 - u * u), x0 + u * 30, 300, x1 + u * 8, 400, x1, y1, light))
    return ("<g fill='none' stroke='#d6cdf0' stroke-width='6' stroke-linecap='round'>%s%s</g>"
            "<ellipse cx='200' cy='232' rx='60' ry='17' fill='#ff7f45'/>") % ("<path d='M200 %d V128' stroke-opacity='.8'/><path d='M146 222C120 176 160 128 200 128' stroke-opacity='.85'/><path d='M254 222C280 176 240 128 200 128' stroke-opacity='.3'/>" % (0 if cord else 40), "".join(out))


def main():
    svg = "<svg xmlns='http://www.w3.org/2000/svg' viewBox='70 0 260 580'>%s</svg>" % tassel()
    css = open(os.path.join(HERE, "look.src.css"), encoding="utf-8").read()
    for fam, f, w in (("Van Tassel Display", "libre-caslon-condensed-latin-ext-500-normal", "500"), ("Van Tassel Display", "libre-caslon-condensed-latin-500-normal", "500"),
                      ("Van Tassel Text", "instrument-sans-latin-ext-wght-normal", "400 700"), ("Van Tassel Text", "instrument-sans-latin-wght-normal", "400 700")):
        rng = "U+100-2BA,U+1E00-1EFF,U+20A0-20AB,U+20AD-20C0" if "-ext-" in f else "U+0-FF,U+131,U+152-153,U+2BB-2BC,U+2C6,U+2DA,U+2DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215"
        with open(os.path.join(FONTS, f + ".woff2"), "rb") as h:
            css += "@font-face{font-family:\"%s\";font-weight:%s;font-display:swap;unicode-range:%s;src:url(data:font/woff2;base64,%s) format(\"woff2\")}\n" % (fam, w, rng, base64.b64encode(h.read()).decode())
    css = css.replace("__MARK__", "url(\"data:image/svg+xml,%s\")" % urllib.parse.quote(svg, safe=" '=:/,;().-"))
    with open(os.path.join(HERE, "..", "plugin", "scripts", "look.css"), "w", encoding="utf-8", newline="\n") as f:
        f.write(css)
    with open(os.path.join(HERE, "icon.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 640 640'><rect width='640' height='640' rx='140' fill='#0f0b18'/><g transform='translate(120 6)'>%s</g></svg>" % tassel())
    print("%d KB" % (len(css) // 1024))


if __name__ == "__main__":
    main()
