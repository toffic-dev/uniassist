"""Text normalisation shared by the intent classifier and BM25."""
import re

# Common abbreviations in KNUST questions -> expanded forms (both are kept so either matches)
ABBREVIATIONS = {
    "wassce": "wassce west african senior school certificate examination",
    "sssce": "sssce senior secondary school certificate examination",
    "shs": "shs senior high school",
    "ug": "undergraduate",
    "pg": "postgraduate",
    "cs": "computer science",
    "cwa": "cwa cumulative weighted average",
    "src": "src students representative council",
    "dosa": "dosa dean of students",
    "ipo": "ipo international programmes office",
    "hnd": "hnd higher national diploma",
    "uits": "uits university information technology services",
    "acc": "accommodation",
    "hostel": "hostel accommodation",
    "fee": "fees",
}

STOPWORDS = set("""a an the is are was were be been being am do does did of in on at to for from by with and or
but if then so as it its this that these those there here i me my we our you your he she they them their what
which who whom how when where why can could would should will shall may might must about into than too very
just also please pls kindly hi hello""".split())

_TOKEN = re.compile(r"[a-z0-9]+(?:[.'][a-z0-9]+)*")


def normalise(text: str) -> str:
    """Lower-case, remove punctuation and expand common abbreviations."""
    words = _TOKEN.findall(text.lower())
    return " ".join(ABBREVIATIONS.get(w, w) for w in words)


def tokens(text: str) -> list[str]:
    """Tokens for BM25: normalised words without stop words."""
    return [w for w in normalise(text).split() if w not in STOPWORDS]


def word_count(text: str) -> int:
    return len(text.split())
