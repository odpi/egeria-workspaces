# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""install-secrets.py --keep-accounts adds the template's new accounts to a user directory and leaves the rest of it alone.
The directories here are made up, and written in the ways the template's author, the Portal and Egeria write them. The last
test uses the shipped one; it says only whether things match, never what is in it."""
import copy
import importlib.util
import random
import subprocess
import sys
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "compose-configs/shared-infra/install-secrets.py"
spec = importlib.util.spec_from_file_location("install_secrets", SCRIPT)
inst = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inst)



@pytest.fixture(params=["PyYAML", "no PyYAML"], autouse=True)
def with_and_without_pyyaml(request, monkeypatch):
    """The script's second check needs PyYAML, which isn't on every machine: everything has to hold without it too."""
    if request.param == "no PyYAML":
        monkeypatch.setitem(sys.modules, "yaml", None)


TEMPLATE = """# SPDX-License-Identifier: Apache-2.0
secretsCollections:
  people:
    refreshTimeInterval: 10
    users:
      # The first one
      ann:
        userName: Ann One
        securityRoles: []
        secrets:
          clearPassword: shipped-ann
      bob:
        userName: "Bob: Two"
        secrets:
          clearPassword: shipped-bob

      cyd:
        userName: Cyd Three        # new
        otherProperties:
          note: >-
            two
            lines
        secrets:
          clearPassword: 'shipped #cyd'
    namedLists:
      admins:
        listTypeName: SecurityGroup
        userMembers:
          - ann
          - cyd
      "readers::all":
        listMembers: [admins]
        userMembers: [ann, bob, cyd]
      empty:
        userMembers: []
      newgroup:
        userMembers:
          - bob
    accessControls:
      zone-a:
        read: [admins]
"""


def without(data, *users, lists=(), sections=()):
    data = copy.deepcopy(data)
    people = data["secretsCollections"]["people"]
    for user in users:
        del people["users"][user]
        for entry in people["namedLists"].values():
            if user in (entry.get("userMembers") or []):
                entry["userMembers"].remove(user)
    for name in lists:
        del people["namedLists"][name]
    for name in sections:
        del people[name]
    return data


def by_hand(data):
    """The layout of TEMPLATE: indented lists."""
    class Dumper(yaml.SafeDumper):
        def increase_indent(self, flow=False, indentless=False):
            return super().increase_indent(flow, False)
    return "# by hand\n" + yaml.dump(data, Dumper=Dumper, sort_keys=False)


STYLES = {
    "by hand": by_hand,
    "the Portal": lambda d: yaml.dump(d, default_flow_style=False, allow_unicode=True, sort_keys=False),
    "Egeria": lambda d: "---\n" + yaml.dump(d, default_style=None, sort_keys=False).replace("'", '"'),
    "quoted": lambda d: "---\n" + yaml.dump(d, default_style='"', sort_keys=False, width=10000),
    "four spaces": lambda d: yaml.dump(d, indent=4, sort_keys=False),
    "lists on one line": lambda d: yaml.dump(d, default_flow_style=None, sort_keys=False, width=10000),
    "no last line end": lambda d: yaml.dump(d, sort_keys=False).rstrip("\n"),
    "Windows line ends": lambda d: yaml.dump(d, sort_keys=False).replace("\n", "\r\n"),
}


def changed(data):
    """What people do to it: a new password, a role, and an account of their own."""
    people = data["secretsCollections"]["people"]
    people["users"]["ann"]["secrets"]["clearPassword"] = "chosen by ann"
    people["users"]["ann"]["securityRoles"] = ["mine"]
    people["users"]["zoe"] = {"userName": "Zoë", "secrets": {"clearPassword": "zoes"}}
    people["namedLists"]["empty"]["userMembers"].append("zoe")
    return data


@pytest.mark.parametrize("style", STYLES)
def test_new_accounts_arrive_with_their_lists_and_the_rest_stays(style):
    shipped = yaml.safe_load(TEMPLATE)
    mine = changed(without(shipped, "cyd", lists=["newgroup"], sections=["accessControls"]))
    before = STYLES[style](mine)
    assert yaml.safe_load(before) == mine
    text, added = inst.add_accounts(before, TEMPLATE)
    people, was = yaml.safe_load(text)["secretsCollections"]["people"], mine["secretsCollections"]["people"]
    want = shipped["secretsCollections"]["people"]
    assert added == ["cyd"]
    assert {**people["users"]} == {**was["users"], "cyd": want["users"]["cyd"]}
    assert people["namedLists"]["admins"]["userMembers"] == ["ann", "cyd"]
    assert people["namedLists"]["readers::all"]["userMembers"] == ["ann", "bob", "cyd"]
    assert people["namedLists"]["empty"]["userMembers"] == ["zoe"]
    assert people["namedLists"]["newgroup"] == want["namedLists"]["newgroup"]
    assert people["accessControls"] == want["accessControls"]
    assert inst.add_accounts(text, TEMPLATE) == (text, [])                     # a second run changes nothing


@pytest.mark.parametrize("style", STYLES)
def test_a_directory_with_nothing_missing_is_not_touched(style):
    text = STYLES[style](changed(yaml.safe_load(TEMPLATE)))
    assert inst.add_accounts(text, TEMPLATE) == (text, [])


@pytest.mark.parametrize("style", STYLES)
def test_an_account_taken_out_of_a_list_is_not_put_back(style):
    mine = yaml.safe_load(TEMPLATE)
    mine["secretsCollections"]["people"]["namedLists"]["admins"]["userMembers"].remove("ann")
    text = STYLES[style](mine)
    assert inst.add_accounts(text, TEMPLATE) == (text, [])


@pytest.mark.parametrize("style", STYLES)
def test_any_mix_of_missing_accounts_and_lists_comes_out_right(style):
    rng = random.Random(7)
    users = [f"user{n}" for n in range(9)] + ["yes", "a-b.c"]
    for _ in range(40):
        lists = {f"list{n}": {"description": "d", "userMembers": rng.sample(users, rng.randint(0, len(users)))} for n in range(5)}
        shipped = {"secretsCollections": {"people": {"users": {u: {"secrets": {"clearPassword": f"p {u}"}} for u in users},
                                                     "namedLists": lists}, "other": {"secrets": {"token": "t"}}}}
        gone = rng.sample(users, rng.randint(1, len(users)))
        mine = without(shipped, *gone, lists=rng.sample(list(lists), rng.randint(0, 5)))
        text, added = inst.add_accounts(STYLES[style](mine), by_hand(shipped))
        got = yaml.safe_load(text)
        assert sorted(added) == sorted(gone)
        for data in (got, shipped):
            for entry in data["secretsCollections"]["people"]["namedLists"].values():
                entry["userMembers"] = sorted(entry["userMembers"])
        assert got == shipped


@pytest.mark.parametrize("members", ["", " null", " []", "\n          - bob"])
def test_a_list_without_members_gets_them(members):
    before = TEMPLATE.replace("userMembers: [ann, bob, cyd]", f"userMembers:{members}").replace("          - cyd\n", "")
    start = before.index("      cyd:\n")
    before = before[:start] + before[before.index("    namedLists:"):]
    people = yaml.safe_load(inst.add_accounts(before, TEMPLATE)[0])["secretsCollections"]["people"]
    assert people["namedLists"]["readers::all"]["userMembers"] == (["bob"] if "bob" in members else []) + ["cyd"]


def folders(tmp_path, runtime):
    src, dst = tmp_path / "src", tmp_path / "dst"
    src.mkdir()
    dst.mkdir()
    (src / "directory.omsecrets").write_text(TEMPLATE)
    (src / "integration.omsecrets").write_text("secretsCollections:\n  db:\n    secrets:\n      clearPassword: __PROVISIONER_PASSWORD__\n")
    (dst / "integration.omsecrets").write_text("old")
    if runtime is not None:
        (dst / "directory.omsecrets").write_text(runtime)
    return src, dst


def run(src, dst):
    done = subprocess.run([sys.executable, str(SCRIPT), str(src), str(dst), "--keep-accounts"], capture_output=True, text=True,
                          env={"PATH": "/usr/bin:/bin", "PROVISIONER_PASSWORD": "abc123"}, timeout=30)
    assert done.returncode == 0, done.stderr
    return done


def test_the_command_keeps_the_directory_and_writes_the_other_files(tmp_path):
    mine = changed(without(yaml.safe_load(TEMPLATE), "cyd"))
    src, dst = folders(tmp_path, STYLES["the Portal"](mine))
    file = dst / "directory.omsecrets"
    file.chmod(0o640)
    (dst / ".directory.omsecrets.new").write_text("left by a start that was stopped")
    done = run(src, dst)
    users = yaml.safe_load(file.read_text())["secretsCollections"]["people"]["users"]
    assert users["ann"]["secrets"]["clearPassword"] == "chosen by ann" and set(users) == {"ann", "bob", "cyd", "zoe"}
    assert file.stat().st_mode & 0o777 == 0o640
    assert sorted(p.name for p in dst.iterdir()) == ["directory.omsecrets", "integration.omsecrets"]
    assert "clearPassword: abc123" in (dst / "integration.omsecrets").read_text()
    assert "added 1 new account(s): cyd" in done.stdout
    assert not any(word in done.stdout + done.stderr for word in ("shipped", "chosen", "zoes", "abc123"))
    changed_at = file.stat().st_mtime_ns
    assert run(src, dst).stdout == ""
    assert file.stat().st_mtime_ns == changed_at                               # nothing new: not even written


@pytest.mark.parametrize("runtime", [None, "", "\n"])
def test_a_missing_or_empty_directory_is_installed_in_full(runtime, tmp_path):
    src, dst = folders(tmp_path, runtime)
    run(src, dst)
    assert (dst / "directory.omsecrets").read_text() == TEMPLATE


@pytest.mark.parametrize("runtime", ["not yaml at all", "{secretsCollections: {people: {users: {ann: {}}}}}", "secretsCollections:\n  elsewhere:\n    users: {}\n",
                                     "secretsCollections:\n  people:\n    users: {ann: {secrets: {clearPassword: secret-word}}}\n"])
def test_a_directory_it_cannot_read_is_kept_and_that_is_said(runtime, tmp_path):
    src, dst = folders(tmp_path, runtime)
    done = run(src, dst)
    assert (dst / "directory.omsecrets").read_text() == runtime
    assert "is kept as it is, but new accounts could not be added" in done.stderr
    assert "secret-word" not in done.stdout + done.stderr


def test_a_file_that_is_not_utf8_is_kept_and_that_is_said(tmp_path):
    src, dst = folders(tmp_path, None)
    (dst / "directory.omsecrets").write_bytes(b"secretsCollections:\n  people:\n    users:\n      zo\xeb: {}\n")
    done = run(src, dst)
    assert (dst / "directory.omsecrets").read_bytes().endswith(b"zo\xeb: {}\n") and "because of its encoding" in done.stderr


def test_a_first_install_does_not_depend_on_the_layout(tmp_path):
    src, dst = folders(tmp_path, None)
    odd = "secretsCollections:\n  people:\n    users: &all\n      ann: {}\n"
    (src / "directory.omsecrets").write_text(odd)
    done = run(src, dst)
    assert done.returncode == 0 and (dst / "directory.omsecrets").read_text() == odd


@pytest.mark.parametrize("ends", ["\n", "\r\n"])
@pytest.mark.parametrize("readable", [True, False])
def test_a_changed_service_password_still_arrives(readable, ends, tmp_path):
    src, dst = folders(tmp_path, None)
    file = "secretsCollections:\n  Service:\n    clearPassword: %s\n  p:\n    users:\n      ann:\n        clearPassword: %s\n"
    (src / "directory.omsecrets").write_text(file % ("__PROVISIONER_PASSWORD__", "S") + "      new: {}\n")
    mine = file % ("old", "mine" if readable else "&a mine")
    (dst / "directory.omsecrets").write_bytes(mine.replace("\n", ends).encode())
    assert inst.install(src, dst, {"PROVISIONER_PASSWORD": "rotated"}, keep_accounts=True) == []
    made = (mine.replace("old", "rotated") + ("      new: {}\n" if readable else "")).replace("\n", ends)
    assert (dst / "directory.omsecrets").read_bytes() == made.encode()


def test_windows_line_ends_stay(tmp_path):
    src, dst = folders(tmp_path, None)
    (dst / "directory.omsecrets").write_bytes(STYLES["Windows line ends"](without(yaml.safe_load(TEMPLATE), "cyd")).encode())
    run(src, dst)
    made = (dst / "directory.omsecrets").read_bytes()
    assert b"cyd:" in made and made.count(b"\n") == made.count(b"\r\n")


@pytest.mark.parametrize("stop_at", ["fsync", "chmod", "stat", "replace"])
@pytest.mark.parametrize("there", [True, False])
def test_a_stop_at_any_step_leaves_the_old_file(stop_at, there, tmp_path, monkeypatch):
    before = STYLES["the Portal"](changed(without(yaml.safe_load(TEMPLATE), "cyd")))
    src, dst = folders(tmp_path, before if there else None)
    file = dst / "directory.omsecrets"
    read = file.stat() if there else None
    text = inst.add_accounts(before, TEMPLATE)[0]

    class Stopped(BaseException):
        pass

    def stop(*args, **kwargs):
        raise Stopped
    if stop_at == "stat" and not there:
        pytest.skip("nothing to look at")
    with monkeypatch.context() as m, pytest.raises(Stopped):
        m.setattr(inst.os, stop_at, stop)
        inst.swap_in(file, text, read)
    assert (file.read_text() if file.exists() else None) == (before if there else None)
    inst.swap_in(file, text, read)
    assert file.read_text() == text


def test_a_change_made_meanwhile_is_not_lost(tmp_path):
    src, dst = folders(tmp_path, "old")
    file = dst / "directory.omsecrets"
    read = file.stat()
    file.write_text("changed by Egeria")
    with pytest.raises(inst.CannotAdd):
        inst.swap_in(file, "new", read)
    assert file.read_text() == "changed by Egeria" and not (dst / ".directory.omsecrets.new").exists()


HEAD = "secretsCollections:\n  p:\n    users:\n      ann:\n        secrets:\n          clearPassword: "
TAIL = "\n    namedLists:\n      g:\n        userMembers: []\n"
SHIPPED = by_hand({"secretsCollections": {"p": {
    "users": {u: {"secrets": {"clearPassword": "S"}} for u in ("ann", "new", "zoë")}, "namedLists": {"g": {"userMembers": ["ann", "new", "zoë"]}}}}}).replace('"zo\\xEB"', "zoë")
LAYOUTS = {
    "a block, its last line with #": "|-\n            one\n            # two",
    "a block with empty lines at its end": "|+\n            one\n\n",
    "a folded block that looks like names": ">\n            users:\n            - ann\n            # x: y",
    "quotes over lines, the last with #": "'aaa\n            # bbb'",
    "double quotes with an escaped quote": '"a \\" b\n            # bbb"',
    "a doubled quote": "'it''s\n            # bbb'",
    "on the next line": "\n            'aaa\n            # bbb'",
    "braces": "{a: 'x }',\n            # a comment\n            b: 1}",
    "unquoted over lines": "one\n            two",
    "a comment after it": "x\n      # a note",
    "a deeper comment after it": "x\n            # a note",
    "an escaped name": 'x\n      "zo\\xEB":\n        secrets:\n          clearPassword: mine',
    "an anchor": "&a x",
    "a name over lines": "x\n      ? 'a: \"\n\n        b'\n      :\n        secrets: {}",
    "as PyYAML writes a long one": yaml.dump({"k": "x" * 60 + " # " + "y" * 20})[3:].replace("\n", "\n          ").rstrip(),
}


@pytest.mark.parametrize("layout", LAYOUTS)
def test_a_value_in_any_layout_is_kept_or_the_file_is_left(layout):
    text = HEAD + LAYOUTS[layout] + TAIL
    was = yaml.safe_load(text)["secretsCollections"]["p"]["users"]
    left = layout in ("an escaped name", "an anchor", "a name over lines", "a deeper comment after it")
    try:
        made, added = inst.add_accounts(text, SHIPPED)
    except inst.CannotAdd:
        assert left
        return
    now = yaml.safe_load(made)["secretsCollections"]["p"]["users"]
    assert not left and {u: now[u] for u in was} == was and added == ["new", "zoë"] and set(now) == {"ann", "new", "zoë"}


@pytest.mark.parametrize("style", STYLES)
def test_odd_passwords_stay_as_they_are(style):
    """Whatever is in them and however they are written, nobody's password changes."""
    rng = random.Random(11)
    pieces = [" # ", "#", "'", '"', "\\", ": ", "- ", "\n", "\n\n", "x" * 30, "é", "[", "]", "{", "|", ">", "&", "*", "%", " ", "users:", "a"]
    left = 0
    for _ in range(250):
        users = {f"u{n}": {"secrets": {"clearPassword": "".join(rng.choices(pieces, k=rng.randint(1, 9)))}} for n in range(4)}
        mine = {"secretsCollections": {"p": {"users": users, "namedLists": {"g": {"userMembers": ["u0"]}}}}}
        text = STYLES[style](mine)
        try:
            if yaml.safe_load(text) != mine:
                continue
        except yaml.YAMLError:                                                 # the style made something else of it
            continue
        try:
            made, _ = inst.add_accounts(text, SHIPPED)
        except inst.CannotAdd:
            left += 1
            continue
        now = yaml.safe_load(made)["secretsCollections"]["p"]
        assert {u: now["users"][u] for u in users} == users
        assert set(now["users"]) == {*users, "ann", "new", "zoë"} and now["namedLists"]["g"]["userMembers"] == ["u0", "ann", "new", "zoë"]
    assert left < 50


@pytest.mark.parametrize("script", ["quick-start-local", "quick-start-multi-host"])
def test_the_quickstart_scripts_use_it(script):
    line, = [l for l in (ROOT / script).read_text().splitlines() if l.startswith("python3 compose-configs/shared-infra/install-secrets.py")]
    assert line.endswith('compose-configs/egeria-quickstart/secrets "$RUNTIME_SECRETS_DIR" --keep-accounts')


@pytest.mark.parametrize("style", ["the Portal", "by hand"])
def test_the_shipped_directory_can_be_added_to(style):
    template = (ROOT / "compose-configs/egeria-quickstart/secrets/coco-user-directory.omsecrets").read_text()
    shipped = yaml.safe_load(template)
    (name, people), = [(n, c) for n, c in shipped["secretsCollections"].items() if "users" in c]
    for user in (list(people["users"])[0], list(people["users"])[-1]):
        mine = copy.deepcopy(shipped)
        directory = mine["secretsCollections"][name]
        del directory["users"][user]
        for entry in directory["namedLists"].values():
            if user in (entry.get("userMembers") or []):
                entry["userMembers"].remove(user)
        text, added = inst.add_accounts(STYLES[style](mine), template)
        got = yaml.safe_load(text)
        same = added == [user]
        for data in (got, shipped):
            for entry in data["secretsCollections"][name]["namedLists"].values():
                if entry.get("userMembers"):
                    entry["userMembers"] = sorted(entry["userMembers"])
        same = same and got == shipped
        assert same, "the shipped user directory was not added to correctly"
