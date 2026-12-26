"""Chat moderation: fast word-list (English, Hindi, Hinglish) first, then the LLM; word list alone if the LLM is unavailable."""
import re
import unicodedata
import llm

ENGLISH = {"fuck", "fucker", "fucking", "motherfucker", "shit", "bullshit", "bitch", "bastard", "asshole", "dick",
           "cunt", "slut", "whore", "retard", "faggot", "nigger", "nigga", "wanker", "prick", "dumbass", "jackass"}
HINGLISH = {"chutiya", "chutiye", "chutia", "chootiya", "chotiya", "chutya", "chootia", "madarchod", "maderchod", "bhenchod", "behenchod", "bsdk",
            "bhosdike", "bhosdi", "bhosda", "gaand", "gand", "gandu", "lund", "lauda", "loda", "lodu", "randi",
            "harami", "haramkhor", "kamina", "kamine", "kutte", "kutiya", "suar",
            "chod", "chodu", "jhant", "jhatu", "bakchod", "chinal", "tmkc", "teri maa ki"}
HINDI = {"चुतिया", "चूतिया", "मादरचोद", "भेनचोद", "बहनचोद", "भोसड़ी", "भोसडीके", "गांड", "गाँड", "गांडू", "लौड़ा",
         "लंड", "रंडी", "हरामी", "हरामखोर", "कमीना", "कुतिया", "सूअर", "चोद", "झाट"}
STEMS = ["motherfuck", "fuck", "madarchod", "bhenchod", "behenchod", "chutiya", "chootiya", "bhosdi", "bakchod",
         "मादरचोद", "भेनचोद", "बहनचोद", "चुतिया", "चूतिया", "भोसड"]
LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i", "*": ""})


def _squash(s: str) -> str:
    return re.sub(r"(.)\1+", r"\1", s)


WORDS = {_squash(w) for w in ENGLISH | HINGLISH | HINDI}
PHRASES = {w for w in WORDS if " " in w}
SQUASHED_STEMS = [_squash(s) for s in STEMS]


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFC", text).lower().translate(LEET)
    t = re.sub(r"[^\w\s\u0900-\u097F]", " ", t)
    return _squash(re.sub(r"\s+", " ", t)).strip()


def wordlist_hit(text: str) -> bool:
    return any(_hit(variant) for variant in {text, text.replace("*", "u")})  # f*ck / sh*t style masking


def _hit(text: str) -> bool:
    norm = normalize(text)
    tokens = set(norm.split())
    if tokens & WORDS or any(p in norm for p in PHRASES):
        return True
    compact = norm.replace(" ", "")
    return any(s in compact for s in SQUASHED_STEMS)


SYSTEM = (
    "You moderate a family-friendly cricket fan chat. Messages may be English, Hindi (Devanagari) or Hinglish "
    "(Hindi in Latin script, often with creative spelling). Block abuse: profanity, slurs, sexual insults, "
    "harassment or threats towards anyone, including disguised spellings. Allow normal banter, criticism of play "
    "and cricket slang (e.g. 'what a shot', 'bowler is killing it', 'dhoni maar diya six'). "
    "Return JSON: {\"block\": true|false, \"reason\": \"short reason\"}."
)


async def moderate(text: str) -> dict:
    if wordlist_hit(text):
        return {"blocked": True, "by": "wordlist"}
    out = await llm.complete_json("moderation", SYSTEM, f"MESSAGE: {text}", max_tokens=60, wait=2, read_timeout=4)
    if out and out.get("block") is True:
        return {"blocked": True, "by": "ai"}
    return {"blocked": False, "by": "ai" if out else "wordlist"}
