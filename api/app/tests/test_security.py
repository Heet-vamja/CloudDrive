from datetime import datetime, timedelta, timezone

from freezegun import freeze_time

from app.core.security import create_access_token, decode_access_token, hash_password, verify_password


def test_password_hash_roundtrip():
    hashed = hash_password("correct horse battery staple")
    assert verify_password("correct horse battery staple", hashed)
    assert not verify_password("wrong password", hashed)


def test_access_token_roundtrip():
    token = create_access_token("user-123")
    assert decode_access_token(token) == "user-123"


def test_access_token_expires():
    with freeze_time(datetime.now(timezone.utc)) as frozen:
        token = create_access_token("user-123")
        assert decode_access_token(token) == "user-123"

        frozen.tick(delta=timedelta(minutes=16))  # past the 15 minute expiry
        assert decode_access_token(token) is None


def test_invalid_token_rejected():
    assert decode_access_token("not-a-real-token") is None
