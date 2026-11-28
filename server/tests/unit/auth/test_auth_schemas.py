import pytest
from pydantic import ValidationError

from app.modules.auth.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    SetPasswordRequest,
)


@pytest.mark.parametrize("password", ["", "p" * 129])
def test_login_rejects_invalid_password_lengths(password):
    with pytest.raises(ValidationError):
        LoginRequest(email="person@example.com", password=password)


@pytest.mark.parametrize("email", ["invalid", "person@", ""])
def test_login_rejects_invalid_email(email):
    with pytest.raises(ValidationError):
        LoginRequest(email=email, password="test-password")


@pytest.mark.parametrize("length", [12, 128])
def test_password_setup_accepts_boundaries_and_preserves_whitespace(length):
    password = " " + "x" * (length - 2) + " "
    data = SetPasswordRequest(token="t" * 32, password=password)
    assert data.password == password


@pytest.mark.parametrize(
    "changes",
    [
        {"password": "x" * 11},
        {"password": "x" * 129},
        {"token": "t" * 31},
        {"token": "t" * 257},
    ],
)
def test_password_setup_rejects_out_of_bounds_credentials(changes):
    with pytest.raises(ValidationError):
        SetPasswordRequest(**{"token": "t" * 32, "password": "x" * 12, **changes})


def test_password_change_preserves_credentials_and_rejects_target_injection():
    data = ChangePasswordRequest(
        current_password=" old ", new_password=" new password "
    )
    assert data.current_password == " old "
    assert data.new_password == " new password "
    with pytest.raises(ValidationError):
        ChangePasswordRequest(
            current_password="old", new_password="long-new-password", user_id="other"
        )
