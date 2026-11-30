from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field
from redis.exceptions import RedisError

from app.search.discovery import discover
from app.ai.provider import ProviderError
from app.location.geocoding import lookup
from app.location.models import Coordinates, Location, LocationState, PlaceQuery, Radius
from app.schemas.chat import Envelope

router = APIRouter(prefix="/api/v1/sessions/{session_id}/location")


class Change(Envelope):
    revision: UUID


class Search(Change):
    action: Literal["lookup"]
    query: PlaceQuery
    source: Literal["manual", "saved", "spoken"] = "manual"


class Confirm(Change):
    action: Literal["confirm"]
    candidate: int | None = Field(default=None, ge=0, lt=5)


class GPS(Change):
    action: Literal["gps"]
    coordinates: Coordinates
    accuracy_m: float = Field(ge=0, allow_inf_nan=False)


class SetRadius(Change):
    action: Literal["radius"]
    radius_km: Radius


LocationChange = Annotated[Search | Confirm | GPS | SetRadius, Field(discriminator="action")]


def location_error(error):
    status = {"session_ended": 404, "stale_location": 409, "busy": 409, "invalid_selection": 422}
    return HTTPException(status.get(error.code, 503), str(error))


@router.get("", response_model=LocationState)
async def read_location(session_id: UUID, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        return (await request.app.state.sessions.get(session_id)).context.location
    except ProviderError as exc:
        raise location_error(exc) from None
    except RedisError:
        raise HTTPException(503, "Temporary session storage is unavailable.") from None


@router.post("", response_model=LocationState)
async def revise_location(session_id: UUID, change: LocationChange, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    state = request.app.state
    pending = None
    try:
        if isinstance(change, Search):
            session = await state.sessions.get(session_id)
            if change.revision != session.context.location.revision:
                raise ProviderError("stale_location", "Location changed. Review the current location and try again.")
            if change.source == "spoken":
                prior = session.context.location.pending
                if not prior or prior.source != "spoken" or prior.query != change.query:
                    raise ProviderError("invalid_selection", "Review the spoken location or enter a place name.")
            pending = await lookup(state.geocoder, change.query, change.source)

        def edit(location, label):
            if pending:
                return location.model_copy(update={"pending": pending, "current": None}), pending.query
            if isinstance(change, SetRadius):
                return location.model_copy(update={"radius_km": change.radius_km}), label
            if isinstance(change, GPS):
                point = Coordinates(latitude=round(change.coordinates.latitude, 2),
                                    longitude=round(change.coordinates.longitude, 2))
                current = Location(display_name="Approximate browser location", coordinates=point,
                                   accuracy_m=change.accuracy_m + 800, source="gps", confirmed=True)
            else:
                query = location.pending
                if not query:
                    raise ProviderError("invalid_selection", "Enter a location first.")
                if change.candidate is None:
                    current = Location(display_name=query.query, source=query.source, confirmed=True)
                elif change.candidate < len(query.candidates):
                    current = Location(**query.candidates[change.candidate].model_dump(),
                                       source=query.source, confirmed=True)
                else:
                    raise ProviderError("invalid_selection", "Choose an available location.")
            return location.model_copy(update={"current": current, "pending": None}), current.display_name[:200]

        updated = await state.sessions.update_location(session_id, change.revision, edit)
        latest = await state.sessions.get(session_id)
        if updated.current and updated.current.coordinates and latest.context.task.business_category:
            async with state.sessions.turn(session_id) as session:
                if session.context.location.revision == updated.revision and session.context.task.business_category:
                    await discover(session.context, state.business_providers, getattr(state, 'web_search', None), state.geocoder, session.language)
        return updated
    except ProviderError as exc:
        raise location_error(exc) from None
    except RedisError:
        raise HTTPException(503, "Temporary session storage is unavailable.") from None
