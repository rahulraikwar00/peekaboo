import pytest

import server.main as main


def pytest_configure(config):
    main.supabase = None


@pytest.fixture(autouse=True)
def _isolated_runtime(monkeypatch):
    monkeypatch.setenv(
        "ENCRYPTION_KEY",
        "M0gU7ZvT1wQ2fVz1rT2gB3jZ4lH5kL6mN7oP8qR9sT0=",
    )
    monkeypatch.setenv("STORAGE_BACKEND", "memory")
    main.supabase = None
    yield
    main.supabase = None
