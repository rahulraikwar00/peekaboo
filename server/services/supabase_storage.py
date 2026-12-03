import secrets
from datetime import datetime, timezone

from server.services.base_storage import Storage


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SupabaseStorage(Storage):
    """Storage backend backed by Supabase (Postgres) via the service-role client."""

    def __init__(self, client):
        self.db = client

    # --- owner api keys ---
    def owner_id_from_api_key(self, key_hash):
        result = (
            self.db.table("owner_api_keys")
            .select("owner_id")
            .eq("key_hash", key_hash)
            .is_("revoked_at", None)
            .limit(1)
            .execute()
        )
        return result.data[0]["owner_id"] if result.data else None

    def insert_owner_api_key(self, owner_id, key_hash):
        self.db.table("owner_api_keys").insert(
            {"owner_id": owner_id, "key_hash": key_hash}
        ).execute()

    def revoke_owner_api_key(self, key_hash) -> bool:
        from datetime import datetime, timezone

        result = (
            self.db.table("owner_api_keys")
            .update({"revoked_at": datetime.now(timezone.utc).isoformat()})
            .eq("key_hash", key_hash)
            .is_("revoked_at", None)
            .execute()
        )
        return bool(result.data)

    def has_active_api_keys(self, owner_id) -> bool:
        result = (
            self.db.table("owner_api_keys")
            .select("key_hash")
            .eq("owner_id", owner_id)
            .is_("revoked_at", None)
            .limit(1)
            .execute()
        )
        return bool(result.data)

    def upsert_owner(self, email: str, provider: str) -> str:
        result = (
            self.db.table("owners")
            .select("owner_id")
            .eq("email", email)
            .limit(1)
            .execute()
        )
        if result.data:
            owner_id = result.data[0]["owner_id"]
            self.db.table("owners").update({"provider": provider}).eq(
                "owner_id", owner_id
            ).execute()
            return owner_id
        # Insert; the default gen_random_uuid() fills owner_id in the DB.
        result = (
            self.db.table("owners")
            .insert({"email": email, "provider": provider})
            .execute()
        )
        if not result.data:
            raise RuntimeError("Could not create owner row")
        return result.data[0]["owner_id"]

    # --- sites ---
    def site_exists(self, site_id) -> bool:
        result = (
            self.db.table("sites").select("site_id").eq("site_id", site_id).limit(1).execute()
        )
        return bool(result.data)

    def get_site(self, site_id):
        result = (
            self.db.table("sites").select("*").eq("site_id", site_id).limit(1).execute()
        )
        return result.data[0] if result.data else None

    def insert_site(self, site_record):
        self.db.table("sites").insert(site_record).execute()

    def update_site(self, site_id, fields):
        allowed = {"allowed_origins", "widget_config"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return False
        result = (
            self.db.table("sites")
            .update(updates)
            .eq("site_id", site_id)
            .execute()
        )
        return bool(result.data)

    def list_sites(self, owner_id):
        result = (
            self.db.table("sites").select("*").eq("owner_id", owner_id).execute()
        )
        return result.data or []

    def sites_for_owner(self, owner_id):
        return self.list_sites(owner_id)

    def increment_messages_received(self, site_id):
        self.db.rpc("increment_site_messages", {"p_site_id": site_id}).execute()

    def increment_replies_sent(self, site_id):
        self.db.rpc("increment_site_replies", {"p_site_id": site_id}).execute()

    def stats(self, site_id):
        result = (
            self.db.table("site_stats")
            .select("*")
            .eq("site_id", site_id)
            .limit(1)
            .execute()
        )
        return result.data[0] if result.data else {
            "site_id": site_id,
            "messages_received": 0,
            "replies_sent": 0,
            "last_message_at": None,
        }

    # --- integrations ---
    def list_integrations(self, site_id):
        result = (
            self.db.table("integrations").select("*").eq("site_id", site_id).execute()
        )
        return [self._normalize_integration(r) for r in (result.data or [])]

    def get_integration(self, site_id, integration_id):
        result = (
            self.db.table("integrations")
            .select("*")
            .eq("site_id", site_id)
            .eq("id", integration_id)
            .limit(1)
            .execute()
        )
        return self._normalize_integration(result.data[0]) if result.data else None

    def find_integration_by_webhook_secret(self, secret):
        result = (
            self.db.table("integrations")
            .select("*")
            .eq("webhook_secret", secret)
            .limit(1)
            .execute()
        )
        return self._normalize_integration(result.data[0]) if result.data else None

    def insert_integration(self, record) -> str:
        integration_id = record.get(
            "integration_id", "itg_" + secrets.token_urlsafe(16)
        )
        row = dict(record)
        row["id"] = integration_id
        self.db.table("integrations").insert(
            {k: v for k, v in row.items() if k != "integration_id"}
        ).execute()
        return integration_id

    def update_integration(self, site_id, integration_id, fields) -> bool:
        result = (
            self.db.table("integrations")
            .update(fields)
            .eq("site_id", site_id)
            .eq("id", integration_id)
            .execute()
        )
        return bool(result.data)

    def delete_integration(self, site_id, integration_id) -> bool:
        result = (
            self.db.table("integrations")
            .delete()
            .eq("site_id", site_id)
            .eq("id", integration_id)
            .execute()
        )
        return bool(result.data)

    @staticmethod
    def _normalize_integration(row):
        if not row:
            return None
        d = dict(row)
        if "id" in d:
            d["integration_id"] = d.pop("id")
        return d

    # --- conversations ---
    def get_conversation(self, conversation_id):
        result = (
            self.db.table("conversations")
            .select("*")
            .eq("conversation_id", conversation_id)
            .limit(1)
            .execute()
        )
        return result.data[0] if result.data else None

    def get_conversation_by_integration_thread(self, site_id, integration_id, thread_id):
        thread_str = str(thread_id)
        # First, the column-based path (Telegram).
        result = (
            self.db.table("conversations")
            .select("*")
            .eq("site_id", site_id)
            .eq("integration_id", integration_id)
            .eq("telegram_thread_id", thread_str)
            .limit(1)
            .execute()
        )
        if result.data:
            return self._normalize_conversation(result.data[0])
        # Fall back to jsonb config lookup (Discord/Slack).
        result = (
            self.db.table("conversations")
            .select("*")
            .eq("site_id", site_id)
            .eq("integration_id", integration_id)
            .not_.is_("config", None)
            .execute()
        )
        for row in result.data or []:
            cfg = row.get("config") or {}
            if not isinstance(cfg, dict):
                continue
            if cfg.get("thread_id") == thread_str or cfg.get("ts") == thread_str:
                return self._normalize_conversation(row)
        return None

    def get_or_create_conversation(self, site_id, visitor_id, integration_id):
        result = (
            self.db.table("conversations")
            .select("*")
            .eq("site_id", site_id)
            .eq("visitor_id", visitor_id)
            .order("last_activity_at", desc=True)
            .limit(1)
            .execute()
        )
        if result.data:
            conv = result.data[0]
            resolved_integration = (
                integration_id
                if integration_id is not None
                else conv.get("integration_id")
            )
            self.db.table("conversations").update(
                {
                    "last_activity_at": _now(),
                    "integration_id": resolved_integration,
                }
            ).eq("conversation_id", conv["conversation_id"]).execute()
            conv["integration_id"] = resolved_integration
            return self._normalize_conversation(conv)
        conversation_id = "conv_" + secrets.token_urlsafe(16)
        self.db.table("conversations").insert(
            {
                "conversation_id": conversation_id,
                "site_id": site_id,
                "visitor_id": visitor_id,
                "integration_id": integration_id,
                "config": {},
                "last_activity_at": _now(),
            }
        ).execute()
        return {
            "conversation_id": conversation_id,
            "site_id": site_id,
            "visitor_id": visitor_id,
            "integration_id": integration_id,
            "config": {},
        }

    def update_conversation_integration_ref(self, conversation_id, integration_id, thread_id):
        self.db.table("conversations").update(
            {
                "integration_id": integration_id,
                "telegram_thread_id": str(thread_id) if thread_id is not None else None,
                "last_activity_at": _now(),
            }
        ).eq("conversation_id", conversation_id).execute()

    def update_conversation_provider_config(self, conversation_id, **fields):
        # Merge into existing config jsonb without clobbering other keys.
        result = (
            self.db.table("conversations")
            .select("config")
            .eq("conversation_id", conversation_id)
            .limit(1)
            .execute()
        )
        cfg = {}
        if result.data and isinstance(result.data[0].get("config"), dict):
            cfg = dict(result.data[0]["config"])
        for k, v in fields.items():
            if v is None:
                continue
            cfg[k] = v
        self.db.table("conversations").update(
            {"config": cfg, "last_activity_at": _now()}
        ).eq("conversation_id", conversation_id).execute()

    @staticmethod
    def _normalize_conversation(row):
        if not row:
            return None
        d = dict(row)
        if d.get("config") is None:
            d["config"] = {}
        return d

    def create_conversation(self, conversation_id, site_id, visitor_id):
        self.db.table("conversations").insert(
            {
                "conversation_id": conversation_id,
                "site_id": site_id,
                "visitor_id": visitor_id,
            }
        ).execute()
        return conversation_id

    # --- telegram update dedup ---
    def webhook_update_seen(self, update_id) -> bool:
        key = str(update_id)
        result = (
            self.db.table("telegram_updates")
            .select("update_id")
            .eq("update_id", key)
            .limit(1)
            .execute()
        )
        if result.data:
            return True
        try:
            self.db.table("telegram_updates").insert(
                {"update_id": key, "received_at": _now()}
            ).execute()
        except Exception:
            return True  # concurrent insert: another worker already processed it
        return False

    # --- pending replies ---
    def enqueue_reply(self, conversation_id, reply):
        self.db.table("pending_replies").insert(
            {"conversation_id": conversation_id, "reply": reply, "created_at": _now()}
        ).execute()

    def pending_replies(self, conversation_id):
        result = (
            self.db.table("pending_replies")
            .select("id, reply")
            .eq("conversation_id", conversation_id)
            .order("id")
            .execute()
        )
        return result.data or []

    def delete_pending_reply(self, reply_id):
        self.db.table("pending_replies").delete().eq("id", reply_id).execute()

    def purge_expired_pending_replies(self, older_than_iso) -> int:
        result = (
            self.db.table("pending_replies")
            .delete()
            .lt("created_at", older_than_iso)
            .execute()
        )
        return len(result.data or [])
