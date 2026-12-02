import os

from dotenv import load_dotenv

load_dotenv()


def storage_backend() -> str:
    """Return 'supabase', 'sqlite', or 'memory'.

    Explicit STORAGE_BACKEND wins; otherwise Supabase credentials select
    'supabase' and everything else defaults to 'sqlite'.
    """
    explicit = (os.getenv("STORAGE_BACKEND") or "").strip().lower()
    if explicit in {"supabase", "sqlite", "memory"}:
        return explicit
    if os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
        return "supabase"
    return "sqlite"


def storage_forced_supabase() -> bool:
    """True only when the operator explicitly requested Supabase via
    STORAGE_BACKEND=supabase. Used to fail loudly on the server instead of
    silently running in-memory when Supabase credentials are missing."""
    return (os.getenv("STORAGE_BACKEND") or "").strip().lower() == "supabase"


def sqlite_url() -> str:
    return os.getenv("DATABASE_URL") or "peekaboo.db"
