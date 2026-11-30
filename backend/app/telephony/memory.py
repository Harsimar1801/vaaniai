"""Consented phone preferences. Caller metadata alone never unlocks a profile."""
import base64
import hashlib
import hmac
import re

from sqlalchemy import text

from app.personalization.commands import parse_command
from app.personalization.profile import Preferences, Save, TOPICS, describe, internal_id, StaleProfile


class PhoneMemory:
    def __init__(self, state, number):
        self.state = state
        key = state.settings.phone_profile_secret.get_secret_value().encode()
        self.key = key if len(key) >= 32 and re.fullmatch(r"\+[1-9]\d{6,14}", number or "") else None
        self.identity = hmac.digest(key, ("caller:"+number).encode(), "sha256").hex() if self.key else None
        self.digits = self.token = self.pending = None

    async def digit(self, value):
        if self.digits is not None and value == "*":
            self.digits = None
            return "Continuing as a guest."
        if self.digits is None or not re.fullmatch(r"[0-9]", value):
            return None
        self.digits += value
        if len(self.digits) != 8:
            return None
        credential = hmac.digest(self.key, (self.identity+":"+self.digits).encode(), "sha256")
        self.digits = None
        token = base64.urlsafe_b64encode(credential).decode().rstrip("=")
        counter = "profile:attempts:"+self.identity
        count = await self.state.connections.redis.eval(
            "local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],900) end; return n",
            1, counter)
        if count > 5:
            return "Profile access is temporarily limited."
        async with self.state.profiles.engine.connect() as db:
            owner = await db.scalar(text("SELECT user_id FROM profiles WHERE phone_identifier=:p"), {"p":self.identity})
        if owner and not hmac.compare_digest(owner,internal_id(token)):
            return "Profile access was unsuccessful."
        self.token = token
        return "Profile unlocked." if owner else "Ready. Ask me to save a preference."

    async def command(self, utterance):
        phrase = utterance.strip(" .!?").casefold()
        pending, self.pending = self.pending, None
        if pending and phrase in {"yes","confirm","हाँ","ஆம்"}:
            action, prefs, revision = pending
            try:
                if action in ("delete","disable"):
                    await self.state.profiles.erase(self.token, revision)
                    self.token = None
                    return "Your profile was deleted."
                approved = Save(**prefs, consent=True, revision=revision)
                if revision:
                    await self.state.profiles.save(self.token, approved)
                else:
                    async with self.state.profiles.engine.begin() as db:
                        result = await db.execute(text("""INSERT INTO profiles
                            (user_id,phone_identifier,name,language,locality,keywords,consent,consented_at,updated_at)
                            VALUES(:uid,:phone,:name,:language,:locality,:keywords,true,now(),now())
                            ON CONFLICT DO NOTHING"""),
                            dict(prefs,uid=internal_id(self.token),phone=self.identity))
                        if result.rowcount != 1:
                            raise StaleProfile
                return "Your approved preferences were saved."
            except StaleProfile:
                return "The profile changed. Please review your preferences again."
        cmd = parse_command(utterance)
        custom = re.fullmatch(r"(remember my name is|remove keyword|save keyword) (.{1,80})", utterance.strip(" .!?"),re.I)
        if phrase == "open my profile" or ((cmd or custom) and not self.token):
            if not self.key:
                return "Phone profiles are unavailable. You can continue as a guest."
            self.token = None
            self.digits = ""
            return "Use the keypad to enter your private eight digit PIN, or choose one for a new profile. Press star to cancel. Please do not speak the PIN."
        if not (cmd or custom):
            return None
        profile = await self.state.profiles.read(self.token)
        prefs = {k:profile[k] for k in Preferences.model_fields} if profile else Preferences().model_dump()
        revision = profile["updated_at"] if profile else None
        if custom:
            operation, value = custom.groups()
            if operation.lower() == "remember my name is":
                action, prefs["name"] = "name", value
            else:
                topic = next((t for t in TOPICS if t.casefold()==value.casefold()), None)
                if not topic:
                    return "That keyword is outside the approved topics."
                action = operation.lower()
                keywords = [k for k in prefs["keywords"] if k != topic]
                prefs["keywords"] = keywords + ([topic] if action=="save keyword" else [])
                if len(prefs["keywords"]) > 20:
                    return "Remove a keyword before adding another."
        else:
            action, value = cmd.action, cmd.value
            if action == "view":
                return describe(profile) if profile else "You have no saved preferences."
            if action == "remove":
                return "Say remove keyword followed by its name, or delete my profile."
            if action in ("delete","disable") and not profile:
                return "You have no saved profile."
            if value:
                prefs[action] = value
        self.pending = action, prefs, revision
        if action in ("delete","disable"):
            return "Delete all your saved preferences? Say yes to confirm."
        return f"Update {action} to {value} in your persistent phone profile? Say yes to confirm."
