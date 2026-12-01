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


# ---------------------------------------------------------------- answering questions
INTENTS = {
    "location": [r"\blocation\b", r"\bwhere\b", r"\bon-?site\b", r"\bremote\b", r"\bhybrid\b",
                 r"\boffice\b", r"\bwork from home\b", "فين", "مكان", "موقع", "عن بعد",
                 "ريموت", "هايبرد", "مقر"],
    "working_hours": [r"\bhours\b", r"\bworking days\b", r"\bschedule\b", r"\bshifts?\b",
                      r"\bweekends?\b", "ساعات", "مواعيد", "أيام العمل", "ورديات"],
    "role_type": [r"\bfull[- ]?time\b", r"\bpart[- ]?time\b", r"\bcontract\b", r"\bpermanent\b",
                  r"\brole type\b", r"\bjob type\b", "دوام كامل", "دوام جزئي", "نوع الوظيفة"],
}
# Anything touching these is never auto-answered; a human handles it.
ESCALATE = [r"\bsalary\b", r"\bpay\b", r"\bcompensation\b", r"\bbenefits?\b", r"\bpackage\b",
            r"\binsurance\b", r"\bbonus\b", r"\bvisa\b", r"\bnotice period\b",
            r"\bwhich company\b", r"\bwho is the client\b", r"\bcompany name\b",
            r"\bapply\b", r"\bcv\b", r"\bresume\b", r"\blink\b", r"\bemail\b",
            "مرتب", "راتب", "مزايا", "تأمين", "بونص", "اسم الشركة", "مين الشركة"]
ANSWER_WRAP = {
    "en": "Hi {first_name}, thanks for your question! {answers} Let me know if you have any other questions or would like to go ahead and apply.",
    "ar": "أهلاً {first_name}، شكراً على سؤالك! {answers} أخبرني إن كان لديك أي أسئلة أخرى أو ترغب في التقديم.",
}


def answer_question(role, text: str, name: str) -> str | None:
    """Answer only from the approved FAQ. Returns None (= escalate to a human) if unsure."""
    t = text.lower()
    if any(re.search(p, t) for p in ESCALATE):
        return None
    faq = role.faq_ar if role.language == "ar" else role.faq
    asked = [k for k, pats in INTENTS.items() if any(re.search(p, t) for p in pats)]
    if not asked or any(k not in faq for k in asked):
        return None
    answers = " ".join(faq[k] for k in asked)
    return ANSWER_WRAP.get(role.language, ANSWER_WRAP["en"]).format(
        first_name=name.split()[0], answers=answers)