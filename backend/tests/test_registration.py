from pathlib import Path
import sqlite3
import sys

from fastapi.testclient import TestClient
import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app import config, database, main
from app.security import verify_password


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db = tmp_path / "test_users.db"
    monkeypatch.setattr(config, "DATABASE_PATH", test_db)
    monkeypatch.setattr(database, "DATABASE_PATH", test_db)
    monkeypatch.setattr(main, "DATABASE_PATH", test_db)
    database.init_db(test_db)

    with TestClient(main.app) as test_client:
        yield test_client, test_db


def test_register_success_and_argon2_hash(client):
    test_client, test_db = client
    payload = {
        "username": "Alex_Dev",
        "email": "Alex@Example.com",
        "password": "StrongPassword1!",
        "confirm_password": "StrongPassword1!",
    }

    res = test_client.post("/api/auth/register", json=payload)
    assert res.status_code == 201
    body = res.json()
    assert body["id"] == 1
    assert body["username"] == "Alex_Dev"
    assert body["email"] == "Alex@example.com"

    with sqlite3.connect(test_db) as conn:
        row = conn.execute(
            "SELECT username, username_lower, email, email_lower, password_hash FROM users WHERE id = 1"
        ).fetchone()
    assert row is not None
    assert row[0] == "Alex_Dev"
    assert row[1] == "alex_dev"
    assert row[2] == "Alex@example.com"
    assert row[3] == "alex@example.com"
    assert row[4].startswith("$argon2id$")
    assert verify_password("StrongPassword1!", row[4])


def test_duplicate_username_and_email_case_insensitive(client):
    test_client, _ = client
    first = {
        "username": "NovaUser",
        "email": "nova@example.com",
        "password": "StrongPassword1!",
        "confirm_password": "StrongPassword1!",
    }
    assert test_client.post("/api/auth/register", json=first).status_code == 201

    dup_username = {
        "username": "novauser",
        "email": "other@example.com",
        "password": "StrongPassword1!",
        "confirm_password": "StrongPassword1!",
    }
    res_user = test_client.post("/api/auth/register", json=dup_username)
    assert res_user.status_code == 409
    assert "username" in res_user.json()["errors"]

    dup_email = {
        "username": "AnotherUser",
        "email": "NOVA@example.com",
        "password": "StrongPassword1!",
        "confirm_password": "StrongPassword1!",
    }
    res_email = test_client.post("/api/auth/register", json=dup_email)
    assert res_email.status_code == 409
    assert "email" in res_email.json()["errors"]


def test_validation_errors(client):
    test_client, _ = client
    bad_payload = {
        "username": "x!",
        "email": "not-an-email",
        "password": "weak",
        "confirm_password": "different",
    }

    res = test_client.post("/api/auth/register", json=bad_payload)
    assert res.status_code == 422
    errors = res.json()["errors"]
    assert "username" in errors
    assert "email" in errors
    assert "password" in errors


def test_password_mismatch_returns_422(client):
    test_client, _ = client
    payload = {
        "username": "ValidUser",
        "email": "valid@example.com",
        "password": "StrongPassword1!",
        "confirm_password": "StrongPassword2!",
    }
    res = test_client.post("/api/auth/register", json=payload)
    assert res.status_code == 422
    assert "confirm_password" in res.json()["errors"]


def test_availability_endpoint(client):
    test_client, _ = client
    payload = {
        "username": "TakenUser",
        "email": "taken@example.com",
        "password": "StrongPassword1!",
        "confirm_password": "StrongPassword1!",
    }
    assert test_client.post("/api/auth/register", json=payload).status_code == 201

    res_taken = test_client.get("/api/auth/check-availability", params={"username": "takenuser"})
    assert res_taken.status_code == 200
    assert res_taken.json()["available"] is False

    res_free = test_client.get("/api/auth/check-availability", params={"email": "free@example.com"})
    assert res_free.status_code == 200
    assert res_free.json()["available"] is True


def test_login_by_username_and_email_and_invalid_credentials(client):
    test_client, _ = client
    payload = {
        "username": "LoginUser",
        "email": "login@example.com",
        "password": "StrongPassword1!",
        "confirm_password": "StrongPassword1!",
    }
    assert test_client.post("/api/auth/register", json=payload).status_code == 201

    res_by_user = test_client.post(
        "/api/auth/login",
        json={"identifier": "loginuser", "password": "StrongPassword1!"},
    )
    assert res_by_user.status_code == 200
    assert res_by_user.json()["username"] == "LoginUser"

    res_by_email = test_client.post(
        "/api/auth/login",
        json={"identifier": "LOGIN@example.com", "password": "StrongPassword1!"},
    )
    assert res_by_email.status_code == 200
    assert res_by_email.json()["email"] == "login@example.com"

    res_bad = test_client.post(
        "/api/auth/login",
        json={"identifier": "loginuser", "password": "WrongPassword1!"},
    )
    assert res_bad.status_code == 401
