"""Turn AMFI's long scheme names into a clean fund name, a plan and a payout option."""
import re

CAPITALS = {"sbi", "hdfc", "icici", "uti", "lic", "elss", "psu", "etf", "hsbc", "dsp", "pgim", "iti", "jm",
            "nj", "boi", "idbi", "fof", "us", "bse", "nse", "mnc", "fmcg", "idfc", "ipo", "it", "ai", "ev",
            "esg", "sdl", "crisil", "ibx", "bnp", "mf", "ii", "iii", "iv", "aaa", "reit", "invit", "nbfc",
            "trust", "360", "one", "whiteoak", "msci", "nasdaq", "tata"} - {"trust", "one", "tata", "whiteoak"}
ENDINGS = r"[\s\-–(,)]*\b(growth|plan|option|cumulative|regular|direct)\b[\s\-–(,)]*$"


def find_plan(name, plan):
    """Direct if AMFI or the name says so, otherwise Regular."""
    return "Direct" if "direct" in f"{plan} {name}".lower() else "Regular"


def is_growth(name, option, category):
    """True if the fund keeps its profits, so its NAV shows the whole return."""
    text = f"{option} {name}".lower()
    if re.search(r"idcw|dividend|div\b|payout|reinvest|bonus|income distribution|monthly option|weekly option", text):
        # Dividend Yield is a type of fund, not a payout option.
        text = re.sub(r"dividend (yield|opportunit|aristocrat)\w*", "", text)
        if re.search(r"idcw|dividend|div\b|payout|reinvest|bonus|income distribution|monthly option|weekly option", text):
            return False
    return "growth" in text or "cumulative" in text or "etf" in f"{text} {category}".lower()


def clean_name(name):
    """Fund name without its plan and option, so both plans of a fund match."""
    text = re.sub(r"\(\s*(formerly|erstwhile|earlier)[^)]*\)", " ", name, flags=re.I)
    text = re.sub(r"[\s\-–(]*\bdirect\b(\s+plan)?\)?", " - ", text, flags=re.I)
    text = re.sub(r"\bregular\s+plan\b", " ", text, flags=re.I)
    text = re.sub(r"\b(growth|cumulative)\s+(plan|option)\b", " ", text, flags=re.I)
    previous = None
    while previous != text:
        previous = text
        text = re.sub(ENDINGS, "", text, flags=re.I)
    text = re.sub(r"\s*[-–]\s*[-–]\s*", " - ", text)
    text = re.sub(r"\s+", " ", text).strip(" -–,(")
    if text.isupper():
        text = " ".join(w if w.lower().strip("()&") in CAPITALS else w.capitalize() for w in text.split())
    return text or name


def match_key(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def split_category(category):
    """Broad type and kind, such as ('Equity', 'Large Cap')."""
    inside = re.search(r"\((.*)\)", category)
    inside = inside.group(1).strip() if inside else category.strip()
    group, _, kind = inside.partition(" - ")
    kind = re.sub(r"\s+", " ", kind or group).strip()
    kind = re.sub(r"\s+Fund$", "", kind)
    group = re.sub(r"\s*Schemes?$", "", group).strip()
    return group, kind
