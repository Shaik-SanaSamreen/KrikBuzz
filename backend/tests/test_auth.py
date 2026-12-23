from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.user import User


@pytest.mark.asyncio
async def test_health_preserved(client: AsyncClient) -> None:
    response = await client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_signup_creates_fan_and_hides_password_hash(client: AsyncClient) -> None:
    response = await client.post(
        "/api/auth/signup",
        json={
            "email": "FanOne@Example.com",
            "password": "StrongPassword123",
            "name": "Fan One",
            "role": "admin",  # Attempted privilege escalation must be ignored
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert isinstance(body["token"], str) and len(body["token"]) > 20
    assert body["user"]["email"] == "fanone@example.com"
    assert body["user"]["name"] == "Fan One"
    assert body["user"]["role"] == "fan"
    assert "password_hash" not in body["user"]
    assert "password" not in body["user"]


@pytest.mark.asyncio
async def test_signup_duplicate_email_returns_409(client: AsyncClient) -> None:
    payload = {"email": "dup@example.com", "password": "StrongPassword123", "name": "Dup"}
    first = await client.post("/api/auth/signup", json=payload)
    assert first.status_code == 201

    second = await client.post("/api/auth/signup", json=payload)
    assert second.status_code == 409


@pytest.mark.asyncio
async def test_login_success_and_invalid_credentials(client: AsyncClient) -> None:
    await client.post(
        "/api/auth/signup",
        json={"email": "login@example.com", "password": "CorrectPassword1", "name": "Login User"},
    )

    ok = await client.post(
        "/api/auth/login",
        json={"email": "LOGIN@example.com", "password": "CorrectPassword1"},
    )
    assert ok.status_code == 200
    assert "token" in ok.json()
    assert ok.json()["user"]["email"] == "login@example.com"

    wrong_pw = await client.post(
        "/api/auth/login",
        json={"email": "login@example.com", "password": "WrongPassword"},
    )
    unknown_email = await client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword"},
    )
    assert wrong_pw.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_pw.json()["detail"] == unknown_email.json()["detail"]


@pytest.mark.asyncio
async def test_token_validation_and_role_enforcement(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    # Missing token
    no_auth = await client.get("/api/auth/me")
    assert no_auth.status_code == 401

    # Invalid token
    bad_auth = await client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert bad_auth.status_code == 401

    # Fan signup -> can access /me, forbidden from /admin-check
    signup = await client.post(
        "/api/auth/signup",
        json={"email": "fanrole@example.com", "password": "StrongPassword123", "name": "Fan"},
    )
    fan_token = signup.json()["token"]
    fan_id = signup.json()["user"]["id"]

    me_resp = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {fan_token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["role"] == "fan"

    admin_denied = await client.get(
        "/api/auth/admin-check",
        headers={"Authorization": f"Bearer {fan_token}"},
    )
    assert admin_denied.status_code == 403

    # Expired token
    expired_token = create_access_token(subject=fan_id, expires_delta=timedelta(minutes=-5))
    expired_resp = await client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired_resp.status_code == 401

    # Provisioned admin user -> allowed on /admin-check
    admin = User(
        name="Admin User",
        email="admin@example.com",
        password_hash=hash_password("AdminPass123!"),
        role="admin",
    )
    db_session.add(admin)
    await db_session.commit()

    admin_login = await client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["token"]

    admin_ok = await client.get(
        "/api/auth/admin-check",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_ok.status_code == 200
    assert admin_ok.json() == {"status": "ok", "role": "admin"}
