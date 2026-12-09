# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""Notebook 05: record a layout in Egeria, run Egeria's folder survey, and compare three sets of findings.

The comparison functions are plain Python. The Egeria functions need a pyegeria with directory layouts; they import it
when they run, so this file can be imported without it.

Everything created in Egeria is looked up first and created only if absent, so running the notebook again adds nothing
except one new survey report per folder. Nothing is deleted.
"""
import json
import re
import time

PREFIX = "trial-nb05-"
LAYOUT_QN = f"{PREFIX}DirectorySchemaType::bids-study::1.0"
RULE_QN = f"{PREFIX}LayoutStandardRule::bids-study::1.0"
FILE_SYSTEM = "egeria-workspaces"
CONFORMANCE = "Directory Layout Conformance"
SURVEY_PARAMETERS = {"layoutAnalysis": "VALIDATE", "changeDetection": "NONE"}
FINISHED = {"COMPLETED", "FAILED", "INVALID", "IGNORED", "CANCELLED", "ABANDONED"}

MISSING, UNEXPECTED, TOO_MANY, CONTENT = "missing", "unexpected", "too many", "file content"
_KIND = {"MISSING_REQUIRED": MISSING, "UNEXPECTED_FILE": UNEXPECTED, "UNEXPECTED_DIRECTORY": UNEXPECTED, "TOO_MANY": TOO_MANY}
_GUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


# ---- comparison -------------------------------------------------------------------------------------------------------------------------

def _join(parent, name):
    return f"{parent}/{name}" if parent else name


def layout_keys(findings):
    """{(what, path): word shown} for findings from Stage A's check_layout or from Egeria's conformance result.

    Both give violationType, offendingPath (relative to the folder) and expectedPattern; for something missing the path is the
    folder it is missing from, so the expected name is added to it."""
    out = {}
    for f in findings:
        kind = _KIND.get(f["violationType"], f["violationType"])
        path = f["offendingPath"]
        if kind == MISSING:
            path = _join(path, f["expectedPattern"].rstrip("/"))
        out[(kind, path)] = kind
    return out


def recognizer_keys(findings):
    """The same keys for the recognizer's findings. A misnamed entry is, to a layout, an unexpected one."""
    out = {}
    for f in findings:
        path, status = f["path"], f["status"]
        if f["kind"] == "content-type":
            out[(CONTENT, f"{path} ({f['rule_id']})")] = status
        elif status == "missing":
            out[(MISSING, path)] = status
        else:
            out[(UNEXPECTED, path)] = status
    return out


def compare(check, recognizer, egeria=None):
    """One row per finding of any engine, labelled. `egeria` is None when Egeria was not run (which is not "found nothing").

    Labels: "agree"; "known gap N: ..." for a difference the layout design already lists; anything else is "unexplained"."""
    engines = {"check_layout": layout_keys(check), "recognizer": recognizer_keys(recognizer)}
    if egeria is not None:
        engines["Egeria"] = layout_keys(egeria)
    rows = []
    for key in sorted(set().union(*engines.values()), key=lambda k: (k[1], k[0])):
        found = {name for name, keys in engines.items() if key in keys}
        kind, path = key
        if found == set(engines):
            if engines["recognizer"][key] == "misnamed":
                label = "known gap 2: the recognizer says misnamed, a layout can only say unexpected"
            else:
                label = "agree"
        elif found == {"recognizer"} and kind == CONTENT:
            label = "known gap 5: a layout template checks names, not what a file holds"
        else:
            label = "unexplained"
        cell = lambda name: "not run" if name not in engines else engines[name].get(key, "—")  # noqa: E731
        rows.append({"path": path, "finding": kind, "check_layout": cell("check_layout"), "recognizer": cell("recognizer"),
                     "Egeria": cell("Egeria"), "label": label})
    return rows


def conformance_result(annotation):
    """The score, counts and findings of one "Directory Layout Conformance" annotation.

    Raises when the annotation cannot be read, or lists fewer violations than it counts: neither is "no violations"."""
    properties = annotation["properties"]
    try:
        data = json.loads(properties["jsonProperties"])
        violations = data["violations"]
        count, checked = data["violationCount"], data["checkedCount"]
    except (KeyError, TypeError, ValueError) as error:
        raise RuntimeError(f"the conformance annotation could not be read: {error!r}") from error
    if len(violations) != count:
        raise RuntimeError(f"the annotation counts {count} violations but lists {len(violations)}; not comparing a partial list")
    return {"findings": violations, "violationCount": count, "checkedCount": checked,
            "conformanceScore": int(properties["conformanceScore"]), "layoutStandard": data.get("layoutStandard"),
            "enforcementMode": data.get("enforcementMode")}


# ---- Egeria -----------------------------------------------------------------------------------------------------------------------------

class Egeria:
    """The pyegeria clients the notebook needs, signed in as one user. The password is used and not kept here."""

    def __init__(self, view_server, platform_url, user_id, password):
        from pyegeria.omvs.automated_curation import AutomatedCuration
        from pyegeria.omvs.classification_explorer import ClassificationExplorer
        from pyegeria.omvs.data_discovery import DataDiscovery
        from pyegeria.omvs.governance_officer import GovernanceOfficer
        from pyegeria.omvs.schema_maker import SchemaMaker

        def client(cls):
            made = cls(view_server, platform_url, user_id, password)
            made.create_egeria_bearer_token()
            return made

        self.curation = client(AutomatedCuration)
        self.explorer = client(ClassificationExplorer)
        self.discovery = client(DataDiscovery)
        self.governance = client(GovernanceOfficer)
        self.schema = client(SchemaMaker)

    def find_guid(self, qualified_name):
        """The GUID of the element with this qualified name, or None when Egeria says there is none. Other errors are raised."""
        from pyegeria.core._exceptions import PyegeriaNotFoundException
        try:
            found = self.explorer.get_element_guid_by_unique_name(qualified_name)
        except PyegeriaNotFoundException:
            return None
        return found if isinstance(found, str) and _GUID.fullmatch(found) else None

    def related(self, guid, relationship, start_at_end):
        """The elements related to `guid`, where `start_at_end` says which end of the relationship `guid` is at (1 or 2)."""
        from pyegeria.core.async_runner import run_sync
        from pyegeria.core.directory_layout import async_related
        return run_sync(async_related(self.explorer, guid, relationship, start_at_end=start_at_end))


def _guid(value, what):
    if not (isinstance(value, str) and _GUID.fullmatch(value)):
        raise RuntimeError(f"{what}: Egeria returned no GUID ({value!r})")
    return value


def ensure_layout(egeria, template, say=print):
    """The DirectorySchemaType for `template` and its path segments, creating only what is missing. Checks what was stored."""
    from pyegeria.core import directory_layout as dl

    wanted = dl.template_to_segments(template)
    schema_guid = egeria.find_guid(LAYOUT_QN)
    if schema_guid is None:
        schema_guid = _guid(egeria.schema.create_directory_schema_type(
            LAYOUT_QN, f"{PREFIX}bids-study-layout", version_identifier="1.0",
            description="Trial (notebook 05): hand-written layout of the generated study. Not a BIDS validator."), "create layout")
        say("Created the directory layout.")
    else:
        say("The directory layout is already there.")
    made = 0

    def walk(parent_guid, parent_is_schema_type, parent_path, segments):
        nonlocal made
        for position, segment in enumerate(segments, 1):
            path = dl.segment_path(parent_path, segment)
            qualified_name = dl.segment_qualified_name(LAYOUT_QN, path)
            guid = egeria.find_guid(qualified_name)
            if guid is None:
                guid = _guid(egeria.schema.create_path_segment(
                    parent_guid, position, segment["segmentType"], segment["namePattern"],
                    parent_is_schema_type=parent_is_schema_type, qualified_name=qualified_name,
                    display_name=PREFIX + segment["namePattern"], required=segment["required"], multiple=segment["multiple"],
                    anchor_guid=schema_guid), f"create segment {path}")
                made += 1
            walk(guid, False, path, segment.get("children") or [])

    walk(schema_guid, True, "", wanted)
    say(f"Path segments created this run: {made}.")
    stored = dl.segments_to_template(egeria.schema.get_directory_layout(schema_guid)["segments"])
    if stored != dl.segments_to_template(wanted):
        raise RuntimeError(f"the layout stored in Egeria differs from the template. If you changed the template, change the version "
                           f"in LAYOUT_QN and RULE_QN. Stored:\n{stored}")
    return schema_guid


def ensure_rule(egeria, schema_guid, say=print):
    """The enforced LayoutStandardRule that is ImplementedBy the layout."""
    rule_guid = egeria.find_guid(RULE_QN)
    if rule_guid is None:
        rule_guid = _guid(egeria.governance.create_layout_standard_rule(
            RULE_QN, f"{PREFIX}bids-study-rule", enforcement_mode="enforced", version_identifier="1.0",
            description="Trial (notebook 05): folders governed by this rule follow the trial layout."), "create rule")
        say("Created the layout standard rule.")
    linked = egeria.schema.get_directory_layout(schema_guid).get("rule")
    if not linked:
        egeria.governance.link_design_to_implementation(rule_guid, schema_guid)
        linked = egeria.schema.get_directory_layout(schema_guid).get("rule")
    if not linked or linked.get("qualifiedName") != RULE_QN:
        raise RuntimeError(f"the layout is not ImplementedBy-linked to the trial rule (found {linked!r})")
    say("The rule is implemented by the layout.")
    return rule_guid


def ensure_folder(egeria, name, egeria_path, rule_guid, say=print):
    """The folder element for `egeria_path` (as Egeria's platform sees it), governed by the rule."""
    qualified_name = f"FileFolder::{FILE_SYSTEM}:{egeria_path}"
    folder_guid = egeria.find_guid(qualified_name)
    if folder_guid is None:
        _guid(egeria.curation.create_folder_element_from_template(
            egeria_path, name, FILE_SYSTEM, description="Trial (notebook 05): generated study."), f"create folder {name}")
        folder_guid = egeria.find_guid(qualified_name)
        if folder_guid is None:
            raise RuntimeError(f"the folder was created but is not found as {qualified_name}")
        say(f"Created the folder element for {name}.")
    layout = egeria.schema.get_folder_layout(folder_guid)
    if layout is None or not layout.get("rule"):
        egeria.governance.attach_governed_by_definition(folder_guid, rule_guid)
        layout = egeria.schema.get_folder_layout(folder_guid)
    if not layout or layout["schemaType"].get("qualifiedName") != LAYOUT_QN:
        raise RuntimeError(f"{name} is not bound to the trial layout (found {layout and layout['schemaType']})")
    say(f"{name} is governed by the rule.")
    return folder_guid


def _reports(egeria, folder_guid):
    """{report guid: annotation} for this folder's conformance results against the trial layout."""
    out = {}
    for annotation in egeria.discovery.get_layout_conformance(folder_guid, page_size=100) or []:
        properties = annotation.get("properties") or {}
        if properties.get("annotationType") != CONFORMANCE or LAYOUT_QN not in (properties.get("jsonProperties") or ""):
            continue
        # ReportedAnnotation has the survey report at end 1 and the annotation at end 2: we start from the annotation.
        for report in egeria.related(annotation["guid"], "ReportedAnnotation", start_at_end=2):
            out[report["elementHeader"]["guid"]] = annotation
    return out


def survey_folder(egeria, folder_guid, limit_seconds=600, every=5, say=print):
    """Run Egeria's folder survey on one folder, wait for it, and return the result THIS run reported."""
    before = set(_reports(egeria, folder_guid))
    action = _guid(egeria.curation.initiate_file_folder_survey(folder_guid, request_parameters=dict(SURVEY_PARAMETERS)),
                   "start the folder survey")
    started = time.monotonic()
    status = None
    while status not in FINISHED:
        if time.monotonic() - started > limit_seconds:
            raise TimeoutError(f"the survey was still {status} after {limit_seconds} seconds (engine action {action}). "
                               f"No result is reported.")
        time.sleep(every)
        element = egeria.explorer.get_element_by_guid(action)
        properties = element.get("properties") or {} if isinstance(element, dict) else {}
        status = str(properties.get("activityStatus") or "").upper().replace(" ", "_") or None
    took = time.monotonic() - started
    if status != "COMPLETED":
        raise RuntimeError(f"the survey ended {status}: {properties.get('completionMessage')}")
    say(f"Survey COMPLETED in {took:.0f} s (time limit {limit_seconds} s).")
    new = {guid: annotation for guid, annotation in _reports(egeria, folder_guid).items() if guid not in before}
    if len(new) != 1:
        raise RuntimeError(f"expected one new survey report with a conformance result, found {len(new)}")
    report_guid, annotation = next(iter(new.items()))
    result = conformance_result(annotation)
    result["requestsForAction"] = len(egeria.discovery.get_path_violations(survey_report_guid=report_guid, page_size=100) or [])
    result["folderGuid"] = folder_guid
    return result
