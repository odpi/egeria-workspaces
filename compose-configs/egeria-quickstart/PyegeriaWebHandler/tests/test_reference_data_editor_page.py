# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""The page part of the reference data editor (static/reference-data-editor.js), run under node: it offers only what the
server says this person may do, sends only what they changed, and keeps what they typed when a change is refused."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from test_egeria_feedback import HARNESS, RUN

HERE = Path(__file__).resolve().parent.parent
STATUSES = ["DRAFT", "PROPOSED", "APPROVED", "ACTIVE", "DEPRECATED"]
START = ("CredContext.value = { userId: 'erin', token: 'tok' };\nvar W = ReferenceDataListEditor, changed = 0, "
         "P = { guid: 'l1', onChanged: function() { changed++; } };\ndraw(W, P); await later(); var t = draw(W, P);\n"
         "async function again() { await later(); draw(W, P); await later(); return t = draw(W, P); }\n"
         "function press(label, n) { button(t, label)[n || 0].props.onClick(); return t = draw(W, P); }\n"
         "function type(label, value) { var l = find(t, function(n) { return n.type === 'label' && n.kids[0] === label; })[0];\n"
         "  l.kids[1].props.onChange({ target: { value: value } }); return t = draw(W, P); }\n"
         "function sent(k) { return [asked[k][0], asked[k][1], JSON.parse(asked[k][2])]; }\n")


def entry(value, n, **more):
    return {"guid": value, "version": 7, "displayName": value.upper(), "preferredValue": value, "description": "", "scope": "", "usage": "",
            "contentStatus": "ACTIVE", "retired": False, "retiredReason": "", "source": "", "canEdit": True, "isDefault": False,
            "isCaseSensitive": False, "linkOrdinal": n, "ordinal": n, **more}


def a_list(may=True, source="", entries=None, **more):
    entries = [entry("a", 1), entry("b", 2)] if entries is None else entries
    whole = {**entry("l1", None), "displayName": "Colours", "contentStatus": "", "source": source, "canEdit": may, **more}
    return {"list": whole, "entries": [{**e, "canEdit": may and e["canEdit"]} for e in entries], "statuses": STATUSES,
            "canAdd": may, "canOrder": may and len(entries) > 1}


def page(answers, steps, start=START):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = "".join((HERE / "static" / f).read_text() for f in ("egeria-shared-ui.js", "reference-data-editor.js"))
    js = HARNESS + src + f"\nvar ANSWERS = {json.dumps(answers)};\n" + RUN + \
        "(async function() { var out = [];\n" + start + steps + "\nconsole.log('RESULT' + JSON.stringify(out)); })();"
    done = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout.split("RESULT")[1])


COUNT = "out = ['Add entry', 'Change order', 'Edit list', 'Edit'].map(function(b) { return button(t, b).length; }).concat(text(t).join(' '));"


def test_an_editor_is_offered_the_changes_and_anyone_else_none():
    assert page([[200, a_list()]], COUNT)[:4] == [1, 1, 1, 2]
    *buttons, words = page([[200, a_list(False, "From a content pack: Coco")]], COUNT)
    assert buttons == [0, 0, 0, 0] and "From a content pack: Coco. View only." in words and "Active" in words


def test_a_list_that_cant_be_read_is_not_shown_as_empty():
    *buttons, words = page([[502, {"detail": "Couldn't read the list: why."}]], COUNT)
    assert "Couldn't read the list: why." in words and "no entries" not in words and buttons == [0, 0, 0, 0]
    assert "This list has no entries yet." in page([[200, a_list(entries=[])]], COUNT)[4]


def test_no_status_and_a_reason_are_said():
    words = page([[200, a_list(entries=[entry("a", 1, contentStatus=""),
                                        entry("b", 2, contentStatus="DEPRECATED", retired=True, retiredReason="too pale")])]], COUNT)[4]
    assert "No status" in words and "Deprecated too pale" in words


def test_only_what_was_changed_is_sent_with_the_version_that_was_opened():
    out = page([[200, a_list()], [200, {"element": {}, "saved": ["description"]}], [200, a_list()]],
               "press('Edit', 1); type('Description', 'blue'); press('Save'); await again(); out = [sent(1), changed, text(t).join(' ')];")
    assert out[0] == ["PUT", "/api/valid-value-editor/elements/b", {"version": 7, "description": "blue"}]
    assert out[1] == 1 and "Saved." in out[2]


def test_saving_without_a_change_sends_nothing():
    assert page([[200, a_list()]], "press('Edit'); press('Save'); out = [asked.length, text(t).join(' ')];")[0] == 1


def test_a_refused_change_keeps_what_was_typed_and_says_why():
    steps = """press('Edit'); type('Description', 'my words'); press('Save'); await again();
var box = find(t, function(n) { return n.type === 'textarea'; })[0]; out = [box.props.value, text(t).join(' '), changed];"""
    typed, words, changed = page([[200, a_list()], [409, {"detail": "Couldn't save: it was changed by tom after you opened it."}]], steps)
    assert typed == "my words" and "changed by tom" in words and changed == 0


AGAIN = "CredContext.value = { userId: '%s', token: 'new' }; draw(W, P); await again();\n"


def test_signing_in_again_keeps_what_was_typed_and_reads_the_list():
    steps = "press('Edit'); type('Description', 'my words');\n" + AGAIN % "erin" + \
        "out = [asked.length, find(t, function(n) { return n.type === 'textarea'; })[0].props.value, text(t).join(' ')]; press('Save'); await again(); out.push(sent(2)[2]);"
    newer = a_list(entries=[entry("a", 1, version=8), entry("b", 2, description="toms")])
    calls, typed, words, body = page([[200, a_list()], [200, newer], [200, {}], [200, newer]], steps)
    assert calls == 2 and typed == "my words" and "toms" in words
    assert body == {"version": 7, "description": "my words"}         # still the version that was opened, so a change in between is refused


def test_another_person_doesnt_get_the_open_form():
    steps = "press('Edit'); type('Description', 'my words');\n" + AGAIN % "peter" + "out = find(t, function(n) { return n.type === 'textarea'; }).length;"
    assert page([[200, a_list()], [200, a_list(False)]], steps) == 0


@pytest.mark.parametrize("entries, kept", [(["a", "b"], 1), (["b", "a"], 0)])
def test_signing_in_again_keeps_a_new_order_only_when_the_list_is_the_same(entries, kept):
    steps = "press('Change order'); press('\\u2193');\n" + AGAIN % "erin" + "out = [button(t, 'Save order').length, text(t).join(' ')];"
    shown, words = page([[200, a_list()], [200, a_list(entries=[entry(g, n) for n, g in enumerate(entries)])]], steps)
    assert shown == kept and ("your new order was dropped" in words) is not bool(kept)


def test_cancel_after_a_refused_change_reads_the_list_again():
    steps = """press('Edit'); type('Description', 'x'); press('Save'); await again(); press('Cancel'); await again();
out.push(asked[2][0], asked.length, text(t).join(' ')); press('Edit'); press('Cancel'); out.push(asked.length);"""
    newer = a_list(entries=[entry("a", 1, version=8, description="toms")])
    method, calls, words, after = page([[200, a_list()], [409, {"detail": "Couldn't save: changed."}], [200, newer]], steps)
    assert (method, calls, after) == ("GET", 3, 3) and "toms" in words


def test_cancelling_a_refused_order_doesnt_say_it_was_dropped():
    steps = "press('Change order'); press('\\u2193'); press('Save order'); await again(); press('Cancel'); await again(); out = text(t).join(' ');"
    words = page([[200, a_list()], [409, {"detail": "Couldn't save the order: changed."}], [200, a_list(entries=[entry("b", 1), entry("a", 2)])]], steps)
    assert "dropped" not in words and "Change order" in words


def test_deprecating_asks_why_first():
    steps = """press('Edit'); type('Status', 'DEPRECATED'); out.push(button(t, 'Save')[0].props.disabled, text(t).join(' '));
type('Why is it deprecated?', 'use b'); out.push(button(t, 'Save')[0].props.disabled); press('Save'); await again(); out.push(sent(1)[2]);"""
    off, words, on, body = page([[200, a_list()], [200, {}], [200, a_list()]], steps)
    assert off is True and on is False and "Egeria still accepts a deprecated value." in words
    assert body == {"version": 7, "contentStatus": "DEPRECATED", "retiredReason": "use b"}


def test_making_it_active_again_sends_no_reason():
    old = a_list(entries=[entry("a", 1, contentStatus="DEPRECATED", retired=True, retiredReason="why")])
    steps = "press('Edit'); type('Status', 'ACTIVE'); press('Save'); await again(); out = sent(1)[2];"
    assert page([[200, old], [200, {}], [200, old]], steps) == {"version": 7, "contentStatus": "ACTIVE"}


@pytest.mark.parametrize("now, first", [("", "No status"), ("OBSOLETE", "OBSOLETE")])
def test_a_status_the_portal_doesnt_offer_stays_until_it_is_changed(now, first):
    steps = """press('Edit'); out = find(t, function(n) { return n.type === 'option'; }).map(function(o) { return o.kids[0]; });"""
    assert page([[200, a_list(entries=[entry("a", 1, contentStatus=now)])]], steps) == [first, "Draft", "Proposed", "Approved", "Active", "Deprecated"]


def test_a_new_entry_needs_only_a_value():
    steps = """press('Add entry'); out.push(button(t, 'Add entry')[0].props.disabled); type('Value', 'c'); press('Add entry'); await again();
out.push(sent(1), text(t).join(' '));"""
    off, sent, words = page([[200, a_list()], [200, a_list(entries=[entry("a", 1), entry("b", 2), entry("c", 3)])]], steps)
    assert off is True and sent == ["POST", "/api/valid-value-editor/lists/l1/entries", {"preferredValue": "c"}]
    assert "Entries ( 3 )" in words or "Entries (3)" in words


def test_the_new_order_is_sent_with_the_one_that_was_seen():
    steps = """press('Change order'); out.push(button(t, 'Save order')[0].props.disabled); press('\\u2193'); press('Save order'); await again(); out.push(sent(1));"""
    off, sent = page([[200, a_list()], [200, a_list(entries=[entry("b", 1), entry("a", 2)])]], steps)
    assert off is True and sent == ["PUT", "/api/valid-value-editor/lists/l1/order", {"seen": ["a", "b"], "wanted": ["b", "a"]}]


def test_an_answer_for_a_list_no_longer_shown_is_dropped():
    steps = "P = { guid: 'l2' }; draw(W, P); await later(); await later(); t = draw(W, P); out = text(t).join(' ');"
    late = START.replace("draw(W, P); await later(); var t = draw(W, P);", "var t = draw(W, P);", 1)
    words = page([[200, a_list(entries=[entry("old", 1)])], [200, a_list(entries=[entry("new", 1)])]], steps, late)
    assert "NEW" in words and "OLD" not in words


def test_the_values_of_a_property_use_the_same_form_with_a_fixed_value():
    start = START.replace("guid: 'l1',", "property: 'shade', onRead: function(l) { order = l.map(function(e) { return e.guid; }); },").replace("var W =", "var order, W =")
    whole = {**a_list(entries=[entry("a", 1, forType="Paint"), entry("b", 2, forType="")]), "property": "shade"}
    whole["list"]["canEdit"] = False
    steps = """out = [asked[0][1], order, button(t, 'Edit list').length, text(t).join(' ')]; press('Edit');
out.push(find(t, function(n) { return n.type === 'label'; }).map(function(l) { return l.kids[0]; }),
  find(t, function(n) { return n.type === 'input' && n.props.type === 'text'; })[0].props.disabled); press('Cancel');
press('Add value'); type('Value', 'c'); type('For type', 'Paint'); press('Add value'); await again(); out.push(sent(1));"""
    path, order, edit_list, words, labels, fixed, sent = page([[200, whole], [200, whole]], steps, start)
    assert path == "/api/valid-value-editor/properties/shade" and order == ["a", "b"] and edit_list == 0
    assert "Paint" in words and "Every type" in words and "Scope" not in labels and "Value" in labels and fixed is True
    assert sent == ["POST", "/api/valid-value-editor/lists/l1/entries", {"preferredValue": "c", "forType": "Paint"}]


@pytest.mark.parametrize("number, words", [(1, "at the end of the list"), (None, "in order of name")])
def test_the_form_says_where_a_new_entry_goes(number, words):
    assert words in page([[200, a_list(entries=[entry("a", number)])]], "press('Add entry'); out = text(t).join(' ');")


def test_the_note_of_the_server_is_shown():
    assert "Not here yet." in page([[200, {**a_list(), "note": "Not here yet."}]], COUNT)[4]


NEW_LIST = "CredContext.value = null;\nvar made = [], W = ReferenceDataNewList, P = { onCreated: function(g) { made.push(g); } };\n"


def test_why_a_list_cant_be_changed_is_said_where_add_entry_would_be():
    where = """var row = find(t, function(n) { return n.kids && n.kids.some(function(k) { return k && k.kids && /^Entries|^Values/.test(k.kids[0]); }); })[0];
out = [text(row).join(' '), text(t).join(' ').split('Not here, because.').length - 1, button(t, 'Add entry').length];"""
    noted = {**a_list(False, "From a content pack: Coco"), "note": "Not here, because."}
    row, times, add = page([[200, noted]], where)
    assert "Not here, because." in row and times == 1 and add == 0
    row, times, _ = page([[200, noted]], where, START.replace("guid: 'l1',", "property: 'shade',"))
    assert "Not here, because." not in row and times == 1                   # a property's note stays under the row


def test_the_new_list_button_is_only_for_those_who_can_and_refresh_is_for_everyone():
    look = NEW_LIST.replace("P = {", "P = { children: React.createElement('button', {}, 'Refresh'),") + """draw(W, P); await later(); var t = draw(W, P);
out = find(t, function(n) { return n.type === 'button'; }).map(function(b) { return [b.kids[0], b.props.className || '']; });"""
    assert page([[200, {"signedIn": True, "canCreate": True}]], look, "") == [["+ New list", "btn-sm"], ["Refresh", ""]]
    assert page([[200, {"signedIn": False, "canCreate": False}]], look, "") == [["Refresh", ""]]
    assert page([[500, {}]], look, "") == [["Refresh", ""]]


def test_the_new_list_form_is_as_wide_as_the_column_and_refresh_stays():
    look = NEW_LIST.replace("P = {", "P = { children: React.createElement('button', {}, 'Refresh'),") + """draw(W, P); await later(); var t = draw(W, P);
button(t, '+ New list')[0].props.onClick(); t = draw(W, P); var form = find(t, function(n) { return n.props.role === 'group'; })[0];
out = [form.props.style.flex, t.kids.indexOf(form) > 0, button(t, 'Refresh').length, button(form, 'Create list').length, button(form, 'Refresh').length];"""
    assert page([[200, {"signedIn": True, "canCreate": True}]], look, "") == ["1 0 100%", True, 1, 1, 0]
