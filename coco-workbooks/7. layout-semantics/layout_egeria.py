# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""Notebooks 05 and 08: record layouts in Egeria, run Egeria's folder survey, and compare the findings.

The names used when none are given are notebook 05's. Notebook 08 gives its own, and also links folders to the folder they are in, so
that one survey checks them all.

The comparison functions are plain Python. The Egeria functions need a pyegeria with directory layouts; they import it
when they run, so this file can be imported without it.

Two layout models. On a platform with Egeria's folder layout specifications (model 0583), a layout is a profile published
with pyegeria's profile_to_specification and publish_specification (`ensure_specification`), bound to its
LayoutStandardRule by DataFolderLayoutDefinition; a DirectorySchemaType is then only what a survey found. On a platform
without them, a layout is a template written as a DirectorySchemaType (`ensure_layout`), linked to its rule with
ImplementedBy: that older path is kept for such platforms only, and `ensure_layout` refuses on a platform that has
specifications. A hand-written template has no profile, so it cannot be published as a specification.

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

SPECIFICATION_PREFIX = "DataFolderLayoutSpecification::"

MISSING, UNEXPECTED, TOO_MANY, CONTENT, MISNAMED = "missing", "unexpected", "too many", "file content", "misnamed"
# The four kinds a template reports, and the four more a specification adds (model 0583).
_KIND = {"MISSING_REQUIRED": MISSING, "UNEXPECTED_FILE": UNEXPECTED, "UNEXPECTED_DIRECTORY": UNEXPECTED, "TOO_MANY": TOO_MANY,
         "MISNAMED": MISNAMED, "MISSING_CONTENT_FIELD": CONTENT, "INVALID_CONTENT_VALUE": CONTENT, "UNREADABLE_CONTENT": CONTENT}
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
    layout = data.get("layoutSpecification") or data.get("layoutStandard")
    return {"findings": violations, "violationCount": count, "checkedCount": checked,
            "conformanceScore": int(properties["conformanceScore"]), "layoutStandard": layout,
            "layoutModel": "specification" if data.get("layoutSpecification") else "template",
            "uncheckedCount": data.get("uncheckedCount"), "rule": data.get("rule"),
            "ruleIds": sorted({v["ruleId"] for v in violations if v.get("ruleId")}),
            "enforcementMode": data.get("enforcementMode")}


def by_rule(findings):
    """{ruleId: count} for a specification's findings: which of the profile's rules each problem broke. A finding with
    no ruleId (a template's) is counted under "not recorded"."""
    out = {}
    for f in findings:
        key = f.get("ruleId") or "not recorded"
        out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items()))


# ---- Egeria -----------------------------------------------------------------------------------------------------------------------------

class Egeria:
    """The pyegeria clients the notebook needs, signed in as one user. The password is used and not kept here."""

    def __init__(self, view_server, platform_url, user_id, password):
        from pyegeria.omvs.asset_maker import AssetMaker
        from pyegeria.omvs.automated_curation import AutomatedCuration
        from pyegeria.omvs.classification_explorer import ClassificationExplorer
        from pyegeria.omvs.data_discovery import DataDiscovery
        from pyegeria.omvs.governance_officer import GovernanceOfficer
        from pyegeria.omvs.schema_maker import SchemaMaker

        def client(cls):
            made = cls(view_server, platform_url, user_id, password)
            made.create_egeria_bearer_token()
            return made

        self.assets = client(AssetMaker)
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

    def has_specifications(self):
        """Whether the platform has folder layout specifications (model 0583): True, False, or None when that could not be
        read. None is not False: the caller decides, and says so."""
        from pyegeria.core.async_runner import run_sync
        from pyegeria.core.egeria_layout_gate import async_specification_types_status
        return run_sync(async_specification_types_status(self.explorer))

    def related(self, guid, relationship, start_at_end):
        """The elements related to `guid`, where `start_at_end` says which end of the relationship `guid` is at (1 or 2)."""
        from pyegeria.core.async_runner import run_sync
        from pyegeria.core.directory_layout import async_related
        return run_sync(async_related(self.explorer, guid, relationship, start_at_end=start_at_end))


def _guid(value, what):
    if not (isinstance(value, str) and _GUID.fullmatch(value)):
        raise RuntimeError(f"{what}: Egeria returned no GUID ({value!r})")
    return value


def specification_name(profile_id, version):
    """The qualified name publish_specification gives a profile's specification."""
    return f"{SPECIFICATION_PREFIX}{profile_id}::{version}"


def trial_profile(profile, prefix):
    """A copy of a parsed profile under a trial name (`prefix` + its id), so a trial never writes over a published one.
    The ids of the bases it extends are not changed: `ensure_specification` publishes each base under the prefix and gives
    publish_specification its GUID by the base's own id."""
    return dict(profile, profile_id=prefix + str(profile["profile_id"]))


def ensure_specification(egeria, profile, rule_qn, say=print, *, extended=None, prefix=PREFIX, display_name=None, mode="enforced",
                         description="Trial: folders governed by this rule follow the published layout."):
    """Publish a profile as a folder layout specification (model 0583) under a trial name and bind it to its rule.

    `profile` is the parsed profile (a dict), `extended` maps each profile id it extends to its parsed dict. Each base with
    rules of its own is published first, as its own specification. publish_specification finds and updates what is there,
    so running this again makes no second copy. Returns {"specification": guid, "qualifiedName", "rule": guid,
    "translation"}: the translation's not_carried and not_judged say what the specification cannot check.
    Refuses on a platform without specifications, and when that cannot be read."""
    from pyegeria.layout import profile_to_specification
    from pyegeria.layout.publish import publish_specification

    has = egeria.has_specifications()
    if has is not True:
        raise RuntimeError("this platform has no folder layout specifications (model 0583)" if has is False else
                           "whether this platform has folder layout specifications could not be read; nothing was published")
    extended = extended or {}
    trial_bases = {k: trial_profile(v, prefix) for k, v in extended.items()}
    translation = profile_to_specification(trial_profile(profile, prefix), trial_bases)
    bases = {}
    for base_id in translation.extends:          # the bases with rules of their own, by their own ids
        base = profile_to_specification(trial_bases[base_id], trial_bases)
        bases[base_id] = _guid(publish_specification(egeria.explorer, base).specification_guid, f"publish {base.qualified_name}")
        say(f"Published the base specification {base.qualified_name}.")
    rule_guid = egeria.find_guid(rule_qn)
    if rule_guid is None:
        rule_guid = _guid(egeria.governance.create_layout_standard_rule(
            rule_qn, display_name or rule_qn, enforcement_mode=mode, version_identifier=str(profile["version"]),
            description=description), "create rule")
        say("Created the layout standard rule.")
    result = publish_specification(egeria.explorer, translation, rule_guid=rule_guid, bases=bases)
    spec_guid = _guid(result.specification_guid, f"publish {translation.qualified_name}")
    say(f"Published {translation.qualified_name}: {result.created} created, {result.updated} updated, "
        f"{result.unchanged} unchanged.")
    bound = [e["elementHeader"]["guid"] for e in egeria.related(rule_guid, "DataFolderLayoutDefinition", start_at_end=1)]
    if spec_guid not in bound:
        raise RuntimeError(f"the rule is not bound to {translation.qualified_name} (DataFolderLayoutDefinition); found {bound}")
    say("The rule is bound to the specification.")
    return {"specification": spec_guid, "qualifiedName": translation.qualified_name, "rule": rule_guid,
            "translation": translation}


def ensure_layout(egeria, template, say=print, *, qualified_name=LAYOUT_QN, display_name=f"{PREFIX}bids-study-layout", prefix=PREFIX,
                  description="Trial (notebook 05): hand-written layout of the generated study. Not a BIDS validator."):
    """The DirectorySchemaType for `template` and its path segments, creating only what is missing. Checks what was stored.

    The older layout model, for a platform without folder layout specifications only: refused on one that has them."""
    from pyegeria.core import directory_layout as dl

    if egeria.has_specifications() is True:
        raise RuntimeError("this platform has folder layout specifications (model 0583): publish a profile with "
                           "ensure_specification instead. A template layout is not written there.")

    wanted = dl.template_to_segments(template)
    layout_qn = qualified_name
    schema_guid = egeria.find_guid(layout_qn)
    if schema_guid is None:
        schema_guid = _guid(egeria.schema.create_directory_schema_type(
            layout_qn, display_name, version_identifier="1.0", description=description), "create layout")
        say("Created the directory layout.")
    else:
        say("The directory layout is already there.")
    made = 0

    def walk(parent_guid, parent_is_schema_type, parent_path, segments):
        nonlocal made
        for position, segment in enumerate(segments, 1):
            path = dl.segment_path(parent_path, segment)
            qualified_name = dl.segment_qualified_name(layout_qn, path)
            guid = egeria.find_guid(qualified_name)
            if guid is None:
                guid = _guid(egeria.schema.create_path_segment(
                    parent_guid, position, segment["segmentType"], segment["namePattern"],
                    parent_is_schema_type=parent_is_schema_type, qualified_name=qualified_name,
                    display_name=prefix + segment["namePattern"], required=segment["required"], multiple=segment["multiple"],
                    anchor_guid=schema_guid), f"create segment {path}")
                made += 1
            walk(guid, False, path, segment.get("children") or [])

    walk(schema_guid, True, "", wanted)
    say(f"Path segments created this run: {made}.")
    stored = dl.segments_to_template(egeria.schema.get_directory_layout(schema_guid)["segments"])
    if stored != dl.segments_to_template(wanted):
        raise RuntimeError(f"the layout stored in Egeria differs from the template. If you changed the template, change the version "
                           f"in the layout's and the rule's names. Stored:\n{stored}")
    return schema_guid


def ensure_rule(egeria, schema_guid, say=print, *, qualified_name=RULE_QN, display_name=f"{PREFIX}bids-study-rule", mode="enforced",
                description="Trial (notebook 05): folders governed by this rule follow the trial layout."):
    """The LayoutStandardRule that is ImplementedBy the layout."""
    rule_guid = egeria.find_guid(qualified_name)
    if rule_guid is None:
        rule_guid = _guid(egeria.governance.create_layout_standard_rule(
            qualified_name, display_name, enforcement_mode=mode, version_identifier="1.0", description=description), "create rule")
        say("Created the layout standard rule.")
    linked = egeria.schema.get_directory_layout(schema_guid).get("rule")
    if not linked:
        egeria.governance.link_design_to_implementation(rule_guid, schema_guid)
        linked = egeria.schema.get_directory_layout(schema_guid).get("rule")
    if not linked or linked.get("qualifiedName") != qualified_name:
        raise RuntimeError(f"the layout is not ImplementedBy-linked to the trial rule (found {linked!r})")
    say("The rule is implemented by the layout.")
    return rule_guid


def ensure_folder(egeria, name, egeria_path, rule_guid=None, say=print, *, layout_qn=LAYOUT_QN,
                  description="Trial (notebook 05): generated study."):
    """The folder element for `egeria_path` (as Egeria's platform sees it), governed by the rule. With no rule, only the element.

    `layout_qn` is the layout the rule carries: a specification's name (model 0583), checked through GovernedBy; or a
    template layout's, checked through the folder's layout."""
    qualified_name = f"FileFolder::{FILE_SYSTEM}:{egeria_path}"
    folder_guid = egeria.find_guid(qualified_name)
    if folder_guid is None:
        _guid(egeria.curation.create_folder_element_from_template(
            egeria_path, name, FILE_SYSTEM, description=description), f"create folder {name}")
        folder_guid = egeria.find_guid(qualified_name)
        if folder_guid is None:
            raise RuntimeError(f"the folder was created but is not found as {qualified_name}")
        say(f"Created the folder element for {name}.")
    if rule_guid is None:
        return folder_guid
    if str(layout_qn).startswith(SPECIFICATION_PREFIX):
        governed = lambda: [e["elementHeader"]["guid"] for e in egeria.related(folder_guid, "GovernedBy", start_at_end=2)]  # noqa: E731
        if rule_guid not in governed():
            egeria.governance.attach_governed_by_definition(folder_guid, rule_guid)
        if rule_guid not in governed():
            raise RuntimeError(f"{name} is not governed by the rule of {layout_qn}")
        say(f"{name} is governed by the rule.")
        return folder_guid
    layout = egeria.schema.get_folder_layout(folder_guid)
    if layout is None or not layout.get("rule"):
        egeria.governance.attach_governed_by_definition(folder_guid, rule_guid)
        layout = egeria.schema.get_folder_layout(folder_guid)
    if not layout or layout["schemaType"].get("qualifiedName") != layout_qn:
        raise RuntimeError(f"{name} is not bound to the trial layout (found {layout and layout['schemaType']})")
    say(f"{name} is governed by the rule.")
    return folder_guid


def parents(egeria, folder_guid):
    """The GUIDs of the folders this one is linked to as the folder inside (FolderHierarchy: the outer folder is at end 1)."""
    return [f["elementHeader"]["guid"] for f in egeria.related(folder_guid, "FolderHierarchy", start_at_end=2)]


def ensure_link(egeria, outer_guid, inner_guid, what, say=print):
    """The link that says the inner folder is in the outer one. Read back after it is made. Another parent is never replaced."""
    found = parents(egeria, inner_guid)
    if not found:
        egeria.assets.link_folder_hierarchy(outer_guid, inner_guid)
        found = parents(egeria, inner_guid)
        say(f"Linked {what}.")
    if found != [outer_guid]:
        raise RuntimeError(f"{what}: expected one parent folder, {outer_guid}; Egeria has {found}")


def _conformance(egeria, folder_guid, page_size=100, most=200):
    """Every layout result of a folder. A page can be short, or empty, before the end, because Egeria leaves out what you may not see after
    it has cut the page; two empty pages in a row are the end."""
    found, empty = [], 0
    for page in range(most):
        got = egeria.discovery.get_layout_conformance(folder_guid, start_from=page * page_size, page_size=page_size) or []
        found += got
        empty = 0 if got else empty + 1
        if empty == 2:
            return found
    raise RuntimeError(f"the folder's layout results did not end after {most} pages; not using a partial list")


def _reports(egeria, folder_guid, layout_qn=LAYOUT_QN):
    """{report guid: annotation} for this folder's conformance results against the layout."""
    out = {}
    for annotation in _conformance(egeria, folder_guid):
        properties = annotation.get("properties") or {}
        if properties.get("annotationType") != CONFORMANCE or layout_qn not in (properties.get("jsonProperties") or ""):
            continue
        # ReportedAnnotation has the survey report at end 1 and the annotation at end 2: we start from the annotation.
        for report in egeria.related(annotation["guid"], "ReportedAnnotation", start_at_end=2):
            out[report["elementHeader"]["guid"]] = annotation
    return out


def survey_folder(egeria, folder_guid, limit_seconds=600, every=5, say=print, *, layout_qn=LAYOUT_QN):
    """Run Egeria's folder survey on one folder, wait for it, and return the result THIS run reported against `layout_qn`
    (a template layout's name, or a specification's)."""
    return survey_store(egeria, folder_guid, {folder_guid: layout_qn}, limit_seconds, every, say)[folder_guid]


def survey_store(egeria, folder_guid, layouts, limit_seconds=600, every=5, say=print):
    """Run Egeria's folder survey ONCE, on `folder_guid`, wait for it, and return {folder guid: the result THIS run reported}.

    `layouts` is {folder guid: the qualified name of its layout} for the surveyed folder and those inside it. A folder that this survey
    did not check has None: that is not "no problems"."""
    before = set(_reports(egeria, folder_guid, layouts[folder_guid]))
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
    new = set(_reports(egeria, folder_guid, layouts[folder_guid])) - before
    if len(new) != 1:
        raise RuntimeError(f"expected one new survey report with a conformance result, found {len(new)}")
    report_guid = new.pop()
    requests = len(egeria.discovery.get_path_violations(survey_report_guid=report_guid, page_size=100) or [])
    results = {}
    for guid, layout_qn in layouts.items():
        annotation = _reports(egeria, guid, layout_qn).get(report_guid)
        results[guid] = annotation and dict(conformance_result(annotation), folderGuid=guid)
    results[folder_guid]["requestsForAction"] = requests          # of the whole survey
    return results
