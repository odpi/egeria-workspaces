# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""The Overview counts a server survey that completed but could not open every database as completed, and says so.
Offline: no Egeria. Other surveys (folders, files, repositories) keep their outcome."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import overview_handler as oh  # noqa: E402

# Egeria's own words: OPEN-SURVEY-0011 (OSFAuditCode) and OMES-SURVEY-ACTION-0019 / -0018.
PARTIAL = ("OPEN-SURVEY-0011 The PostgreSQL Server Survey Action Service has completed its survey of asset a-1 but 2 of the 5 "
           "databases found could not be surveyed: 1 with no access, 0 not open and 1 that failed; the results are stored in "
           "survey report r-1")
WHOLE = "OMES-SURVEY-ACTION-0019 The survey action service folder has completed the analysis of asset a-2 in 12 milliseconds"
THREW = "OMES-SURVEY-ACTION-0018 The survey action service folder threw a X exception during the generation of a survey report"


@pytest.mark.parametrize("props,outcome", [
    ({"completionMessage": PARTIAL}, "completed"),
    ({"completionMessage": PARTIAL.replace("OPEN-SURVEY-0011 ", "")}, "completed"),
    ({"completionMessage": WHOLE}, "completed"),                 # folders, files and repositories: unchanged
    ({"completionMessage": THREW}, "failed"),
    ({"completionMessage": "OPEN-SURVEY-0009 something else"}, "unknown"),
    ({"additionalProperties": "{error_count=0}"}, "completed"),
    ({"additionalProperties": "{error_count=2}"}, "failed"),
    ({}, "unknown"),
])
def test_survey_outcome(props, outcome):
    assert oh._survey_outcome(props) == outcome


@pytest.mark.parametrize("message,not_surveyed", [(PARTIAL, True), (WHOLE, False), (THREW, False), ("", False)])
def test_only_the_partial_message_says_databases_were_not_surveyed(message, not_surveyed):
    assert oh._databases_not_surveyed({"completionMessage": message}) is not_surveyed


def test_a_partial_server_survey_counts_everywhere_a_completed_one_does(monkeypatch):
    def report(guid, message, when):
        return {"elementHeader": {"guid": guid}, "guid": guid, "versions": {"createTime": when},
                "elementProperties": {"propertiesAsStrings": {"completionMessage": message}}}

    class Mgr:
        def find_metadata_elements(self, body):
            if body["metadataElementTypeName"] == "SurveyReport":
                return [report("r-1", PARTIAL, "2026-12-20T10:00:00"), report("r-2", WHOLE, "2026-12-10T10:00:00"),
                        report("r-3", THREW, "2026-12-21T10:00:00")]
            return []

    def link(report_guid, guid, type_name):
        return {"end1": {"guid": report_guid, "type": {"typeName": "SurveyReport"}},
                "end2": {"guid": guid, "type": {"typeName": type_name}}}
    pages = {"ReportSubject": [link("r-1", "a-1", "SoftwareServer"), link("r-2", "a-2", "FileFolder")],
             "ReportedAnnotation": [link("r-1", "n-1", "ResourceMeasureAnnotation")]}
    monkeypatch.setattr(oh, "_relationship_rows", lambda ce, name, as_of=None: (pages[name], False))
    monkeypatch.setattr(oh, "count_elements", lambda *a, **k: 3)
    out = oh._survey_coverage(Mgr(), object(), None, None)
    assert (out["surveysCompleted"], out["surveysFailed"], out["surveysUnknown"]) == (2, 1, 0)
    assert out["surveysPartial"] == 1
    assert out["surveyedAssets"] == 2 and out["latestSurveyTime"] == "2026-12-20T10:00:00"
    assert out["annotationsByType"] == {"ResourceMeasureAnnotation": 1}
