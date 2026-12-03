import logging
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
WIDGET_ROOT = BASE_DIR / "widget"

MAX_MESSAGE_BYTES = 4096
MAX_VISITORS_PER_SITE = 1000
MAX_MESSAGES_PER_WINDOW = 20
RATE_WINDOW_SECONDS = 10
MAX_SITE_CREATIONS_PER_WINDOW = 2
SITE_CREATION_WINDOW_SECONDS = 3600
SITE_ID_BYTES = 24
OPERATOR_TOKEN_BYTES = 48
CONVERSATION_ID_BYTES = 24
INTEGRATION_ID_BYTES = 16

# Secret used to sign short-lived visitor subscription tokens. If unset, it is
# derived deterministically from ENCRYPTION_KEY so self-hosted deploys get a
# stable secret without extra configuration.
SIGNING_SECRET = os.getenv("WIDGET_SIGNING_SECRET") or (
    (os.getenv("ENCRYPTION_KEY") or "").strip().encode()
)
VISITOR_TOKEN_TTL_SECONDS = int(os.getenv("VISITOR_TOKEN_TTL_SECONDS", "900"))

logger = logging.getLogger("peekaboo")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

supabase: Client | None = None
if os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
    supabase = create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SERVICE_ROLE_KEY"],
    )
    logger.info("Supabase URL: %s", os.environ["SUPABASE_URL"])
    logger.info(
        "Supabase persistence enabled. url_host=%s",
        urlsplit(os.environ["SUPABASE_URL"]).netloc,
    )
else:
    logger.warning(
        "Supabase persistence DISABLED (SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY "
        "missing); running in-memory only."
    )


def validate_runtime_settings():
    """Fail fast on missing secrets in production, warn in development."""
    production = os.getenv("ENV", "development").strip().lower() in {
        "production",
        "prod",
    }
    encryption_key = (os.getenv("ENCRYPTION_KEY") or "").strip()
    if not encryption_key:
        message = (
            "ENCRYPTION_KEY is not set. Integration credentials and visitor "
            "tokens cannot be secured. Generate one with: python -c \"from "
            "cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
        )
        if production:
            raise RuntimeError(message)
        logger.warning(message)
    if not SIGNING_SECRET:
        message = (
            "No signing secret configured. Set WIDGET_SIGNING_SECRET (or "
            "ENCRYPTION_KEY) so visitor WebSocket tokens cannot be forged."
        )
        if production:
            raise RuntimeError(message)
        logger.warning(message)


def public_base_url(request, server_url=None):
    for key in ("PEEKABOO_SERVER_URL", "PUBLIC_BASE_URL"):
        configured = (os.getenv(key) or "").strip()
        if configured:
            return configured.rstrip("/")
    server_url = (server_url or "").strip()
    if server_url:
        return server_url.rstrip("/")
    if request is not None:
        logger.warning(
            "Neither PEEKABOO_SERVER_URL nor PUBLIC_BASE_URL nor a server_url was "
            "provided; falling back to request base_url (%s). Set one of them to "
            "your public domain for correct OAuth redirects and webhook URLs.",
            str(request.base_url).rstrip("/"),
        )
        return str(request.base_url).rstrip("/")
    raise RuntimeError("PEEKABOO_SERVER_URL or PUBLIC_BASE_URL is not set")


def get_supabase_client():
    main_module = sys.modules.get("server.main")
    if main_module is not None and hasattr(main_module, "supabase"):
        return main_module.supabase
    return supabase
