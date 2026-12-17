"""Synthetic cloud-only profile. No live provider credentials or inference."""

import ssl, secrets, httpx

origin = "https://localhost:19444"
with httpx.Client(
    base_url=origin,
    headers={"Origin": origin},
    verify=ssl.create_default_context(cafile="../cloud.crt"),
    trust_env=False,
    timeout=40,
) as c:
    r = c.get("/backend/api/models")
    r.raise_for_status()
    assert [m["id"] for m in r.json()] == ["openai/fixture-only"]
    print("cloud-only catalogue, no Ollama")
    r = c.post(
        "/backend/api/auth/register",
        json=dict(
            email=secrets.token_hex(12) + "@example.test",
            password=secrets.token_urlsafe(24),
            workspace="Cloud profile check",
        ),
    )
    r.raise_for_status()
    c.headers["X-Workspace-ID"] = r.json()["workspace_id"]
    r = c.post(
        "/v1/chat/completions",
        json=dict(
            model="openai/fixture-only", messages=[dict(role="user", content="hello")]
        ),
    )
    assert r.status_code == 422 and "provider key" in r.text
    print("missing BYOK credential refused", r.status_code)
