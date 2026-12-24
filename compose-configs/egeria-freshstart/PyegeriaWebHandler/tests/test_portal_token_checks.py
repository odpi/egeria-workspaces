"""
The freshstart Portal's session tokens are HS256 JWTs, signed and checked with PyJWT.

A token is accepted only when it is HS256, signed with the Portal's own key and not expired. A session
signed before the Portal moved from python-jose to PyJWT is still accepted. The same token is what
Egeria Advisor and Resource Explorer check on hand-over, so its claims and their types are kept.
"""
import base64
import json
import sys
import time
import warnings
from pathlib import Path

import jwt
import pytest
from jwt.warnings import InsecureKeyLengthWarning

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import demo_config  # noqa: E402

KEY = "a-real-random-key-for-this-test-only-0123456789"

# Signed with python-jose 3.5.0 and this test's key, as the Portal signed sessions before PyJWT:
# {"sub": "someone", "role": "user", "display_name": "Someone", "egeria_token": "egeria-token",
#  "exp": 4102444800}  (2100-01-01).
SIGNED_BEFORE_PYJWT = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    "eyJzdWIiOiJzb21lb25lIiwicm9sZSI6InVzZXIiLCJkaXNwbGF5X25hbWUiOiJTb21lb25lIiwiZWdlcmlhX3Rva2VuIjoiZWdlcmlh"
    "LXRva2VuIiwiZXhwIjo0MTAyNDQ0ODAwfQ."
    "hNVNNx2pbBuLwVP9JnkVeaEEKlVEawjAF7669TYf8uw"
)


@pytest.fixture
def auth(monkeypatch):
    monkeypatch.setattr(demo_config, "JWT_SECRET", KEY)
    import demo_auth_handler
    return demo_auth_handler


def _b64(obj) -> str:
    return base64.urlsafe_b64encode(json.dumps(obj).encode()).rstrip(b"=").decode()


def _later() -> int:
    return int(time.time()) + 3600


def _session(**claims) -> dict:
    return {"sub": "someone", "role": "user", "display_name": "Someone", "egeria_token": "egeria-token",
            "exp": _later(), **claims}


def test_a_session_signed_before_pyjwt_is_still_accepted(auth):
    assert auth._decode_jwt(SIGNED_BEFORE_PYJWT) == {
        "sub": "someone", "role": "user", "display_name": "Someone", "egeria_token": "egeria-token",
        "exp": 4102444800}


def test_a_new_session_has_the_same_claims_and_types(auth):
    claims = auth._decode_jwt(auth._make_jwt("someone", "user", "Someone", "egeria-token"))
    assert set(claims) == {"sub", "role", "display_name", "egeria_token", "exp"}
    assert claims["sub"] == "someone" and isinstance(claims["sub"], str)
    assert isinstance(claims["exp"], int)
    assert abs(claims["exp"] - (time.time() + demo_config.JWT_EXPIRY_USER_SEC)) < 60


def test_an_admin_session_has_the_admin_expiry(auth):
    claims = auth._decode_jwt(auth._make_jwt("someone", "admin", "Someone", "egeria-token"))
    assert abs(claims["exp"] - (time.time() + demo_config.JWT_EXPIRY_ADMIN_SEC)) < 60


def test_signing_with_the_portal_key_gives_no_key_length_warning(auth):
    with warnings.catch_warnings():
        warnings.simplefilter("error", InsecureKeyLengthWarning)
        auth._decode_jwt(auth._make_jwt("someone", "user", "Someone", "egeria-token"))


def test_the_session_passes_the_check_advisor_and_resource_explorer_make(auth):
    token = auth._make_jwt("someone", "user", "Someone", "egeria-token")
    assert jwt.get_unverified_header(token)["alg"] == "HS256"
    claims = jwt.decode(token, KEY, algorithms=["HS256"])
    assert claims["egeria_token"] == "egeria-token" and claims["sub"] == "someone"


@pytest.mark.parametrize("algorithm", ["HS384", "HS512"])
def test_a_token_with_another_algorithm_is_refused(auth, algorithm):
    token = jwt.encode(_session(), KEY, algorithm=algorithm)
    with pytest.raises(jwt.PyJWTError):
        auth._decode_jwt(token)


def test_a_token_with_no_signature_is_refused(auth):
    token = _b64({"alg": "none", "typ": "JWT"}) + "." + _b64(_session(sub="admin", role="admin")) + "."
    with pytest.raises(jwt.PyJWTError):
        auth._decode_jwt(token)


def test_a_token_with_its_signature_removed_is_refused(auth):
    header, payload, _ = auth._make_jwt("someone", "user", "Someone", "egeria-token").split(".")
    with pytest.raises(jwt.PyJWTError):
        auth._decode_jwt(f"{header}.{payload}.")


def test_a_token_signed_with_another_key_is_refused(auth):
    token = jwt.encode(_session(), KEY + "-other", algorithm="HS256")
    with pytest.raises(jwt.PyJWTError):
        auth._decode_jwt(token)


def test_an_expired_token_is_refused(auth):
    token = jwt.encode(_session(exp=int(time.time()) - 60), KEY, algorithm="HS256")
    with pytest.raises(jwt.ExpiredSignatureError):
        auth._decode_jwt(token)


@pytest.mark.parametrize("bad", ["not-a-token", "a.b.c", ""])
def test_a_malformed_token_is_refused(auth, bad):
    with pytest.raises(jwt.PyJWTError):
        auth._decode_jwt(bad)


def test_a_refused_token_means_no_user(auth):
    class _Request:
        cookies = {"demo_token": jwt.encode(_session(), KEY + "-other", algorithm="HS256")}
        headers = {}
    assert auth.get_current_user(_Request()) is None
