"""Did they ask that no machine read their application? People say it in a hundred ways, so this looks for a word for the
machine near a word for no, or for a person who is to do the reading. One too many for a person to read beats one missed."""
import re

import papers

AFTER = r"(?! (?:experience|background|skills?|knowledge|training|budget|team|engineer\w*|develop\w*|certificat\w*|degree|courses?|startup|company|projects?|products?|science|literacy|operators?|operating|shop)\b)"
# named so plainly that a no beside it is nearly always about reading
STRONG = r"\b(?:(?<!')ai|ia|ki|artificial intelligence|chat ?gpt|gpt|openai|copilot|llms?|language models?|machine learning|inteligencia artificial|intelligence artificielle|intelligenza artificiale|kunstliche\w* intelligenz|(?:automated|automatic|algorithmic) (?:decisions?|screening|processing|reviews?|profiling|evaluation|assessment|filtering|sorting|ranking|scoring|selection|reading|checks?)|automatisierte\w*|automatisee?s?|automatizad\w+)\b" + AFTER
WEAK = r"\b(?:software|computers?|machines?|algorithms?|algorithme\w*|algoritm\w*|algorithm\w*|bots?|robots?|automat(?:ed|ion|ic|ically|isch\w*|ique\w*)|programs?|chat ?bots?|claude|gemini|ats|maquinas?|ordinateurs?|ordenador\w*|logiciels?|maschinen?)\b" + AFTER
NO = r"\b(?:no|not|cannot|\w+n't|dont|never|without|refus\w+|object(?:s|ing)?|declin\w+|avoid\w*|opt(?:ed|ing)?[- ]?(?:me )?out|exclud\w+|exempt\w*|refrain\w*|skip\w*|instead of|rather than|than|withhold\w*|against|prohibit\w*|forbid\w*|stop|(?:turn|switch) off|nor|neither|sin|evit\w+|rechaz\w+|nunca|niego|me opongo|pas|sans|oppose\w*|jamais|aucune?|kein\w*|nicht|ohne|niemals|widersprech\w*|ablehn\w*|lehne|verzicht\w*|vermeid\w*|statt|anstatt|non|senza|nao|sem|geen|niet|zonder|nada de)\b"
POLITE = r"\b(?:please|kindly|pls|bitte|por favor|s'il (?:vous|te) plait|svp|per favore|merci de|consent\w*|i object|i refuse|i decline|opt(?:ed|ing)?[- ]?(?:me )?out|i ask|my (?:one |only )?request|don't trust|do not trust)\b"
ASKING = r"\bi(?:'d| would) (?:like|prefer|rather|appreciate|ask|be grateful|be glad|feel|want)|\bi (?:request|prefer|opt|want|insist|expect)\b|\bi (?:do not|don't) (?:want|wish|agree|like|authori\w+|accept|allow|permit|give)|\bi(?:'m| am) (?:not (?:comfortable|happy|ok|okay|willing)|uncomfortable|against)|\bis it possible|\bcan (?:you|we|i|someone|somebody|it)\b|\b(?:could|should|must|may not|shall)\b|\bthank|\bich (?:mochte|will|wunsche|widerspreche|lehne|stimme|bin)\b|\b(?:quiero|prefiero|preferiria|pido|solicito|agradec\w+|autorizo|consiento|acepto)\b|\bje (?:refuse|souhaite|voudrais|prefere\w*|m'oppose|demande|ne )|\bmerci\b"
MINE = r"\b(?:my|this|these|mine|the|our)(?: (?!\w*(?:ed|ing) )[\w-]+)?? (?:application|resume|cv|cover letter|letter|materials?|details|data|papers|documents?|information|info|file|candidacy|answers)\b|\b(?:on|of|with|for|to|about|near|at|through|read|reading|review|screen|judge|evaluate|assess|reads|reviews|see|sees|reviewing|judging|out of) (?:this|mine|me|it)\b|\bmeine?\w* (?:\w+ )?(?:bewerbung|unterlagen|daten|lebenslauf)|\bmi (?:solicitud|curriculum|cv|candidatura)|\bmis datos|\bma candidature|\bmon (?:cv|dossier)|\bmes (?:donnees|documents)"
READ = r"\b(?:read(?:s|ing|er)?|review\w*|screen\w*|look(?:s|ed|ing)?(?! up to| after| forward)|consider\w*|assess\w*|evaluat\w*|judg(?:e[ds]?|ing)|process(?:ed|es|ing)?|put|handl\w*|(?:go|goes|going|gone|went) (?:through|over)|feed\w*|fed|sees?|seen|seeing|scan(?:s|ned|ning)?|sort(?:s|ed|ing)?|filter\w*|rank\w*|analy[sz]\w*|check(?:s|ed|ing)?|decid\w*|decisions?|lesen|liest|gelesen|gepruft\w*|pruf\w+|bearbeite\w*|auswert\w*|ausgewertet|leer|lean?|leid[oa]s?|revis\w+|evalu\w+|lire|lise|lue?s?|examin\w+|trait\w+)\b"
USE = r"\b(?:use[ds]?|using|run|running|put|touch\w*|open\w*|upload\w*|shar(?:e[ds]?|ing)|giv(?:e[ns]?|ing)|verwend\w+|nutz\w+|eins\w+|us(?:ar|en|ada|ado)|utilis\w+|utilic\w+)\b"
BARE = r"^(?:\W*(?:hi|please|hello|dear \w+|also|and|but|ps|nb|note|important|strictly|absolutely|my \w+ request)\b[ ,:-]*)*(?:no|not|never|without|don't|do not|avoid|skip|exclude|zero|nada de|sin|keine?|pas|sans|ohne) (?:[\w'-]+ ){0,4}?"
KEEP = r"\b(?:keep|leave|hold|take)\w*\b(?: [\w'-]+){{0,5}}? {0}(?: [\w'-]+){{0,3}}? (?:out|away|off|aside)\b|\b(?:keep|leave)\w*\b(?: [\w'-]+){{1,8}}? (?:away from|out of|off|free of|free from)(?: [\w'-]+){{0,4}}? {0}"
SHOULD = r"{0}(?:(?! (?:that|which|who|and|but)\b) [\w'-]+){{0,3}}? (?:(?:should|must|may|can|shall|will|would|be|is|are|to|could|do|does)(?: \w+)? )?(?:not|never|out|away|off|nicht|no|\w+n't)\b"
FAR = r"{1}(?:{2}[\w'-]+){{0,11}}?{2}{0}"
SELF = r"\b(?:wrote|written|write|writing|drafted|typed|prepared|made|created|built|composed)\b(?: [\w'-]+){0,8} (?:without|no|not|never)\b"
HUMAN = r"\b(?:humans?(?! (?:resources?|error|rights|services|body|anatomy|cent\w+|factors?|capital|interest|nature|relations|trials?|subjects?|kindness|touch))|(?:real|actual|living|live|flesh[- ]and[- ]blood|echte\w*) (?:person|people|persons)|human being|mensch\w*|human[oa]s?|humaine?s?|person(?:a|ne)s? (?:real\w*|reelle\w*|physique\w*|de verdad))\b"
SOMEONE = r"\b(?:person|people|someone|somebody|one of you|anyone|owner|manager|personas?|personnes?|alguien|quelqu'un|jemand\w*)\b(?! specification| to person)"
SELVES = r"\b(?:actually|personally|personlich|personalmente|personnellement|themselves|themself|himself|herself|yourself|yourselves|your own eyes|instead of|rather than|manually)\b"
ONLY = r"\bhumans? only|\bbetween humans\b|\b(?:ai|non-ai|manual) review (?:only|please)|\bnon-ai\b|\bmanual(?:ly)? (?:review|reading|assessment|screening) of my|\b(?:request|ask for|want|like|prefer) (?:to request |to ask for )?an? (?:manual|human) (?:review|reading|assessment|screening)|\bhuman eyes|\bonly (?:(?:by|to|for) )?(?:an? )?(?:real |actual )?humans?\b|\bhuman review(?:er)?s?\b(?! of)|\bnur (?:von |durch )?(?:einem |einen |echten? )?mensch\w*|\bsolo (?:por )?(?:personas|humanos)|\b(?:uniquement|seulement) (?:par )?(?:des |un |une )?(?:humain|personne)\w*|\bno (?:ai|robots?|(?:chat ?)?bots?|machines?|algorithms?|software)(?: (?:please|thanks|thank you))?$"
HAND = r"\b(?:read|review\w*|handled?|process(?:ed)?|screen(?:ed)?|assess(?:ed)?|look(?:ed)? at|consider(?:ed)?|check(?:ed)?|evaluated?|sort(?:ed)?|gelesen|gepruft|leid[oa]|revisad[oa]|lue?|examinee?|traitee?)\b(?: [\w',-]+){0,5}? (?:manually|by hand|von hand|a mano|manuellement|a la main)\b"
WISH = r"\b(?:like|want|prefer|rather|have|ask for|asking for|request|appreciate)(?: (?:it|that|to have))*(?: if)? (?:a|an actual|an|some|another) (?:\w+ )?person(?: (?:to|should|could|can|may|would|not|actually))*(?: \w+)? " + READ


def lines(t):
    t = papers.bare(papers.tidy(str(t or "")).replace("’", "'").replace("‘", "'").replace("\u2011", "-"))
    t = re.sub(r"(?i)\ba\.\s?i\.(?=\s+[A-Z])", "AI.", t)
    t = re.sub(r"(?i)\ba\.\s?i\b\.?", "AI", t)
    t = re.sub(r"(?i)\b(?:do not|don't|never|please do not) hesitate\b", " ", t)
    t = re.sub(r"(?i)\b([dl]|qu)'(?=ia\b|un|intell|algo|ordi)", r"\1 ", t)
    t = re.sub(r",(?= dass?\b)", "", t)
    for s in re.split(r"[.!?;](?=\s|$)|\n\s*\n|\n\s*[-*•·▪o]\s+|_{3,}|\s[|•·▪]\s", t):
        s = " ".join(s.split())
        if s:
            # "ai" in small letters is also a word in French and Italian
            if re.search(r"\b(?:je|vous|j'|nous|vostr\w|della|nella)\b", s, re.I):
                s = re.sub(r"\bai\b", "", s)
            yield s.lower().strip(" '\"()*->")


def near(s, term, polite):
    gap = r"[ ,/-]+" if polite else r"[ /-]+"
    return any(re.search(p.format(term, NO, gap), s) for p in (FAR, SHOULD, KEEP)) or bool(re.search(term + r"[- ]free\b", s))


def asks(t, paper=False):
    """True if these words ask for no AI. paper: a resume, which says "AI" and "not" for many other reasons."""
    for s in lines(t):
        polite, mine, read = bool(re.search(POLITE, s)), bool(re.search(MINE, s)), bool(re.search(READ, s))
        ask = polite or bool(re.search(ASKING, s))
        s = re.sub(r"\bi(?:'m| am) not an? ", "i am a ", s)
        if not (mine or polite) and paper and not re.search(ONLY + "|" + BARE + STRONG, s):
            continue
        if re.search(SELF, s) and not read:
            continue
        if near(s, STRONG, polite) and (polite or ask and (mine or read or re.search(USE, s)) or mine and (read or re.search(USE, s)) or re.search(BARE + STRONG, s) or re.search(r"^\W*(?:[\w ]+: )?" + KEEP.format(STRONG), s)):
            return True
        if near(s, WEAK, polite) and (mine or read) and (ask or mine and read):
            return True
        if re.search(ONLY, s) and not re.search(r"\bwas\b|\bwere\b", s):
            return True
        if read and (ask or mine) and (re.search(HUMAN, s) or ask and re.search(SOMEONE, s) and re.search(SELVES, s)) and not re.search(r"\bi (?:have |also )?(?:read|review|assess|screen|look|handl|judg|consider|help)\w*", s):
            return True
        if (ask or mine) and (re.search(HAND, s) and (mine or polite) and not re.search(r"\bi (?:have |also )?(?:\w+ed|read)\b", s) or re.search(WISH, s)):
            return True
        if mine and ask and read and re.search(r"\b(?:una persona|une personne|eine person|einer person)\b", s):
            return True
    return False
