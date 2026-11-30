from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import Field, StringConstraints

from app.location.models import Coordinates, LocationState, Lookup
from app.schemas.chat import Envelope, Language, Message

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Amount = Annotated[float, Field(ge=0, allow_inf_nan=False)]


Category = Literal["phone_repair", "computer_repair", "bicycle_repair", "car_repair", "hospital", "pharmacy", "cafe", "bakery", "electrician", "plumber"]


class Task(Envelope):
    business_category: Category | None = None
    availability_requirement: Label | None = None
    current_task: Label | None = None
    intent: Label | None = None
    required_service: Label | None = None
    product_or_device: Label | None = None
    location: Label | None = None
    search_radius_km: Amount | None = None
    budget_inr: Amount | None = None
    urgency: Label | None = None
    quality_preferences: list[Label] = Field(default_factory=list, max_length=12)


class Business(Envelope):
    business_id: Label
    name: Label
    price_inr: Amount | None = None
    distance_km: Amount | None = None
    category: str | None = None
    address: str | None = None
    coordinates: Coordinates | None = None
    phone: str | None = None
    website: str | None = None
    rating: float | None = None
    review_count: int | None = None
    opening_hours: str | None = None
    availability: str | None = None
    sources: list[str] = Field(default_factory=list)
    retrieved_at: datetime | None = None
    conflicts: list[str] = Field(default_factory=list)
    ranking_reasons: list[str] = Field(default_factory=list)
    field_sources: dict[str, list[str]] = Field(default_factory=dict)
    updated_at: datetime | None = None
    reliability: float | None = None


class Decision(Envelope):
    retrieval: Literal["none", "current_weather", "business", "more_businesses", "unsupported_live"] = "none"
    kind: Literal["new_task", "modify", "clarification", "reference", "cancel", "follow_up"]
    detail: Literal["address", "phone", "distance_km", "opening_hours", "price_inr", "availability", "rating"] | None = None
    patch: Task = Field(default_factory=Task)
    reference: Literal["first", "second", "cheapest", "nearest", "another"] | None = None


class Context(Envelope):
    task: Task = Field(default_factory=Task)
    location: LocationState = Field(default_factory=LocationState)
    business_status: str | None = None
    visible_count: int = 3
    results: list[Business] = Field(default_factory=list, max_length=30)
    snapshot_id: UUID | None = None
    selected_business: Label | None = None
    pending_operations: list[Label] = Field(default_factory=list, max_length=10)

    def publish(self, results: list[Business]):
        if len(results) > 30 or len({r.business_id for r in results}) != len(results):
            raise ValueError("Expected at most 30 distinct businesses")
        self.results = list(results)
        self.snapshot_id = uuid4()
        self.selected_business = None

    def assistant_context(self):
        fields = {"business_id", "name", "category", "price_inr", "distance_km", "opening_hours", "availability"}
        data = self.model_dump(mode="json", exclude={"location", "results"})
        data["results"] = [item.model_dump(include=fields) for item in self.results[:self.visible_count]]
        return data

    def invalidate_search(self):
        self.publish([])
        self.business_status = None
        self.visible_count = 3
        self.pending_operations.clear()

    def set_location(self, location: LocationState, task_label: str | None):
        self.location = location.model_copy(update={"revision": uuid4()})
        self.task.location = task_label
        self.task.search_radius_km = location.radius_km
        self.invalidate_search()

    def apply(self, decision: Decision, seen: UUID | None, location_source="manual"):
        if decision.kind in {"new_task", "cancel"}:
            label = self.location.current.display_name[:200] if self.location.current else None
            self.task = Task(location=label, search_radius_km=self.task.search_radius_km)
            self.invalidate_search()
        if decision.kind in {"new_task", "modify", "clarification"}:
            changes = decision.patch.model_dump(exclude_unset=True)
            if "search_radius_km" in changes and not 1 <= (changes["search_radius_km"] or 0) <= 50:
                del changes["search_radius_km"]
            revised = Task.model_validate({**self.task.model_dump(), **changes})
            if revised != self.task:
                self.task = revised
                self.invalidate_search()
            if "location" in changes:
                value = changes["location"]
                pending = Lookup(query=value, source=location_source, status="review") if value and len(value) <= 160 else None
                if not self.location.current or value != self.location.current.display_name[:200]:
                    self.location = self.location.model_copy(update={"current": None, "pending": pending, "revision": uuid4()})
                    self.invalidate_search()
            radius = changes.get("search_radius_km")
            if radius is not None and 1 <= radius <= 50 and radius != self.location.radius_km:
                self.location = self.location.model_copy(update={"radius_km": radius, "revision": uuid4()})
        if decision.kind != "reference":
            return ""
        if not self.results or seen != self.snapshot_id:
            self.selected_business = None
            return "Ask which result the user means. The displayed list is unavailable or has changed."
        options = self.results[:self.visible_count]
        match = None
        if decision.reference in {"first", "second"}:
            index = int(decision.reference == "second")
            match = options[index] if index < len(options) else None
        elif decision.reference in {"cheapest", "nearest"}:
            field = "price_inr" if decision.reference == "cheapest" else "distance_km"
            known = [r for r in options if getattr(r, field) is not None]
            match = min(known, key=lambda r: getattr(r, field), default=None)
        elif decision.reference == "another":
            index = next((i for i, r in enumerate(options) if r.business_id == self.selected_business), -1)
            match = options[(index + 1) % len(options)]
            if match.business_id == self.selected_business:
                match = None
        if match is None:
            self.selected_business = None
            return "Ask for clarification. No matching alternative is available."
        self.selected_business = match.business_id
        return "Use the selected business from this result snapshot."


class Session(Envelope):
    session_id: UUID = Field(default_factory=uuid4)
    language: Language = "en-IN"
    context: Context = Field(default_factory=Context)
    transcript: list[Message] = Field(default_factory=list, max_length=8)
    generation_id: UUID | None = None
    pending_playback: str = Field(default="", max_length=2000)
    compacted_turns: int = 0
    earlier_turns: str = Field(default="", max_length=800)

    def remember(self, user: Message, reply: str):
        history = [*self.transcript, user, Message(role="assistant", content=reply.strip()[:2000])]
        while len(history) > 8 or sum(len(m.content) for m in history) > 6000:
            excerpt = f"User: {history[0].content[:100]} / Vaani: {history[1].content[:100]}"
            self.earlier_turns = (self.earlier_turns + "\n" + excerpt).strip()[-800:]
            history = history[2:]
            self.compacted_turns += 1
        self.transcript = history
