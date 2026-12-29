"""
The quickstart Portal's session tokens are HS256 JWTs, signed and checked with PyJWT.

A token is accepted only when it is HS256, signed with the Portal's own key and not expired. A session
signed before the Portal moved from python-jose to PyJWT is still accepted. The SSO token handed to Egeria
Advisor and Resource Explorer keeps its claims and types.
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
# {"sub": "someone", "role": "user", "exp": 4102444800}  (2100-01-01).
SIGNED_BEFORE_PYJWT = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    "eyJzdWIiOiJzb21lb25lIiwicm9sZSI6InVzZXIiLCJleHAiOjQxMDI0NDQ4MDB9."
    "5St4kw29Ql7yCOKA64bORgbqL-BkkNn7opT1d6iRI6A"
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


def test_a_session_signed_before_pyjwt_is_still_accepted(auth):
    assert auth._decode_jwt(SIGNED_BEFORE_PYJWT) == {"sub": "someone", "role": "user", "exp": 4102444800}


def test_a_new_session_has_the_same_claims(auth):
    claims = auth._decode_jwt(auth._make_jwt("someone", "user"))
    assert set(claims) == {"sub", "role", "exp"}
    assert claims["sub"] == "someone" and claims["role"] == "user"
    assert abs(claims["exp"] - (time.time() + demo_config.JWT_EXPIRY_USER_SEC)) < 60


def test_an_admin_session_has_the_admin_expiry(auth):
    claims = auth._decode_jwt(auth._make_jwt("someone", "admin"))
    assert abs(claims["exp"] - (time.time() + demo_config.JWT_EXPIRY_ADMIN_SEC)) < 60


def test_signing_with_the_portal_key_gives_no_key_length_warning(auth):
    with warnings.catch_warnings():
        warnings.simplefilter("error", InsecureKeyLengthWarning)
        auth._decode_jwt(auth._make_jwt("someone", "user"))


@pytest.mark.parametrize("algorithm", ["HS384", "HS512"])
def test_a_token_with_another_algorithm_is_refused(auth, algorithm):
    token = jwt.encode({"sub": "someone", "role": "user", "exp": _later()}, KEY, algorithm=algorithm)
    with pytest.raises(jwt.PyJWTError):
        auth._decode_jwt(token)


def test_a_token_with_no_signature_is_refused(auth):
    token = _b64({"alg": "none", "typ": "JWT"}) + "." + _b64({"sub": "admin", "role": "admin", "exp": _later()}) + "."
    with pytest.raises(jwt.PyJWTError):
        auth._decode_jwt(token)


def test_a_token_with_its_signature_removed_is_refused(auth):
    header, payload, _ = auth._make_jwt("someone", "user").split(".")
    with pytest.raises(jwt.PyJWTError):
        auth._decode_jwt(f"{header}.{payload}.")


def test_a_token_signed_with_another_key_is_refused(auth):
    token = jwt.encode({"sub": "someone", "role": "user", "exp": _later()}, KEY + "-other", algorithm="HS256")
    with pytest.raises(jwt.PyJWTError):
        auth._decode_jwt(token)


def test_an_expired_token_is_refused(auth):
    token = jwt.encode({"sub": "someone", "role": "user", "exp": int(time.time()) - 60}, KEY, algorithm="HS256")
    with pytest.raises(jwt.ExpiredSignatureError):
        auth._decode_jwt(token)


@pytest.mark.parametrize("bad", ["not-a-token", "a.b.c", ""])
def test_a_malformed_token_is_refused(auth, bad):
    with pytest.raises(jwt.PyJWTError):
        auth._decode_jwt(bad)


def test_a_refused_token_means_no_user(auth):
    class _Request:
        cookies = {"demo_token": jwt.encode({"sub": "someone", "exp": _later()}, KEY + "-other", algorithm="HS256")}
        headers = {}
    assert auth.get_current_user(_Request(), db=None) is None


def test_the_sso_token_for_advisor_and_resource_explorer_keeps_its_claims(monkeypatch):
    import trellis_sso
    monkeypatch.setattr(trellis_sso, "EGERIA_ADVISOR_SSO_SECRET", KEY)

    class _User:
        id = "8d0c2c43-0000-4000-8000-000000000000"
        role = "user"

    token = trellis_sso.encode_portal_sso_token(_User(), "peterprofile", {"display_name": "Peter Profile"}, "egeria-token")
    assert jwt.get_unverified_header(token)["alg"] == "HS256"
    claims = jwt.decode(token, KEY, algorithms=["HS256"])   # the check Advisor and Resource Explorer make
    assert set(claims) == {"sub", "role", "display_name", "egeria_token", "iat", "exp"}
    assert claims["sub"] == _User.id and isinstance(claims["sub"], str)
    assert isinstance(claims["iat"], int) and claims["exp"] - claims["iat"] == 120
    assert claims["egeria_token"] == "egeria-token"


def test_the_resource_explorer_expiry_is_read_without_the_key():
    import re_analytics
    token = jwt.encode({"exp": 4102444800}, "a-key-this-module-never-sees-0123456789", algorithm="HS256")
    assert re_analytics._expiry(token) == 4102444800.0
    assert re_analytics._expiry("opaque") > time.time()   # an opaque token falls back to a short TTL
