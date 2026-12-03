import jwt

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hash_and_verify() -> None:
    password = "TestPassword@123"
    hashed_password = hash_password(password)

    assert hashed_password != password
    assert verify_password(password, hashed_password)
    assert not verify_password("WrongPassword@123", hashed_password)


def test_create_and_decode_access_token() -> None:
    token = create_access_token(user_id=1)

    payload = decode_access_token(token)

    assert payload["sub"] == "1"
    assert "exp" in payload
    assert "iat" in payload


def test_decode_access_token_with_invalid_signature() -> None:
    token = create_access_token(user_id=1)

    invalid_token = token[:-5] + "abcde"

    try:
        decode_access_token(invalid_token)
        raise AssertionError("Invalid token should not be accepted.")
    except jwt.InvalidTokenError:
        pass