from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_register_and_login_flow():
    register_payload = {
        "email": "testuser@example.com",
        "password": "TestPass123!",
        "confirm_password": "TestPass123!",
        "first_name": "Test",
        "last_name": "User",
        "phone_number": "+1234567890",
        "country": "India",
        "state": "MH",
        "city": "Mumbai",
        "accept_terms": True,
        "accept_privacy": True,
    }

    reg_response = client.post("/auth/register", json=register_payload)
    assert reg_response.status_code == 200

    login_response = client.post(
        "/auth/login",
        json={"email": register_payload["email"], "password": register_payload["password"]},
    )
    assert login_response.status_code == 200
    body = login_response.json()
    assert "access_token" in body
    assert "refresh_token" in body
