from contextlib import asynccontextmanager

import httpx

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.personalization.profile import Profiles
from app.api.profile import router as profile_router
from app.api.connections import router as connections_router
from app.api.transfer import router as transfer_router
from app.api.location import router as location_router
from app.location.geocoding import Nominatim
from app.search.business import Overpass
from app.search.tavily import Tavily
from app.search.weather import OpenMeteo
from app.api.voice import router as voice_router
from app.speech.transcription import GroqWhisper
from app.api.sessions import router as session_router
from app.conversation.store import Sessions
from app.api.routes import router
from app.api.chat import router as chat_router
from app.ai.groq import GroqProvider
from app.config.settings import Settings
from app.core.connections import Connections
from app.core.logging import logger


def create_app(settings: Settings | None = None):
    settings = settings or Settings()
    origins = [str(origin).rstrip("/") for origin in settings.cors_origins]

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.connections = Connections(settings)
        app.state.profiles = Profiles(app.state.connections.db)
        app.state.sessions = Sessions(app.state.connections.redis, settings)
        logger.info("backend_started")
        try:
            async with httpx.AsyncClient(base_url="https://api.groq.com/openai/v1/", timeout=10) as client:
                app.state.business_providers = [Overpass(settings.overpass_url, client, app.state.connections.redis)] if settings.overpass_url else []
                key = settings.tavily_api_key.get_secret_value().strip()
                app.state.web_search = Tavily(key, client, app.state.connections.redis) if key else None
                app.state.weather = OpenMeteo(client, app.state.connections.redis) if settings.open_meteo_enabled else None
                app.state.geocoder = Nominatim(settings.nominatim_url, settings.osm_user_agent,
                                                   client, app.state.connections.redis)
                app.state.stt = GroqWhisper(settings, client)
                app.state.llm = GroqProvider(settings, client)
                yield
        finally:
            await app.state.connections.close()
            logger.info("backend_stopped")

    app = FastAPI(title="Vaani AI", version="0.1.0", lifespan=lifespan)
    app.state.transfers = {}
    app.include_router(transfer_router)
    app.include_router(connections_router)
    app.include_router(router)
    app.include_router(chat_router)
    app.include_router(session_router)
    app.include_router(voice_router)
    app.include_router(location_router)
    app.include_router(profile_router)
    app.state.settings = settings
    app.state.origins = origins

    @app.middleware("http")
    async def log_response(request: Request, call_next):
        try:
            response = await call_next(request)
        except Exception:
            logger.error("request_failed")
            response = JSONResponse({"detail": "Internal server error"}, status_code=500)
        logger.info("request_completed", extra={"status": response.status_code})
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        return JSONResponse({"detail": "Invalid request"}, status_code=422)

    app.add_middleware(CORSMiddleware,
                       allow_origins=origins,
                       allow_methods=["GET", "POST", "DELETE"], allow_headers=["Accept", "Content-Type"])
    return app
