import asyncio
import os

from fastapi import APIRouter, Request, Response

from app.schemas.status import Health, Status

router = APIRouter()


@router.get("/health", response_model=Health)
async def health():
    return Health()


@router.get("/api/v1/status", response_model=Status, responses={503: {"model": Status}})
async def status(request: Request, response: Response):
    services = request.app.state.connections
    postgres, redis = await asyncio.gather(
        services.available(services.postgres_ping(), "postgres"),
        services.available(services.redis_ping(), "redis"),
    )
    response.headers["Cache-Control"] = "no-store"
    response.status_code = 200 if postgres and redis else 503
    return Status(postgres="connected" if postgres else "unavailable",
                  redis="connected" if redis else "unavailable")


@router.get("/api/v1/input-options")
async def input_options(request: Request):
    config = request.app.state.settings
    return {"wispr_mode": config.wispr_integration_mode if config.wispr_enabled else "disabled",
            "stt_provider": config.stt_provider}


@router.get("/api/v1/telephony/status")
async def telephone_status(request: Request):
    if request.app.state.settings.telephony_provider == "exotel":
        return {"state":"configured_unverified","provider":"exotel","incoming":None,"bridging":None if os.getenv("EXOTEL_TRANSFER_CONFIGURED") else False,
                "outbound_enquiries":False,"mode":request.app.state.settings.exotel_mode}

    return {"state": "disabled", "provider": None, "incoming": False, "bridging": False,
            "outbound_enquiries": False, "reason": "no_authorized_carrier"}


@router.get("/api/v1/readiness")
async def readiness(request: Request, response: Response):
    """Configuration plus local store probes. Never spends external provider credits."""
    cfg = request.app.state.settings
    store = await status(request, Response())
    response.headers["Cache-Control"] = "no-store"
    def configured(value):
        return "configured" if value else "unconfigured"
    groq = configured(cfg.groq_api_key.get_secret_value().strip())
    tel = cfg.telephony_provider == "exotel"
    carrier_state = configured(os.getenv("EXOTEL_SECRET_PRESENT")) if tel else "disabled"
    if carrier_state == "configured" and cfg.exotel_mode == "mock":
        carrier_state = "mock"
    voice_state = "disabled"
    if tel:
        if cfg.telephony_tts_provider == "espeak-ng":
            voice_state = "configured (local eSpeak NG)"
        elif os.getenv("AZURE_SPEECH_CONFIGURED_KEY") and os.getenv("AZURE_SPEECH_CONFIGURED_REGION"):
            voice_state = "configured (Azure, local fallback)"
        else:
            voice_state = "Azure unconfigured (local fallback)"
    return {"postgresql":"available" if store.postgres=="connected" else "failed",
            "redis":"available" if store.redis=="connected" else "failed",
            "groq_llm":groq, "groq_stt":groq, "browser_tts":"device_check_required",
            "telephone_tts":voice_state,
            "exotel":carrier_state,
            "wispr_host":"configured" if cfg.wispr_enabled and cfg.wispr_integration_mode=="host_dictation" else "disabled",
            "web_search":configured(cfg.tavily_api_key.get_secret_value().strip()), "nominatim":configured(cfg.nominatim_url and cfg.osm_user_agent),
            "overpass":configured(cfg.overpass_url),"weather":"configured" if cfg.open_meteo_enabled else "disabled"}
