from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.personalization.profile import describe, Erase, Save, StaleProfile, TOPICS

COOKIE = "__Host-vaani-profile"


def browser_token(connection):
    origin = connection.headers.get("origin")
    if origin and origin not in connection.app.state.origins:
        return None
    if connection.headers.get("sec-fetch-site") == "cross-site":
        return None
    if connection.scope["type"] == "websocket":
        if not origin:
            return None
    elif connection.headers.get("x-vaani-profile") != "1":
        return None
    return connection.cookies.get(COOKIE)


def private_request(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if request.headers.get("x-vaani-profile") != "1" or request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Open Privacy on this site.")
    origin = request.headers.get("origin")
    if origin and origin not in request.app.state.origins:
        raise HTTPException(403, "Unknown profile origin.")


router = APIRouter(prefix="/api/v1/profile", dependencies=[Depends(private_request)])


@router.get("")
async def read(request: Request, response: Response, readback: bool = False):
    token = request.cookies.get(COOKIE)
    profile = await request.app.state.profiles.read(token)
    if token and not profile:
        response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
    return {"profile":profile, "topics":TOPICS, **({"readback":describe(profile)} if readback else {})}


@router.post("")
async def save(body: Save, request: Request, response: Response):
    try:
        token, profile = await request.app.state.profiles.save(request.cookies.get(COOKIE), body)
    except StaleProfile:
        raise HTTPException(409, "Preferences changed. Reload and review them again.") from None
    response.set_cookie(COOKIE, token, max_age=31536000, secure=True, httponly=True, samesite="strict")
    return profile


@router.delete("", status_code=204)
async def erase(body: Erase, request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Browser profile credential required.")
    try:
        await request.app.state.profiles.erase(token, body.revision)
    except StaleProfile:
        raise HTTPException(409, "Preferences changed. Reload and review them again.") from None
    response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
