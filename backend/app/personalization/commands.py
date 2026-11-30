import re
from typing import Literal

from app.schemas.chat import Envelope


class ProfileCommand(Envelope):
    action: Literal["view", "language", "locality", "remove", "delete", "disable"]
    value: str | None = None


def parse_command(utterance):
    text = utterance.strip().rstrip(".!?").strip()
    known = {"what do you remember about me": "view", "remove that preference": "remove",
             "delete my profile": "delete", "disable personalization": "disable"}
    if text.casefold() in known:
        return ProfileCommand(action=known[text.casefold()])
    language = re.fullmatch(r"remember my preferred language is (english|hindi|hinglish|tamil)", text, re.I)
    if language:
        codes = {"english":"en-IN", "hindi":"hi-IN", "hinglish":"hinglish", "tamil":"ta-IN"}
        return ProfileCommand(action="language", value=codes[language[1].lower()])
    locality = re.fullmatch(r"save ([^\n]{1,80}) as my preferred locality", text, re.I)
    if locality:
        return ProfileCommand(action="locality", value=locality[1].strip())
    return None
