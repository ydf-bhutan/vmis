import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.modules.auth.services.account_link_tokens import token_for
from app.modules.auth.services.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    verify_password,
)


def test_password_hash_verifies_without_storing_plaintext():
    password = " synthetic-password "
    hashed = hash_password(password)
    assert password not in hashed
    assert verify_password(password, hashed)
    assert not verify_password(password.strip(), hashed)


def test_access_token_claims_round_trip(auth_settings):
    user_id = uuid.uuid4()
    token = create_access_token(user_id, auth_settings)
    assert decode_access_token(token, auth_settings) == user_id
    claims = jwt.decode(token, auth_settings.jwt_secret_key, algorithms=["HS256"])
    assert claims["typ"] == "access"
    assert claims["iss"] == auth_settings.jwt_issuer
    assert (
        abs((claims["exp"] - claims["iat"]) - auth_settings.access_token_minutes * 60)
        < 1
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"typ": "refresh"},
        {"iss": "another-service"},
        {"exp": datetime.now(UTC) - timedelta(minutes=1)},
        {"sub": "not-a-uuid"},
    ],
)
def test_access_token_rejects_invalid_claims(auth_settings, changes):
    token = create_access_token(uuid.uuid4(), auth_settings)
    claims = jwt.decode(token, auth_settings.jwt_secret_key, algorithms=["HS256"])
    claims.update(changes)
    invalid = jwt.encode(claims, auth_settings.jwt_secret_key, algorithm="HS256")
    with pytest.raises((jwt.InvalidTokenError, ValueError)):
        decode_access_token(invalid, auth_settings)


@pytest.mark.parametrize("claim", ["sub", "typ", "iss", "exp", "iat"])
def test_access_token_requires_security_claims(auth_settings, claim):
    token = create_access_token(uuid.uuid4(), auth_settings)
    claims = jwt.decode(token, auth_settings.jwt_secret_key, algorithms=["HS256"])
    claims.pop(claim)
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(
            jwt.encode(claims, auth_settings.jwt_secret_key, algorithm="HS256"),
            auth_settings,
        )


def test_access_token_rejects_wrong_signing_key_and_changed_password(auth_settings):
    changed = datetime.now(UTC) - timedelta(seconds=1)
    token = create_access_token(uuid.uuid4(), auth_settings)
    other_settings = auth_settings.model_copy(
        update={"jwt_secret_key": "different-synthetic-key-longer-than-32-characters"}
    )
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token, other_settings)
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(
            token,
            auth_settings,
            password_changed_at=changed,
            validate_password_version=True,
        )
    fresh = create_access_token(
        uuid.uuid4(), auth_settings, password_changed_at=changed
    )
    assert decode_access_token(
        fresh,
        auth_settings,
        password_changed_at=changed,
        validate_password_version=True,
    )


def test_refresh_credentials_are_random_and_hashed():
    first, second = new_refresh_token(), new_refresh_token()
    assert first != second
    assert len(hash_refresh_token(first)) == 64
    assert hash_refresh_token(first) != first


def test_account_action_delivery_token_is_bound_to_id_and_secret(auth_settings):
    identifier = uuid.uuid4()
    token = token_for(identifier, auth_settings)
    assert token_for(identifier, auth_settings) == token
    assert token_for(uuid.uuid4(), auth_settings) != token
    assert (
        token_for(
            identifier,
            auth_settings.model_copy(update={"jwt_secret_key": "different-secret"}),
        )
        != token
    )
