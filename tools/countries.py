"""Rebuilds plugin/scripts/countries.txt from this computer's time zone files (public domain): a country's two letters, its
money, its name, and the time zones it uses. Run it on Linux. The money is kept here by hand."""
import collections, os

Z = "/usr/share/zoneinfo/"
MONEY = """EUR AD AT AX BE BG BL CY DE EE ES FI FR GF GP GR HR IE IT LT LU LV MC ME MF MQ MT NL PM PT RE SI SK SM TF VA XK YT
USD AS BQ EC FM GU IO MH MP PR PW SV TC TL UM US VG VI
GBP GB GG IM JE
DKK DK FO GL
NOK BV NO SJ
CHF CH LI
AUD AU CC CX HM KI NF NR TV
NZD CK NU NZ PN TK
XOF BF BJ CI GW ML NE SN TG
XAF CF CG CM GA GQ TD
XPF NC PF WF
XCD AG AI DM GD KN LC MS VC
MAD EH MA
ILS IL PS
AED AE;AFN AF;ALL AL;AMD AM;AOA AO;ARS AR;AWG AW;AZN AZ;BAM BA;BBD BB;BDT BD;BHD BH;BIF BI;BMD BM;BND BN;BOB BO;BRL BR;BSD BS;BTN BT;BWP BW;BYN BY;BZD BZ;CAD CA;CDF CD;CLP CL;CNY CN;COP CO;CRC CR;CUP CU;CVE CV;CZK CZ
DJF DJ;DOP DO;DZD DZ;EGP EG;ERN ER;ETB ET;FJD FJ;FKP FK;GEL GE;GHS GH;GIP GI;GMD GM;GNF GN;GTQ GT;GYD GY;HKD HK;HNL HN;HTG HT;HUF HU;IDR ID;INR IN;IQD IQ;IRR IR;ISK IS;JMD JM;JOD JO;JPY JP;KES KE;KGS KG;KHR KH;KMF KM;KPW KP;KRW KR;KWD KW;KYD KY;KZT KZ
LAK LA;LBP LB;LKR LK;LRD LR;LSL LS;LYD LY;MDL MD;MGA MG;MKD MK;MMK MM;MNT MN;MOP MO;MRU MR;MUR MU;MVR MV;MWK MW;MXN MX;MYR MY;MZN MZ;NAD NA;NGN NG;NIO NI;NPR NP;OMR OM;PAB PA;PEN PE;PGK PG;PHP PH;PKR PK;PLN PL;PYG PY;QAR QA;RON RO;RSD RS;RUB RU;RWF RW
SAR SA;SBD SB;SCR SC;SDG SD;SEK SE;SGD SG;SHP SH;SOS SO;SRD SR;SSP SS;STN ST;SYP SY;SZL SZ;THB TH;TJS TJ;TMT TM;TND TN;TOP TO;TRY TR;TTD TT;TWD TW;TZS TZ;UAH UA;UGX UG;UYU UY;UZS UZ;VES VE;VND VN;VUV VU;WST WS;YER YE;ZAR ZA;ZMW ZM;ZWG ZW;XCG CW SX;SLE SL"""

rows = lambda f: [l.rstrip("\n").split("\t") for l in open(Z + f, encoding="utf-8") if l[0] != "#"]
money = {c: w[0] for l in MONEY.replace("\n", ";").split(";") for w in [l.split()] for c in w[1:]}
zones, home = collections.defaultdict(list), {}
for c, _, z, *_ in rows("zone.tab"):
    zones[c].append(z)
    home[z] = c
link = dict((w[2], w[1]) for w in (l.split() for l in open(Z + "tzdata.zi", encoding="utf-8")) if w and w[0] == "L")
for z, to in sorted(link.items()):  # older names, like US/Eastern and GB
    if z not in home and to in home and not z.startswith("Etc") and z not in ("CET", "EET", "MET", "WET", "EST", "MST", "HST", "CST6CDT", "EST5EDT", "MST7MDT", "PST8PDT"):
        zones[home[to]].append(z)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugin", "scripts", "countries.txt"), "w", encoding="utf-8", newline="\n") as f:
    for c, n in sorted(rows("iso3166.tab")):
        n = {"GB": "United Kingdom"}.get(c, n)
        f.write("\t".join((c, money.get(c, ""), n, " ".join(zones[c]))) + "\n")
