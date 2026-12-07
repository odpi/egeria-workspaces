# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""resource_browser_handler: the Portal's two classification-by-property-value searches pass their
starts_with/ends_with/ignore_case match options explicitly, so a later pyegeria default change
cannot alter today's behavior without a visible diff here.

No Egeria: the client is a fake that only records the call it receives."""
import asyncio

import resource_browser_handler as rb


class _Recorder:
    def __init__(self):
        self.calls = []

    async def _async_get_elements_by_classification_with_property_value(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return []


def test_search_owners_passes_contains_ignoring_case():
    client = _Recorder()
    asyncio.run(rb._search_owners(client, "erin"))
    _, kwargs = client.calls[-1]
    assert kwargs["starts_with"] is False
    assert kwargs["ends_with"] is False
    assert kwargs["ignore_case"] is True


def test_anchored_passes_an_exact_case_sensitive_match():
    client = _Recorder()
    asyncio.run(rb._anchored(client, "g1", "RelationalTable"))
    _, kwargs = client.calls[-1]
    assert kwargs["starts_with"] is True
    assert kwargs["ends_with"] is True
    assert kwargs["ignore_case"] is False
