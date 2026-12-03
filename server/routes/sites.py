import secrets
import time
from collections import deque
from urllib.parse import urlsplit

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse

from server.config import (
    MAX_SITE_CREATIONS_PER_WINDOW,
    SITE_CREATION_WINDOW_SECONDS,
    SITE_ID_BYTES,
)
from server.services.auth import require_owner
from server.services.storage import (
    get_site,
    get_site_stats,
    insert_site,
    list_sites,
    site_exists,
)
from server.state import site_creation_attempts, visitors

router = APIRouter()


@router.get("/sites")
async def list_owner_sites(request: Request):
    owner_id = require_owner(request)
    if not owner_id:
        return PlainTextResponse("Invalid API key", status_code=401)
    return {"sites": list_sites(owner_id)}


@router.get("/sites/{site_id}")
async def get_site_detail(site_id: str, request: Request):
    owner_id = require_owner(request)
    if not owner_id:
        return PlainTextResponse("Invalid API key", status_code=401)
    site = get_site(site_id)
    if not site:
        return PlainTextResponse("Site not found", status_code=404)
    if site.get("owner_id") != owner_id:
        return PlainTextResponse("Site not owned by this owner", status_code=403)
    return {
        "site_id": site["site_id"],
        "allowed_origins": site.get("allowed_origins"),
        "widget_config": site.get("widget_config"),
        "stats": get_site_stats(site_id),
    }


@router.get("/sites/{site_id}/status")
async def site_status(site_id: str):
    if not site_exists(site_id):
        return PlainTextResponse("Site not found", status_code=404)
    return {"exists": True}


@router.post("/sites")
async def create_site(request: Request):
    owner_id = require_owner(request)
    if not owner_id:
        return PlainTextResponse("Invalid API key", status_code=401)

    client_host = request.client.host if request.client else "unknown"
    now = time.monotonic()
    attempts = site_creation_attempts.setdefault(client_host, deque())
    while attempts and now - attempts[0] > SITE_CREATION_WINDOW_SECONDS:
        attempts.popleft()
    if len(attempts) >= MAX_SITE_CREATIONS_PER_WINDOW:
        return PlainTextResponse("Too many site creation requests", status_code=429)
    attempts.append(now)

    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    payload = payload if isinstance(payload, dict) else {}

    widget_config = payload.get("widget_config")
    if widget_config is not None and not isinstance(widget_config, dict):
        return PlainTextResponse("Invalid widget config", status_code=400)

    origins = payload.get("origins")
    if not isinstance(origins, list):
        single = payload.get("origin")
        origins = [single] if single else []
    normalized = []
    for origin in origins:
        value = _normalize_origin(origin)
        if value is False:
            return PlainTextResponse("Invalid website origin", status_code=400)
        if value:
            normalized.append(value)
    origins = normalized or None

    site_id = "site_" + secrets.token_urlsafe(SITE_ID_BYTES)
    site_record = {
        "site_id": site_id,
        "owner_id": owner_id,
        "allowed_origins": origins,
        "widget_config": widget_config,
    }
    insert_site(site_record)
    visitors[site_id] = set()

    return {
        "site_id": site_id,
    }


def _normalize_origin(origin):
    if not origin or not isinstance(origin, str):
        return None
    parsed_origin = urlsplit(origin)
    if parsed_origin.scheme not in {"http", "https"} or not parsed_origin.netloc:
        return False
    return f"{parsed_origin.scheme}://{parsed_origin.netloc}"
