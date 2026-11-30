import hashlib
import secrets
from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, field_validator
from sqlalchemy import text

from app.schemas.chat import Envelope, Language

TOPICS = ("Books", "Cafés", "Public transit", "Weather", "Parks", "Museums", "Local events",
          "Bakeries", "Libraries", "Cycling", "Walking", "Gardens", "Crafts", "Music", "Theatre",
          "Art", "Photography", "Markets", "Restaurants", "Repairs", "Sports", "Shopping")
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class Preferences(Envelope):
    name: Label | None = None
    language: Language | None = None
    locality: Label | None = None
    keywords: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("keywords")
    @classmethod
    def approved_topics(cls, values):
        if len(set(values)) != len(values) or any(value not in TOPICS for value in values):
            raise ValueError("Choose distinct approved topics.")
        return values


class Save(Preferences):
    consent: Literal[True]
    revision: datetime | None = None


class Erase(Envelope):
    confirm: Literal[True]
    revision: datetime


def describe(profile):
    if not profile:
        return "This browser has no saved preferences."
    labels = {"en-IN":"English", "hi-IN":"Hindi", "hinglish":"Hinglish", "ta-IN":"Tamil"}
    details = []
    for field, label in (("name","Preferred name"), ("language","Preferred language"), ("locality","Preferred locality")):
        value = profile[field]
        if value:
            details.append(f"{label}: {labels.get(value, value) if field == 'language' else value}.")
    if profile["keywords"]:
        details.append("Approved keywords: " + ", ".join(profile["keywords"]) + ".")
    return " ".join(details) or "Your profile has no saved preferences."


class StaleProfile(Exception):
    pass


def internal_id(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Profiles:
    def __init__(self, engine):
        self.engine = engine

    async def read(self, token):
        if not token or len(token) != 43:
            return None
        async with self.engine.connect() as db:
            result = await db.execute(text("SELECT name, language, locality, keywords, consented_at, updated_at "
                                           "FROM profiles WHERE user_id=:id AND consent"), {"id":internal_id(token)})
            return result.mappings().one_or_none()

    async def save(self, token, approved):
        values = approved.model_dump()
        creating = token is None and approved.revision is None
        if creating:
            token = secrets.token_urlsafe(32)
            sql = """INSERT INTO profiles(user_id,name,language,locality,keywords,consent,consented_at,updated_at)
                     VALUES(:id,:name,:language,:locality,:keywords,true,clock_timestamp(),clock_timestamp())"""
        elif token and approved.revision:
            sql = """UPDATE profiles SET name=:name,language=:language,locality=:locality,keywords=:keywords,
                     updated_at=clock_timestamp() WHERE user_id=:id AND updated_at=:revision AND consent"""
        else:
            raise StaleProfile
        async with self.engine.begin() as db:
            result = await db.execute(text(sql+" RETURNING name,language,locality,keywords,consented_at,updated_at"),
                                      {**values,"id":internal_id(token)})
            row = result.mappings().one_or_none()
            if row is None:
                raise StaleProfile
        return token, dict(row)

    async def erase(self, token, revision):
        async with self.engine.begin() as db:
            result = await db.execute(text("DELETE FROM profiles WHERE user_id=:id AND updated_at=:revision"),
                                      {"id":internal_id(token),"revision":revision})
            if result.rowcount != 1:
                raise StaleProfile
