"""Leave contact details in documents out of a reply nobody asked them for.

They are removed before the text reaches the model. Telling a model to keep something to
itself is not enough, and a detail it never saw cannot be quoted either.
"""

import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
NUMBER = r"\(?\+?\d(?:[\s().-]{0,3}\d){5,14}"
PHONE = re.compile(
    # An international number.
    r"(?<![\w+])(?:\+|00)\d(?:[\s().-]{0,3}\d){6,14}(?!\w)"
    # A Bhutanese mobile number, in groups or not.
    r"|(?<!\d)(?<!\d[.,-])(?:16|17|77)(?:[\s-]?\d){6}(?![,.-]?\d)"
)
# A number after a word that says what it is.
LABELLED = re.compile(
    rf"(\b(?:tel(?:ephone)?|phone|mobile|cell|fax|whatsapp|call|contact(?: no)?)\b"
    rf"[^\d\n+]{{0,20}}){NUMBER}(?!\w)",
    re.IGNORECASE,
)
NO_EMAIL = "[email address left out]"
NO_PHONE = "[phone number left out]"
# Questions in which a way to reach someone is, or may be, the answer.
ASKS = re.compile(
    r"\b(?:contact\w*|e-?mails?|phones?|telephone|mobile|whatsapp|fax|numbers?(?! of)|call|"
    r"reach|write to|get in touch|hotline|helpline|emergency|emergencies|urgent\w*|"
    r"report (?:it|this|a|an|to)|complain\w*|help ?desk|who (?:do|can|should|must) (?:i|we))\b",
    re.IGNORECASE,
)


def asks_for_contact(*questions: str) -> bool:
    return any(ASKS.search(question) for question in questions)


def without_contacts(text: str) -> str:
    text = EMAIL.sub(NO_EMAIL, text)
    text = PHONE.sub(NO_PHONE, text)
    return LABELLED.sub(lambda match: match[1] + NO_PHONE, text)
