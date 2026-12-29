# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""The platform the user-account calls go to is found by its deployed implementation type, as the Audit page does.

"OMAG Server Platform" is the platform's deployed implementation type, not its name. The lookup used to search by name,
found only a content pack's SolutionComponent with that name, and Egeria then refused the user-account calls
(OMAG-REPOSITORY-HANDLER-404-001)."""
import asyncio
import json

import httpx
import pytest

import demo_auth_handler as dah


def _element(guid, type_name, supers=()):
    return {"elementHeader": {"guid": guid, "type": {"typeName": type_name, "superTypeNames": list(supers)}},
            "properties": {"displayName": dah.EGERIA_PLATFORM_NAME}}


def _run(monkeypatch, elements):
    sent = []

    def egeria(request):
        sent.append({"path": request.url.path, **json.loads(request.content)})
        return httpx.Response(200, json={"elements": elements})

    real = httpx.AsyncClient
    monkeypatch.setattr(dah.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(egeria)))

    async def token():
        return "a-token"

    monkeypatch.setattr(dah, "_get_admin_egeria_token", token)
    monkeypatch.setattr(dah, "_platform_guid_cache", None)
    monkeypatch.setattr(dah, "_platform_guid_lock", asyncio.Lock())
    return asyncio.run(dah._get_platform_guid()), sent


def test_it_asks_runtime_manager_for_platforms_of_the_deployed_implementation_type(monkeypatch):
    guid, sent = _run(monkeypatch, [_element("platform", "SoftwareServerPlatform")])
    assert guid == "platform"
    assert sent[0]["path"].endswith("/api/open-metadata/runtime-manager/platforms/by-deployed-implementation-type")
    assert sent[0]["class"] == "FilterRequestBody" and sent[0]["filter"] == dah.EGERIA_PLATFORM_NAME


def test_an_element_without_type_details_is_taken(monkeypatch):
    guid, _ = _run(monkeypatch, [{"elementHeader": {"guid": "platform"}}])
    assert guid == "platform"


def test_a_same_named_solution_component_first_is_passed_over(monkeypatch):
    guid, _ = _run(monkeypatch, [_element("component", "SolutionComponent", ("Referenceable", "OpenMetadataRoot")),
                                 _element("platform", "SoftwareServerPlatform", ("ITInfrastructure", "Asset"))])
    assert guid == "platform"


def test_a_platform_subtype_counts(monkeypatch):
    guid, _ = _run(monkeypatch, [_element("sub", "SomePlatformSubtype", ("SoftwareServerPlatform", "Asset"))])
    assert guid == "sub"


def test_no_platform_is_refused_in_words(monkeypatch):
    with pytest.raises(dah.HTTPException) as e:
        _run(monkeypatch, [_element("component", "SolutionComponent")])
    assert e.value.status_code == 502 and "deployed implementation type" in e.value.detail
