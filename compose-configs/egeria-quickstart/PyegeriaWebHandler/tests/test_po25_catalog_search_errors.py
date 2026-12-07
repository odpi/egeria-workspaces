"""PO-25: The Catalog's search answered every Egeria failure with 500 and the raw exception text, and its log never
showed the query.

- An auth refusal is 401/403 (PO-9: decided by exception class and code), any other Egeria error keeps the status
  raise_egeria_http_error maps it to, and only an unexpected exception stays 500.
- The response detail is a fixed sentence: no exception text reaches the browser.
- The log calls use loguru's own "{}" style with the query passed as an ARGUMENT. The old printf-style "q=%r" was
  never filled in by loguru, and a query is never put into the format string, so "{" and "}" in it are logged
  literally (B2).

Offline: the ClassificationExplorer is a fake that raises; no Egeria is contacted."""
import sys
from pathlib import Path

import httpx
import pytest
from fastapi import HTTPException
from loguru import logger

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

pytest.importorskip("pyegeria.core._exceptions")
from pyegeria.core._exceptions import (  # noqa: E402
    PyegeriaAPIException, PyegeriaClientException, PyegeriaUnauthorizedException,
)

import catalog_search_handler as cs  # noqa: E402
import egeria_error_mapping as em  # noqa: E402

REQ = httpx.Request("POST", "https://egeria.test:9443/servers/v/api/open-metadata/x")
SECRET = "internal-host.example:9443 qualifiedName=Secret::Thing"


def _expired():
    return PyegeriaUnauthorizedException(httpx.Response(401, request=REQ, text="token expired " + SECRET), {},
                                         additional_info={"userid": "peterprofile"})


def _forbidden():
    body = {"relatedHTTPCode": 403, "exceptionClassName": "org.odpi.openmetadata.UserNotAuthorizedException",
            "exceptionErrorMessageId": "OPEN-METADATA-SECURITY-403-020",
            "exceptionErrorMessage": "OPEN-METADATA-SECURITY-403-020 not visible " + SECRET}
    return PyegeriaUnauthorizedException(httpx.Response(200, request=REQ, json=body), {},
                                         additional_info={**body, "userid": "peterprofile"})


def _api(code):
    body = {"relatedHTTPCode": code, "exceptionClassName": "org.odpi.openmetadata.InvalidParameterException",
            "exceptionErrorMessageId": f"OMAG-TEST-{code}-001", "exceptionErrorMessage": "refused " + SECRET}
    return PyegeriaAPIException(httpx.Response(200, request=REQ, json=body), {}, additional_info=body)


def _wire(code):
    return PyegeriaClientException(httpx.Response(code, request=REQ, text="refused " + SECRET), {}, {"userid": "p"})


def _type_rejected():
    return RuntimeError("OMAG-COMMON-400-018 type name Bogus is not recognized")


@pytest.fixture
def raising(monkeypatch):
    """Make the search raise the given exceptions in turn (one per _do_search call)."""
    def install(*excs):
        seq = list(excs)

        class FakeCE:
            def find_elements_by_property_value(self, **_kw):
                raise seq.pop(0)
        monkeypatch.setattr(cs, "_classification_explorer", lambda *a: FakeCE())
    return install


@pytest.fixture
def log():
    lines: list = []
    sink = logger.add(lambda m: lines.append(m.record["message"]), level="TRACE", format="{message}")
    yield lines
    logger.remove(sink)


def _search(q="tank", types=None) -> HTTPException:
    with pytest.raises(HTTPException) as info:
        cs.catalog_search(q=q, types=types, page_size=10, url=None, server=None, user_id=None)
    return info.value


@pytest.mark.parametrize("make, status, detail", [
    (_expired, 401, em.AUTH_401_DETAIL),
    (_forbidden, 403, em.AUTH_403_DETAIL),
    (lambda: _wire(401), 401, em.AUTH_401_DETAIL),
    (lambda: _wire(403), 403, em.AUTH_403_DETAIL),
], ids=["token-refused", "egeria-403", "wire-401", "wire-403"])
def test_an_auth_failure_is_401_or_403_not_500(raising, make, status, detail):
    raising(make())
    err = _search()
    assert err.status_code == status and err.detail == detail


@pytest.mark.parametrize("make, status", [
    (lambda: _api(404), 404), (lambda: _api(400), 400), (lambda: _wire(404), 404), (lambda: _api(503), 503),
], ids=["api-404", "api-400", "wire-404", "api-503"])
def test_another_egeria_error_keeps_its_mapped_status(raising, make, status):
    exc = make()
    with pytest.raises(HTTPException) as mapped:
        em.raise_egeria_http_error(exc)
    raising(make())
    err = _search()
    assert err.status_code == mapped.value.status_code == status
    assert SECRET not in str(err.detail) and "refused" not in str(err.detail)


def test_an_unexpected_exception_is_500_with_a_generic_detail(raising):
    raising(RuntimeError("boom " + SECRET))
    err = _search()
    assert err.status_code == 500
    assert err.detail == cs._SEARCH_ERROR_FALLBACK
    assert "boom" not in err.detail and SECRET not in err.detail


@pytest.mark.parametrize("make", [_expired, _forbidden, lambda: _api(404), lambda: _wire(404),
                                  lambda: RuntimeError("boom " + SECRET)])
def test_no_exception_text_reaches_the_detail(raising, make):
    raising(make())
    assert SECRET not in str(_search().detail)


def test_the_unrestricted_retry_maps_its_own_failure(raising, log):
    raising(_type_rejected(), _expired())
    err = _search(types=["Bogus"])
    assert err.status_code == 401
    assert any("catalog_search failed for q='tank' (unrestricted retry)" in m for m in log)


def test_the_log_shows_the_query(raising, log):
    raising(RuntimeError("boom"))
    _search(q="pump station")
    assert "catalog_search failed for q='pump station'" in log
    assert not any("%r" in m for m in log)


@pytest.mark.parametrize("q", ["{x}", "{0} and {}", "a}b{c", "{!r}", "{q.__class__}"])
def test_a_query_with_braces_is_logged_literally_and_raises_nothing_else(raising, log, q):
    raising(RuntimeError("boom"))
    err = _search(q=q)                                     # an HTTPException, never a KeyError/IndexError from logging
    assert err.status_code == 500
    assert f"catalog_search failed for q={q!r}" in log


def test_every_loguru_call_in_the_module_is_brace_style():
    src = (ROOT / "catalog_search_handler.py").read_text()
    assert 'q=%r' not in src and 'q={!r}' in src
    assert "detail=str(exc" not in src
