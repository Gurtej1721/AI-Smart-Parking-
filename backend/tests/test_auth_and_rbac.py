"""Authentication and role-based access control tests."""

from tests.conftest import auth_headers


def test_register_login_and_me(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "NewDriver@Example.com",
            "full_name": "Jordan Lee",
            "password": "StrongPassword99!",
            "phone": "+1-555-0199",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["user"]["email"] == "newdriver@example.com"
    assert data["user"]["role"] == "user"
    assert data["access_token"]

    # Duplicate email returns 409
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "newdriver@example.com",
            "full_name": "Jordan Lee",
            "password": "StrongPassword99!",
        },
    )
    assert dup.status_code == 409

    # Login works and /me returns current profile
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "newdriver@example.com", "password": "StrongPassword99!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["full_name"] == "Jordan Lee"


def test_role_based_authorization_boundaries(client):
    user_hdrs = auth_headers(client, "driver@smartpark.ai", "DriverPass123!")
    sec_hdrs = auth_headers(client, "security@smartpark.ai", "SecurityPass123!")
    admin_hdrs = auth_headers(client, "admin@smartpark.ai", "AdminPass123!")

    # Regular users cannot access admin, security, or video-source management
    assert client.get("/api/v1/users", headers=user_hdrs).status_code == 403
    assert client.get("/api/v1/security-events", headers=user_hdrs).status_code == 403
    assert client.get("/api/v1/video-sources", headers=user_hdrs).status_code == 403
    assert client.get("/api/v1/analytics/audit-logs", headers=user_hdrs).status_code == 403

    # Security can read security events & video sources, but cannot manage users or slots
    assert client.get("/api/v1/security-events", headers=sec_hdrs).status_code == 200
    assert client.get("/api/v1/video-sources", headers=sec_hdrs).status_code == 200
    assert client.get("/api/v1/users", headers=sec_hdrs).status_code == 403
    assert (
        client.post(
            "/api/v1/slots",
            headers=sec_hdrs,
            json={"slot_code": "Z-99", "zone": "Zone Z", "slot_type": "standard"},
        ).status_code
        == 403
    )

    # Admin can access all administrative routes
    assert client.get("/api/v1/users", headers=admin_hdrs).status_code == 200
    assert client.get("/api/v1/analytics/audit-logs", headers=admin_hdrs).status_code == 200
