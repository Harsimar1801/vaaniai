import hashlib
import re
import time

from fastapi import HTTPException

from app.api.connections import Selection, resolve


def route_key(call_sid):
    return "exotel:route:" + hashlib.sha256(call_sid.encode()).hexdigest()


def permitted(phone, allowlist):
    return bool(re.fullmatch(r"\+91[6-9][0-9]{9}", phone) and
                phone in {item.strip() for item in allowlist.split(",")})


class Forward:
    def __init__(self, call_sid, allowlist):
        self.call_sid = call_sid
        self.allowlist = allowlist
        self.pending = None

    async def handle(self, text, ctx, snapshot, redis):
        phrase = text.casefold().strip(" .!?")
        pending, self.pending = self.pending, None
        if pending and phrase in {"yes", "confirm", "हाँ", "ஆம்"}:
            choice, reviewed, expires = pending
            try:
                current = resolve(ctx, choice)
            except HTTPException:
                current = None
            if time.monotonic() > expires or current != reviewed:
                return "The selection expired. Please select the business again.", False
            # Bind to this call once; cap repeat attempts to the destination across calls.
            key = route_key(self.call_sid)
            cooldown = route_key(reviewed["phone"]) + ":cooldown"
            lua = """if redis.call('EXISTS',KEYS[1],KEYS[2],KEYS[3])>0 then return 0 end
            redis.call('SET',KEYS[1],ARGV[1],'EX',20)
            redis.call('SET',KEYS[2],'1','EX',600); redis.call('SET',KEYS[3],'1','EX',3600); return 1"""
            ok = await redis.eval(lua, 3, key, cooldown, key+":used", reviewed["phone"])
            return ("Requesting the connection.", True) if ok else ("A recent request already exists.", False)
        if not re.match(r"^(?:please )?(?:connect me to|connect to|call|transfer me to)\b", phrase):
            return None
        if not self.allowlist:
            return "Telephone forwarding is disabled for this demonstration.", False
        options = ctx.results[:ctx.visible_count]
        ordinal = {"first":0, "second":1, "third":2}
        row = next((r for r in options if r.name.casefold() == phrase.split(" to ")[-1].removeprefix("call ")), None)
        match = re.fullmatch(r"(?:please )?(?:connect me to|connect to|call|transfer me to) (?:the )?(first|second|third)(?: shop| business| option)?", phrase)
        if match and ordinal[match[1]] < len(options):
            row = options[ordinal[match[1]]]
        if not row or snapshot != ctx.snapshot_id or not snapshot:
            return "Please select a business from the current list.", False
        choice = Selection(snapshot=snapshot,business_id=row.business_id,method="dialler")
        try:
            dest = resolve(ctx, choice)
        except HTTPException:
            return "This listing has no confirmed public number.", False
        if not permitted(dest["phone"], self.allowlist):
            return "This number is outside the approved demonstration destinations.", False
        self.pending = choice, dest, time.monotonic()+30
        return f"Connect to {dest['name']}, number ending {dest['phone'][-4:]}? Say yes to confirm.", False
