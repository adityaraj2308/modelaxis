import os
import tempfile
import pytest
from cryptography.fernet import Fernet

# Ignore deployment .env when pytest is launched from the repository root.
os.environ["ENVIRONMENT"] = "development"
os.environ["COOKIE_SECURE"] = "false"
os.environ["FRONTEND_ORIGIN"] = "http://localhost:3000"
os.environ["MODEL_CATALOGUE_JSON"] = "[]"
os.environ["LOCAL_QUALIFICATION"] = "0"
_test_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_test_db.close()
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "sqlite:///" + _test_db.name.replace("\\", "/")
)
os.environ["REDIS_URL"] = os.environ.get("TEST_REDIS_URL", "")
os.environ["ENCRYPTION_KEY"] = Fernet.generate_key().decode()
os.environ["OLLAMA_MODELS"] = "first,second"
os.environ["OPENAI_MODELS"] = "test-cloud:1:2"
os.environ["RATE_LIMIT"] = "1000"

from app.db import Base, engine
from app.main import app
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def schema():
    from app.workers import celery

    celery.conf.task_always_eager = True
    if os.environ.get("TEST_REDIS_URL"):
        from redis import Redis

        Redis.from_url(os.environ["TEST_REDIS_URL"]).flushdb()
    from app.providers import _circuits

    _circuits.clear()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def client():
    with TestClient(app, headers={"Origin": "http://localhost:3000"}) as c:
        yield c


def account(client, email="owner@example.com"):
    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "correct horse battery",
            "workspace": "Test workspace",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["workspace_id"]


@pytest.fixture
def workspace(client):
    return account(client)


@pytest.fixture
def provider(monkeypatch):
    from app import providers

    calls = []

    async def complete(base, key, payload):
        calls.append(payload)
        return {
            "id": "chatcmpl-test",
            "object": "chat.completion",
            "created": 1,
            "model": payload["model"],
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": "Test fixture answer"},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
        }

    monkeypatch.setattr(providers, "complete", complete)
    return calls
