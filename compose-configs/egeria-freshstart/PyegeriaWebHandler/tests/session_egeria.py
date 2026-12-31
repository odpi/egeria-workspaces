"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

A pretend Egeria for the server-managed sign-in tests: it answers every call pyegeria or the Portal makes, notes
which user each call was made as, and names that user in what it returns. No network. Not a test itself.
"""
import base64
import json
import re
import time
from datetime import datetime, timedelta

SIGNING_KEY = "session-test-only-signing-key-0123456789abcdef"
PLATFORM = "https://egeria.test:9443"
SERVICE = "portal-service-user"
PEOPLE = ("peterprofile", "garygeeke")


def egeria_token(user, life=3600):
    body = base64.urlsafe_b64encode(json.dumps({"sub": user, "exp": time.time() + life}).encode()).decode()
    return f"hdr.{body.rstrip('=')}.sig"


def session(user="peterprofile", role="user", token=None, life=timedelta(days=7)):
    import jwt
    return jwt.encode({"sub": user, "role": role, "display_name": user, "exp": datetime.utcnow() + life,
                       "egeria_token": egeria_token(user) if token is None else token}, SIGNING_KEY, algorithm="HS256")


def owner(authorization):
    from egeria_auth import _token_sub
    return _token_sub((authorization or "").removeprefix("Bearer ")) or "nobody"


class Egeria:
    """`calls`: (user, path) of every call; `sign_ins`: every user a password was sent for; `refuse`: users whose
    token the platform no longer accepts."""

    def __init__(self):
        self.calls, self.sign_ins, self.refuse = [], [], set()

    def answer(self, url, headers, content):
        """(status, content type, body)"""
        path = "/" + url.split("://", 1)[-1].partition("/")[2].partition("?")[0]
        if path.endswith("/api/token"):
            user = json.loads(content or b"{}").get("userId")
            self.sign_ins.append(user)
            return 200, "text/plain", egeria_token(user)
        user = owner(headers.get("Authorization") or headers.get("authorization"))
        if user in self.refuse:
            return 401, "text/plain", ""
        if path.endswith("/server-platform/origin"):
            return 200, "text/plain", "Egeria OMAG Server Platform (version 6.4)"
        self.calls.append((user, path))
        el = {"elementHeader": {"guid": "g-1", "status": "ACTIVE", "type": {"typeName": "Collection", "superTypeNames": ["Referenceable"]}},
              "properties": {"class": "Properties", "qualifiedName": f"Thing::seen-by-{user}", "displayName": f"seen-by-{user}"}}
        one = not re.search(r"by-search-string|by-name|retrieve|find|list|members|by-", path)
        return 200, "application/json", json.dumps({"class": "Response", "relatedHTTPCode": 200, "startingFrom": 0,
                                                     "element": el, "elements": el if one else [el]})


def install(monkeypatch, egeria):
    """Route the Portal's outbound calls to `egeria`, and set a server-managed Portal with a test signing key."""
    import httpx
    import requests

    import demo_config
    import egeria_auth

    async def send(self, request, **_):
        status, kind, body = egeria.answer(str(request.url), request.headers, request.content)
        return httpx.Response(status, headers={"content-type": kind}, text=body, request=request)

    def session_request(self, method, url, **kw):
        status, kind, body = egeria.answer(url, kw.get("headers") or {}, json.dumps(kw.get("json") or {}).encode())
        r = requests.Response()
        r.status_code, r._content, r.url = status, body.encode(), url
        r.headers["content-type"] = kind
        return r

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    monkeypatch.setattr(requests.Session, "request", session_request)
    for v in egeria_auth._PLATFORM_ENV_VARS + ("PORTAL_ALLOWED_PLATFORM_URLS", "DEMO_MODE"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("EGERIA_PLATFORM_URL", PLATFORM)
    monkeypatch.setenv("EGERIA_USER", SERVICE)
    monkeypatch.setenv("EGERIA_USER_PASSWORD", "service-secret")
    monkeypatch.setattr(demo_config, "JWT_SECRET", SIGNING_KEY)
    monkeypatch.setattr(demo_config, "DEMO_MODE", False)
    monkeypatch.setattr(demo_config, "SERVER_MANAGED_AUTH", True)
    monkeypatch.setattr(egeria_auth, "_TOKEN_PLATFORMS", {})
    monkeypatch.setattr(egeria_auth, "_REFUSED_TOKENS", {})
    import demo_auth_handler
    monkeypatch.setattr(demo_auth_handler, "_TOKEN_CHECK_URL",
                        f"{PLATFORM}/open-metadata/platform-services/server-platform/origin")


def _sample(schema, defs, depth=0):
    if "$ref" in schema:
        return _sample(defs[schema["$ref"].rsplit("/", 1)[-1]], defs, depth + 1)
    if schema.get("enum"):
        return schema["enum"][0]
    for k in ("anyOf", "oneOf", "allOf"):
        if schema.get(k):
            return _sample(schema[k][0], defs, depth + 1)
    kind = schema.get("type")
    if kind == "object" or "properties" in schema:
        needed = set(schema.get("required") or ())
        return {n: _sample(s, defs, depth + 1) for n, s in (schema.get("properties") or {}).items()
                if n in needed and depth < 6}
    if kind == "array":
        return [_sample(schema.get("items") or {}, defs, depth + 1)]
    return {"integer": 1, "number": 1, "boolean": True}.get(kind, "x-1")


def requests_of(app):
    """[(METHOD, route, url, query, body)]: one plausible request for every route in the Portal's API description."""
    spec, out = app.openapi(), []
    defs = (spec.get("components") or {}).get("schemas") or {}
    for route, ops in spec["paths"].items():
        for method, op in ops.items():
            url, query = route, {}
            for p in op.get("parameters") or ():
                if p["in"] == "path":
                    url = url.replace("{%s}" % p["name"], str(_sample(p["schema"], defs)))
                elif p["in"] == "query" and p.get("required"):
                    query[p["name"]] = _sample(p["schema"], defs)
            body = ((op.get("requestBody") or {}).get("content") or {}).get("application/json")
            url = re.sub(r"\{[^}]*\}", "x-1", url)
            out.append((method.upper(), route, url, query, _sample(body["schema"], defs) if body else None))
    return out
