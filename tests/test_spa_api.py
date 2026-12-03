import pytest
from fastapi.testclient import TestClient

from server import main
from server.services.session import make_session_cookie


@pytest.fixture(autouse=True)
def reset_state():
    for value in (
        main.sites,
        main.owner_api_keys,
        main.site_creation_attempts,
        main.conversations,
        main.integrations,
        main.pending_replies,
        main.site_stats,
        main.visitors,
        main.visitor_info,
        main.telegram_updates,
    ):
        value.clear()


def _client_with_session(owner_id="owner-spa"):
    client = TestClient(main.app)
    client.headers["Cookie"] = make_session_cookie(owner_id)
    return client


def test_api_key_login_sets_session_and_me_works():
    with TestClient(main.app) as client:
        api_key = main.mint_owner_api_key("owner-login")
        response = client.post("/api/auth/login", json={"api_key": api_key})
        assert response.status_code == 200, response.text
        assert response.json()["owner_id"] == "owner-login"

        me = client.get("/api/me")
        assert me.status_code == 200
        assert me.json() == {"owner_id": "owner-login"}


def test_api_key_login_rejects_bad_key():
    with TestClient(main.app) as client:
        response = client.post("/api/auth/login", json={"api_key": "nope"})
        assert response.status_code == 401


def test_site_settings_update_origins_and_widget_config():
    with _client_with_session() as client:
        created = client.post(
            "/api/sites",
            json={"origins": ["https://example.test/path"]},
        )
        assert created.status_code == 200, created.text
        site_id = created.json()["site_id"]

        updated = client.patch(
            f"/api/sites/{site_id}",
            json={
                "origins": ["https://example.test", "http://localhost:3000/"],
                "widget_config": {
                    "title": "Support",
                    "greeting": "Hello!",
                    "color": "#112233",
                    "secret": "ignored",
                },
            },
        )
        assert updated.status_code == 200, updated.text

        detail = client.get(f"/api/sites/{site_id}").json()
        assert detail["allowed_origins"] == [
            "https://example.test",
            "http://localhost:3000",
        ]
        assert detail["widget_config"] == {
            "title": "Support",
            "greeting": "Hello!",
            "color": "#112233",
        }


def test_widget_config_is_public_but_whitelisted():
    with _client_with_session() as client:
        site_id = client.post(
            "/api/sites",
            json={"widget_config": {"title": "Support"}},
        ).json()["site_id"]

    main.sites[site_id]["widget_config"]["secret"] = "do-not-leak"

    with TestClient(main.app) as public:
        response = public.get(f"/v1/widget/config/{site_id}")
        assert response.status_code == 200
        body = response.json()
        assert body == {"title": "Support", "site_id": site_id}


def test_site_settings_reject_invalid_origin_and_color():
    with _client_with_session() as client:
        site_id = client.post("/api/sites", json={}).json()["site_id"]

        bad_origin = client.patch(
            f"/api/sites/{site_id}",
            json={"origins": ["javascript:alert(1)"]},
        )
        assert bad_origin.status_code == 400

        bad_color = client.patch(
            f"/api/sites/{site_id}",
            json={"widget_config": {"color": "red; background: url(x)"}},
        )
        assert bad_color.status_code == 400


def test_only_telegram_can_be_created():
    with _client_with_session() as client:
        site_id = client.post("/api/sites", json={}).json()["site_id"]
        for provider in ("discord", "slack"):
            response = client.post(
                f"/api/sites/{site_id}/integrations",
                json={
                    "provider": provider,
                    "token": "token",
                    "chat_id": "123",
                    "channel_id": "123",
                    "public_key": "key",
                    "signing_secret": "secret",
                },
            )
            assert response.status_code == 400
            assert "Only Telegram" in response.json()["error"]


def test_site_settings_are_owner_scoped():
    with _client_with_session("owner-a") as client:
        site_id = client.post("/api/sites", json={}).json()["site_id"]

    with _client_with_session("owner-b") as other:
        response = other.patch(
            f"/api/sites/{site_id}",
            json={"origins": ["https://evil.test"]},
        )
        assert response.status_code == 404
