"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Editing reference data: lists (ReferenceDataSet) and their entries (ReferenceDataValue), and in the same way the allowed
values of a property (ValidMetadataValue). A property is itself a ValidMetadataValue, without a value, that the values are linked to.

Everyone can read. Every change is made as the person signed in, never as the Portal's configured user, and only for a
Portal administrator or somebody named in EGERIA_LIST_EDITORS (Egeria user ids, comma-separated; empty: administrators
only). It gives them no other administrator rights. Each route checks this itself, whatever the page shows. What came from
a content pack is view only.

GET  /api/valid-value-editor/lists/{guid}          → the list and its entries, in order
POST /api/valid-value-editor/lists                 → a new list
POST /api/valid-value-editor/lists/{guid}/entries  → a new entry, as a draft
GET  /api/valid-value-editor/properties/{name}     → a property and its values, in order; the two routes below take its GUID
PUT  /api/valid-value-editor/lists/{guid}/order    → the entries in a new order
PUT  /api/valid-value-editor/elements/{guid}       → change a list, an entry or a property's value

There is no delete: an entry is retired (content status DEPRECATED) with a reason. A change sends only what the person
changed and is merged by Egeria. It is refused (409) when the element has another version than the one the person opened.
The order is kept twice, on the link to the list and on the entry, because readers of Egeria use one or the other.
"""

import os
import re
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict

import egeria_feedback_handler as signed_in
from egeria_auth import _token_expired, apply_token, check_client_platform, get_request_token, service_password, use_token

router = APIRouter(prefix="/api/valid-value-editor", tags=["valid-value-editor"])

LIST_TYPE, ENTRY_TYPE, VALUE_TYPE = "ReferenceDataSet", "ReferenceDataValue", "ValidMetadataValue"
VALUE_NAME = "Egeria:ValidMetadataValue:"   # then the type it is for (or nothing), ":", the property, "-(", the value and ")"
STATUSES = ("DRAFT", "PROPOSED", "APPROVED", "ACTIVE", "DEPRECATED")
RETIRED = "DEPRECATED"
REASON = "retiredReason"            # the key in additionalProperties; the type has no property for it
TEXTS = ("displayName", "description", "preferredValue", "scope", "usage")
NO_NEW_VALUES = "This property came from another server, so new values can't be added here."
PACK_LIST = "This list came from a content pack, so it can't be changed here. To make your own, use New list."
OTHER_LIST = "This list came from another server, so it can't be changed here. To make your own, use New list."
NOT_AN_EDITOR = "you aren't one of the people who may change reference data in this Portal."


class Egeria:
    """The few calls the editor makes, each as `caller`; for a read without a sign-in, as the Portal's configured user."""

    def __init__(self, caller):
        from pyegeria import MetadataExpert, ReferenceDataManager
        url = os.environ.get("EGERIA_PLATFORM_URL", "https://localhost:9443")
        server = os.environ.get("EGERIA_VIEW_SERVER", "qs-view-server")
        user = os.environ.get("EGERIA_USER", "erinoverview")
        self.values, self.expert = (c(view_server=server, platform_url=url, user_id=user, user_pwd=service_password())
                                    for c in (ReferenceDataManager, MetadataExpert))
        for client in (self.values, self.expert):
            if caller.token:
                check_client_platform(client, caller.token)
                use_token(client, caller.token)
            else:
                apply_token(client)

    def read(self, guid: str) -> dict:
        found = self.values.get_valid_value_definition_by_guid(guid, output_format="JSON", graph_query_depth=1)
        found = found[0] if isinstance(found, list) and found else found
        if not isinstance(found, dict):
            raise HTTPException(status_code=404, detail="Egeria couldn't find it. It may have been deleted.")
        return found

    def named(self, qualified_name: str) -> str:
        """The GUID of the element with this unique name, or nothing."""
        found = self.expert.get_metadata_guid_by_unique_name(qualified_name, "qualifiedName")
        return "" if not found or found == "No elements found" else found

    def create(self, properties: dict) -> str:
        guid = self.values.create_valid_value_definition(
            {"class": "NewElementRequestBody", "isOwnAnchor": True, "properties": properties})
        if not guid or guid == "No elements found":
            raise HTTPException(status_code=502, detail="Egeria didn't say what it created. Look before you try again.")
        return guid

    def update(self, guid: str, properties: dict) -> None:
        self.values.update_valid_value_definition(guid, {
            "class": "UpdateElementRequestBody", "mergeUpdate": True,
            "properties": {"class": "ValidValueDefinitionProperties", **properties}})

    def link(self, list_guid: str, entry_guid: str, ordinal: Optional[int]) -> None:
        self.values.link_valid_value_definition(list_guid, entry_guid, {
            "class": "NewRelationshipRequestBody",
            "properties": {"class": "ValidValueMemberProperties", "isDefaultValue": False, **_given(ordinal=ordinal)}})

    def number_link(self, link_guid: str, ordinal: int) -> None:
        self.expert.update_related_elements_properties(link_guid, {
            "class": "UpdatePropertiesRequestBody", "mergeUpdate": True,
            "properties": {"class": "ElementProperties", "propertyValueMap": {"ordinal": {
                "class": "PrimitiveTypePropertyValue", "typeName": "int",
                "primitiveTypeCategory": "OM_PRIMITIVE_TYPE_INT", "primitiveValue": ordinal}}}})

    def remove_new(self, guid: str) -> None:
        """Take back an entry that this same request created and couldn't put in its list."""
        self.values.delete_valid_value_definition(guid)


# ── who, and what went wrong ───────────────────────────────────────────────────

def _may_edit(request: Request, caller) -> bool:
    """`caller` is who their Egeria token says; Egeria checks that token on every call, so a made-up one changes nothing."""
    if not caller.user:
        return False
    named = {user.strip() for user in os.environ.get("EGERIA_LIST_EDITORS", "").split(",")} - {""}
    return caller.user in named or signed_in._is_portal_admin(request, caller)


def _open(what: str, request: Request, change: bool = False) -> tuple:
    """(Egeria, may this person edit). For a change: refused unless a signed-in editor asks from the Portal's page."""
    caller = signed_in._who(request)
    signed_in._caller.set(caller)
    editor = _may_edit(request, caller)
    if change:
        if not caller.user:
            raise HTTPException(status_code=401, detail=f"{what}: you aren't signed in.")
        if not get_request_token() and request.headers.get(signed_in.PAGE_HEADER) != "1":
            raise HTTPException(status_code=403, detail=f"{what}: reload the page and try again.")
        if not editor:
            raise HTTPException(status_code=403, detail=f"{what}: {NOT_AN_EDITOR}")
    try:
        if caller.token and _token_expired(caller.token):
            raise HTTPException(status_code=401, detail=signed_in.SIGN_IN_AGAIN)
        return Egeria(caller), editor
    except Exception as exc:
        raise signed_in._refuse(what, exc)


def _stop(status: int, what: str, why: str) -> HTTPException:
    return HTTPException(status_code=status, detail=f"{what}: {why}")


# ── reading ────────────────────────────────────────────────────────────────────

def _header(element: dict) -> dict:
    return element.get("elementHeader") or {}


def _type(element: dict) -> str:
    return (_header(element).get("type") or {}).get("typeName") or ""


def _ours(header: dict) -> bool:
    """Whether it was made here. Anything else, or an origin that isn't given, is view only."""
    return (header.get("origin") or {}).get("originCategory") == "LOCAL_COHORT"


def _is_property(element: dict) -> bool:
    return _type(element) == VALUE_TYPE and not (element.get("properties") or {}).get("preferredValue")


def _for_type(props: dict) -> str:
    """The type a property's value is for, from its unique name; nothing when it is for every type."""
    name = props.get("qualifiedName") or ""
    return name[len(VALUE_NAME):].split(":", 1)[0] if name.startswith(VALUE_NAME) else ""


def _from_pack(header: dict) -> bool:
    return (header.get("origin") or {}).get("originCategory") == "CONTENT_PACK"


def _source(header: dict) -> str:
    origin = header.get("origin") or {}
    if _from_pack(header):
        name = origin.get("homeMetadataCollectionName")
        return f"From a content pack: {name}" if name else "From a content pack"
    return "" if _ours(header) else "Not made here"


def _details(props: dict) -> dict:
    return dict(props.get("additionalProperties") or {})


def _element(element: dict, editor: bool) -> dict:
    header, props = _header(element), element.get("properties") or {}
    versions, status = header.get("versions") or {}, props.get("contentStatus") or ""
    ours = _ours(header)
    return {
        "guid": header.get("guid") or "", "type": _type(element), "version": versions.get("version"),
        "updatedBy": versions.get("updatedBy") or versions.get("createdBy") or "",
        "updateTime": versions.get("updateTime") or versions.get("createTime") or "",
        **{name: props.get(name) or "" for name in ("qualifiedName", *TEXTS)},
        "isCaseSensitive": props.get("isCaseSensitive"), "contentStatus": status, "retired": status == RETIRED,
        "retiredReason": (_details(props).get(REASON) or "") if status == RETIRED else "",
        "source": _source(header), "canEdit": editor and ours and not _is_property(element),
        "forType": _for_type(props) if _type(element) == VALUE_TYPE else "",
    }


def _member(link: dict, editor: bool) -> dict:
    related, header = link.get("relatedElement") or {}, link.get("relationshipHeader") or {}
    on_link = link.get("relationshipProperties") or {}
    return {**_element(related, editor), "isDefault": bool(on_link.get("isDefaultValue")),
            "linkOrdinal": on_link.get("ordinal"), "ordinal": (related.get("properties") or {}).get("ordinal"),
            "_link": header.get("guid") or "", "_link_ours": _ours(header)}


def _place(entry: dict) -> tuple:
    """The number on the link, then the one on the entry, then the name. Without any number: last."""
    numbers = [entry["linkOrdinal"], entry["ordinal"]]
    return (*((n is None, n or 0) for n in numbers),
            (entry["displayName"] or entry["preferredValue"]).lower(), entry["guid"])


def _entries(element: dict, editor: bool) -> list[dict]:
    return sorted((_member(link, editor) for link in element.get("validValueMembers") or []), key=_place)


def _plain_property(props: dict) -> bool:
    """Not the key of a map, such as additionalProperties: Egeria names those values in another way."""
    return bool(props.get("identifier")) and props.get("qualifiedName") == f"{VALUE_NAME}:{props['identifier']}-"


def _note(element: dict, can_add: bool) -> str:
    """Why someone who may edit can't here. Nothing when they can."""
    if can_add:
        return ""
    if _is_property(element):
        return NO_NEW_VALUES
    if _type(element) != LIST_TYPE or _ours(_header(element)):
        return ""
    return PACK_LIST if _from_pack(_header(element)) else OTHER_LIST


def _answer(element: dict, editor: bool) -> dict:
    whole = _element(element, editor)
    entries = [{k: v for k, v in e.items() if not k.startswith("_")} for e in _entries(element, editor)]
    props, is_property = element.get("properties") or {}, _is_property(element)
    ours = editor and _ours(_header(element)) and (whole["type"] == LIST_TYPE or is_property)
    can_add = ours or (editor and is_property and _from_pack(_header(element)))
    return {"list": whole, "entries": entries, "statuses": list(STATUSES), "property": (props.get("identifier") or "") if is_property else "",
            "canAdd": can_add and (not is_property or _plain_property(props)), "canOrder": ours and len(entries) > 1,
            "note": _note(element, can_add) if editor else ""}


def _our_list(store: Egeria, guid: str, what: str, adding: bool = False) -> dict:
    """`adding`: a property from a content pack will do too. A value added to one is still there when the pack is loaded again."""
    element = store.read(guid)
    if _type(element) != LIST_TYPE and not _is_property(element):
        raise _stop(400, what, "it isn't a reference data list or a property with values.")
    if not _ours(_header(element)) and not (adding and _is_property(element) and _from_pack(_header(element))):
        raise _stop(403, what, f"the {'property' if _is_property(element) else 'list'} came from a content pack or another server, so it can only be viewed.")
    return element


@router.get("/lists/{guid}", summary="A reference data list and its entries, in order")
def get_list(guid: str, request: Request):
    what = "Couldn't read the list"
    store, editor = _open(what, request)
    try:
        return _answer(store.read(guid), editor)
    except Exception as exc:
        raise signed_in._refuse(what, exc)


@router.get("/properties/{name}", summary="A property and its allowed values, in order")
def get_property(name: str, request: Request):
    what = "Couldn't read the values"
    store, editor = _open(what, request)
    try:
        guid = store.named(f"{VALUE_NAME}:{name}-")
        if not guid:
            raise _stop(404, what, f"Egeria has no list of values for the property {name}.")
        return _answer(store.read(guid), editor)
    except Exception as exc:
        raise _tell(what, exc)


@router.get("/access", summary="Whether this person may change reference data")
def get_access(request: Request):
    caller = signed_in._who(request)
    return {"signedIn": bool(caller.user), "canCreate": _may_edit(request, caller)}


# ── changing ───────────────────────────────────────────────────────────────────

class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")       # a field that would be ignored is refused instead


class NewList(_Body):
    displayName: str
    description: str = ""


class NewEntry(_Body):
    preferredValue: str
    displayName: str = ""
    description: str = ""
    scope: str = ""
    forType: str = ""                               # only for a property's value
    isCaseSensitive: Optional[bool] = None


class Change(_Body):
    """`version` is the one the person opened. The rest only if the person changed it."""
    version: int
    displayName: Optional[str] = None
    description: Optional[str] = None
    preferredValue: Optional[str] = None
    scope: Optional[str] = None
    usage: Optional[str] = None
    isCaseSensitive: Optional[bool] = None
    contentStatus: Optional[str] = None
    retiredReason: Optional[str] = None


class Order(_Body):
    """The entries' GUIDs: `seen` as they were shown to the person, `wanted` as they should be."""
    seen: list[str]
    wanted: list[str]


def _given(**properties: Any) -> dict:
    return {k: v for k, v in properties.items() if v not in (None, "")}


@router.post("/lists", summary="Create a reference data list")
def create_list(body: NewList, request: Request):
    what = "Couldn't create the list"
    store, editor = _open(what, request, change=True)
    name = body.displayName.strip()
    if not name:
        raise _stop(400, what, "give it a name.")
    qualified_name = f"{LIST_TYPE}::{name}"
    try:
        if store.named(qualified_name):
            raise _stop(409, what, f"there already is a list named {name}.")
        guid = store.create({"class": f"{LIST_TYPE}Properties", "qualifiedName": qualified_name,
                              **_given(displayName=name, description=body.description.strip())})
        return _answer(store.read(guid), editor)
    except Exception as exc:
        raise _tell(what, exc)


def _tell(what: str, exc: Exception) -> HTTPException:
    """The error as it is when its text already says `what`; otherwise the feedback routes' words for a failed call."""
    if isinstance(exc, HTTPException) and str(exc.detail).startswith(what):
        return exc
    return signed_in._refuse(what, exc)


def _new_value(whole: dict, value: str, for_type: str, scope: str, what: str) -> dict:
    """What Egeria's own "set up a valid value" writes for a property's value. That call isn't used, as it replaces a value
    that is there, and can't make a draft."""
    props = whole.get("properties") or {}
    if not _plain_property(props):
        raise _stop(400, what, "values for the keys of a map can't be added here.")
    if scope.strip():
        raise _stop(400, what, "a property's value has no scope of its own.")
    if for_type and not for_type.isidentifier():
        raise _stop(400, what, f"{for_type} isn't the name of a type.")
    others = [(m.get("relatedElement") or {}).get("properties") or {} for m in whole.get("validValueMembers") or []]
    kinds = {o.get("dataType") for o in others} - {None, ""}
    kind = kinds.pop() if len(kinds) == 1 else "string"
    if kind == "int" and not re.fullmatch(r"-?\d+", value):
        raise _stop(400, what, f"the values of {props['identifier']} are whole numbers.")
    return {"class": f"{VALUE_TYPE}Properties", "qualifiedName": f"{VALUE_NAME}{for_type}:{props['identifier']}-({value})",
            "identifier": props["identifier"], "category": "Valid Metadata Values", "dataType": kind,
            **_given(usage=for_type, scope=props.get("scope"))}


@router.post("/lists/{guid}/entries", summary="Add an entry, as a draft")
def create_entry(guid: str, body: NewEntry, request: Request):
    what = "Couldn't add the entry"
    store, editor = _open(what, request, change=True)
    value = body.preferredValue.strip()
    if not value:
        raise _stop(400, what, "give it a value.")
    try:
        whole = _our_list(store, guid, what, adding=True)
        entries = _entries(whole, editor)
        for_type, is_property = body.forType.strip(), _is_property(whole)
        if any(e["preferredValue"] == value and e["forType"] == for_type for e in entries):
            raise _stop(409, what, f"the list already has the value {value}{' for ' + for_type if for_type else ''}.")
        if is_property:
            properties = _new_value(whole, value, for_type, body.scope, what)
        elif for_type:
            raise _stop(400, what, "an entry of a reference data list isn't for one type.")
        else:
            list_name = (whole.get("properties") or {}).get("qualifiedName") or guid
            properties = {"class": f"{ENTRY_TYPE}Properties", **_given(scope=body.scope.strip()),
                          "qualifiedName": f"{ENTRY_TYPE}::{list_name.removeprefix(LIST_TYPE + '::')}::{value}"}
        qualified_name = properties["qualifiedName"]
        if store.named(qualified_name):
            raise _stop(409, what, f"Egeria already has an entry with the unique name {qualified_name}.")
        # Entries without a number come last, by name. Beside those a new one gets none either, or it would come before them.
        numbers = [[n for n in (e["linkOrdinal"], e["ordinal"]) if n is not None] for e in entries]
        ordinal = max((n for own in numbers for n in own), default=0) + 1 if all(numbers) else None
        new = store.create({**properties, "contentStatus": "DRAFT",
                            **_given(preferredValue=value, displayName=body.displayName.strip() or value,
                                     description=body.description.strip(), isCaseSensitive=body.isCaseSensitive, ordinal=ordinal)})
        try:
            store.link(guid, new, ordinal)
        except Exception:
            try:
                store.remove_new(new)
            except Exception as left:  # noqa: BLE001 - said below; the first failure is the one to report
                signed_in.logger.warning(f"valid value editor: entry {new} is in no list ({type(left).__name__})")
                raise _stop(502, what, f"Egeria created it but didn't put it in the list. Its unique name is {qualified_name}.")
            raise
        return _answer(store.read(guid), editor)
    except Exception as exc:
        raise _tell(what, exc)


def _changes(body: Change, props: dict, what: str, kind: str) -> dict:
    """The properties to send: only what differs from what Egeria has."""
    asked = body.model_dump(exclude_unset=True, exclude={"version", "retiredReason"})
    out: dict = {}
    for name in TEXTS:
        if asked.get(name) is None:
            continue
        new, old = asked[name].strip(), props.get(name) or ""
        if new == old:
            continue
        if not new and name in ("displayName", "preferredValue"):
            raise _stop(400, what, f"the {'name' if name == 'displayName' else 'value'} can't be empty.")
        if name == "preferredValue" and kind != ENTRY_TYPE:
            raise _stop(400, what, "the value can't be changed. Retire it and add another.")
        if name in ("scope", "usage") and kind == VALUE_TYPE:
            raise _stop(400, what, f"the {name} of a property's value is set by Egeria.")
        out[name] = new                                             # "" empties a text: a merge can't remove it
    if asked.get("isCaseSensitive") is not None and asked["isCaseSensitive"] != props.get("isCaseSensitive"):
        out["isCaseSensitive"] = asked["isCaseSensitive"]

    before = props.get("contentStatus") or ""
    after = asked.get("contentStatus") or before
    if after != before:
        if after not in STATUSES:
            raise _stop(400, what, f"{after} isn't one of the statuses offered.")
        out["contentStatus"] = after
    details = _details(props)
    old_reason = details.get(REASON) or ""
    if after == RETIRED:
        reason = old_reason if body.retiredReason is None else body.retiredReason.strip()
        if before == RETIRED and body.retiredReason is None:
            return out                                              # retired before, and the reason isn't being changed
        if not reason:
            raise _stop(400, what, "say why it is retired.")
    else:
        reason = ""
        if (body.retiredReason or "").strip():
            raise _stop(400, what, "a reason is kept only for a retired entry.")
    if reason != old_reason:
        details.pop(REASON, None)
        if reason or not details:
            details[REASON] = reason                                # Egeria ignores an empty map, so the last key stays, empty
        out["additionalProperties"] = details                       # Egeria replaces the whole map
    return out


@router.put("/elements/{guid}", summary="Change a list or an entry")
def change_element(guid: str, body: Change, request: Request):
    what = "Couldn't save"
    store, editor = _open(what, request, change=True)
    try:
        element = store.read(guid)
        kind, header = _type(element), _header(element)
        if kind not in (LIST_TYPE, ENTRY_TYPE, VALUE_TYPE) or _is_property(element):
            raise _stop(400, what, "it isn't a reference data list, an entry or a value of a property.")
        if not _ours(header):
            raise _stop(403, what, "it came from a content pack or another server, so it can only be viewed.")
        now = _element(element, editor)
        if now["version"] != body.version:
            by = f" by {now['updatedBy']}" if now["updatedBy"] else ""
            raise _stop(409, what, f"it was changed{by} after you opened it. Nothing was saved. Press Cancel to see the change, then try again.")
        changes = _changes(body, element.get("properties") or {}, what, kind)
        if changes:
            store.update(guid, changes)
            element = store.read(guid)
            stored = element.get("properties") or {}
            wrong = [name for name, wanted in changes.items() if (stored.get(name) or None) != (wanted or None)]
            if wrong:
                raise _stop(502, what, f"Egeria accepted the change but still shows the old {', '.join(wrong)}. Reload the page.")
        return {"element": _element(element, editor), "saved": sorted(changes)}
    except Exception as exc:
        raise _tell(what, exc)


@router.put("/lists/{guid}/order", summary="Put the entries in a new order")
def order_entries(guid: str, body: Order, request: Request):
    what = "Couldn't save the order"
    store, editor = _open(what, request, change=True)
    if len(body.wanted) != len(set(body.wanted)) or sorted(body.wanted) != sorted(body.seen):
        raise _stop(400, what, "the new order must have each entry once.")
    started = False
    try:
        entries = _entries(_our_list(store, guid, what), editor)
        if [e["guid"] for e in entries] != body.seen:
            raise _stop(409, what, "the list was changed after you opened it. Nothing was saved. Press Cancel to see the change, then order it again.")
        by_guid = {e["guid"]: e for e in entries}
        if any(not e["_link_ours"] or not e["_link"] for e in entries):
            raise _stop(403, what, "some entries were put in this list by a content pack or another server.")
        for number, entry_guid in enumerate(body.wanted, 1):
            entry = by_guid[entry_guid]
            if entry["linkOrdinal"] != number:
                started = True
                store.number_link(entry["_link"], number)
            if entry["ordinal"] != number and not entry["source"]:
                started = True
                store.update(entry_guid, {"ordinal": number})
        whole = _answer(store.read(guid), editor)
        if [e["guid"] for e in whole["entries"]] != body.wanted:
            raise _stop(502, what, "Egeria shows another order than the one saved. Reload the page.")
        return whole
    except Exception as exc:
        told = _tell(what, exc)
        if started and told.status_code != 401 and "Reload" not in str(told.detail):
            told = HTTPException(status_code=told.status_code, detail=f"{told.detail} Part of the new order may be saved. Reload the page.")
        raise told
