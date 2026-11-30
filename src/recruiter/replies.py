import re

NOT_INTERESTED = [
    r"\bnot interested\b", r"\bnot looking\b", r"\bno,? thanks?\b", r"\bno thank you\b",
    r"\bdon'?t contact\b", r"\bplease stop\b", r"\bnot at the moment\b",
    "غير مهتم", "مش مهتم", "لا شكرا", "لا شكراً", "مش دلوقتي",
]
QUESTION_STARTS = ("is ", "are ", "what", "where", "when", "how", "can ", "could ", "do ",
                   "does ", "which", "will ", "هل", "ايه", "إيه", "كام", "فين", "امتى", "متى", "كيف")
INTERESTED = [r"\binterested\b", r"\byes\b", r"\bsure\b", r"\bsounds good\b", r"\bsend\b",
              "مهتم", "نعم", "اكيد", "أكيد", "تمام"]


def classify_reply(text: str) -> str:
    """Returns: not_interested | question | interested | unclear. 'No' always wins."""
    t = text.lower().strip()
    if any(re.search(p, t) for p in NOT_INTERESTED):
        return "not_interested"
    if "?" in t or "؟" in t or t.startswith(QUESTION_STARTS):
        return "question"
    if any(re.search(p, t) for p in INTERESTED):
        return "interested"
    return "unclear"