#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""Copy the Egeria secrets files into runtime-volumes, filling in the passwords that do not live in git (TR-28).

    python3 compose-configs/shared-infra/install-secrets.py [--keep-existing | --keep-accounts] <template secrets dir> <runtime secrets dir>

Each ``*.omsecrets`` file in the template directory is written to the runtime directory with every
``__NAME__`` placeholder in PLACEHOLDERS replaced by NAME's value from compose-configs/shared-infra/.env (written by
gen-env.sh) or, when set, from the environment.

- Each file is rewritten IN PLACE (truncate + write, the same inode), except with ``--keep-accounts`` below: egeria-main
  bind-mounts the runtime directory, and a running platform must never see a file missing, or the placeholder.
- A value is never printed.  If a value is missing, the placeholder is left as it is and a warning names the
  variable: the secret then fails to sign in, visibly, rather than with an old password.
- Files in the runtime directory that are not in the template directory are left alone; the callers prune them.
- ``--keep-existing`` (freshstart, whose runtime secrets are edited in place, e.g. by the user directory): a runtime
  file that already exists keeps its content, except that each secret whose template value is a placeholder gets the
  filled-in value.  So a rotated password still reaches an existing install.  A missing file is installed in full.
- ``--keep-accounts`` (quickstart): a user directory (a file with a collection that has ``users``) that already exists
  keeps everything in it, and gets what the template has and it hasn't: accounts, with their places in the lists that
  are there, and lists.  The result is read back first, then swapped in as a whole, so a stop halfway leaves the old
  file.  That needs the folder to be what is mounted, not the file, as quickstart does and freshstart doesn't.  A file
  that can't be added to safely is left as it is, with a warning.  The other files are written in full.  To have the
  shipped user directory again, remove the runtime file.
"""
from __future__ import annotations

import os
import re
import stat
import sys
from pathlib import Path

PLACEHOLDERS = ("PROVISIONER_PASSWORD",)
SHARED_INFRA_ENV = Path(__file__).resolve().parent / ".env"


def read_env_file(path: Path) -> dict[str, str]:
    """KEY=VALUE lines, with gen-env.sh's single or double quoting removed. Never sourced, so nothing runs."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(errors="replace").splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, _, val = line.partition("=")
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "'\"":
            val = val[1:-1]
        values[key.strip()] = val
    return values


def placeholder_values(env_file: Path = SHARED_INFRA_ENV, environ=os.environ) -> dict[str, str]:
    from_file = read_env_file(env_file)
    return {name: environ.get(name) or from_file.get(name, "") for name in PLACEHOLDERS}


def render(text: str, values: dict[str, str]) -> tuple[str, list[str]]:
    """The text with each placeholder filled in, and the names of the ones left unfilled."""
    missing = []
    for name, value in values.items():
        token = f"__{name}__"
        if token not in text:
            continue
        if value:
            text = text.replace(token, value)
        else:
            missing.append(name)
    return text, missing


def write_in_place(path: Path, text: str) -> None:
    """Truncate and rewrite the same inode, so a bind mount of the directory keeps seeing this file."""
    mode = "r+" if path.exists() else "w"
    with open(path, mode) as f:
        f.seek(0)
        f.write(text)
        f.truncate()


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _is_header(line: str) -> bool:
    """A secrets collection's name line: `  Name:` at indent 2, nothing after the colon."""
    return _indent(line) == 2 and line.rstrip().endswith(":") and not line.lstrip().startswith("#")


def placeholder_lines(template: str, names) -> list[tuple[str, str, str]]:
    """(collection header, key, template line) for each template line that holds a placeholder."""
    out, header = [], None
    for line in template.splitlines():
        if _is_header(line):
            header = line.strip()
        if header and not line.lstrip().startswith("#") and any(f"__{n}__" in line for n in names):
            out.append((header, line.strip().split(":", 1)[0], line))
    return out


def refresh_existing(runtime: str, template: str, values: dict[str, str]) -> tuple[str, list[str]]:
    """The runtime text with only the placeholder-valued secrets replaced by their filled-in template lines."""
    lines = runtime.splitlines(keepends=True)
    problems = []
    for header, key, tline in placeholder_lines(template, values):
        filled, unfilled = render(tline, values)
        if unfilled:
            problems.extend(unfilled)
            continue
        start = next((i for i, l in enumerate(lines) if _is_header(l) and l.strip() == header), None)
        done = False
        if start is not None:
            for i in range(start + 1, len(lines)):
                l = lines[i]
                if l.strip() and not l.lstrip().startswith("#") and _indent(l) <= 2:
                    break
                if _indent(l) > 2 and l.strip().split(":", 1)[0] == key and not l.lstrip().startswith("#"):
                    lines[i] = " " * _indent(l) + filled.strip() + ("\n" if l.endswith("\n") else "")
                    done = True
                    break
        if not done:
            problems.append(f"{header.rstrip(':')} {key} (not found in the runtime file)")
    return "".join(lines), problems


# ── Adding to a user directory ──
# The file is YAML, edited here line by line: PyYAML isn't on every machine, and writing the file anew would lose its
# layout. The runtime copy may be indented and quoted in another way than the template: Egeria and the Portal write it too.

_KEY = re.compile(r"""^(\s*)("(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|[^\s"'#\[\]{},&*!|>%@`-](?:[^:#]|:(?=\S)|(?<=\S)\#)*?)\s*:(?:\s+(.*))?$""")


class CannotAdd(Exception):
    """The file isn't laid out in a way that can be added to."""


def _plain(name: str) -> str:
    name = name.strip()
    if name[:1] not in ("'", '"'):
        return name
    if len(name) < 2 or name[0] != name[-1]:
        raise CannotAdd("a name with quotes that don't match")
    if name[0] == '"' and re.search(r"\\[^\"\\]", re.sub(r"\\[\"\\]", "", name[1:-1])):
        raise CannotAdd("a name written with an escape")
    return name[1:-1].replace("''", "'") if name[0] == "'" else re.sub(r"\\(.)", r"\1", name[1:-1])


def _lines(text: str) -> list[str]:
    return re.findall(r"[^\n]*\n|[^\n]+", text)


def _ignored(line: str) -> bool:
    return not line.strip() or line.lstrip().startswith("#") or line.rstrip() in ("---", "...")


def _without_comment(value: str) -> str:
    return re.sub(r"(^|\s)#.*$", "", value or "").strip()


def _value_end(lines: list[str], at: int, end: int, awaited: bool) -> tuple[int, bool]:
    """(the line after the value that starts on lines[at], whether its key has no value yet). A value can go on over more
    lines, and one of those can look like a comment or like a name. `awaited`: the line before was a key without a value."""
    text = lines[at].rstrip("\n")
    column = _indent(text)
    parent, started = column, False
    while m := re.match(r"-(?:\s+|$)", text[column:]):
        parent, started, column = column, True, column + m.end()
    if m := _KEY.match(" " * column + text[column:]):
        parent, started = column, True
        column = m.start(3) if m[3] else len(text)
    elif awaited and not started:
        parent, started = column - 1, True
    if started and (m := re.match(r"!![a-z]+\s+(?=\S)", text[column:])):       # `!!int "7"`
        column += m.end()
    value = text[column:]
    if not started:
        return at + 1, False                                                # an unquoted value that goes on
    if not _without_comment(value):
        return at + 1, True
    if value[0] in "&*!":
        raise CannotAdd("an anchor, an alias or a tag")
    if value[0] in "|>":
        last = at + 1
        while last < end and (not lines[last].strip() or _indent(lines[last]) > parent):
            last += 1
        return last, False
    if value[0] not in "'\"[{":
        return at + 1, False
    quote, depth, i = "", 0, column
    while at < end:
        text = lines[at].rstrip("\n")
        while i < len(text):
            c = text[i]
            if quote:
                if c == "\\" and quote == '"':
                    i += 1
                elif c == quote and quote == "'" and text[i + 1:i + 2] == "'":
                    i += 1
                elif c == quote:
                    quote = ""
            elif c in "'\"" and (not depth or not text[:i].rstrip() or text[:i].rstrip()[-1] in "[{,:"):
                quote = c
            elif c in "[{":
                depth += 1
            elif c in "]}":
                depth -= 1
            elif c == "#" and (i == 0 or text[i - 1].isspace()):
                break
            i += 1
            if not quote and depth <= 0:
                if _without_comment(text[i:]):
                    raise CannotAdd("something after the end of a value")
                return at + 1, False
        at, i = at + 1, 0
    raise CannotAdd("a value that doesn't end")


def _entries(lines: list[str], start: int, end: int) -> dict[str, tuple[int, int]]:
    """{key: (its line, the line after its last one)} for the mapping that fills lines[start:end]."""
    found: dict[str, tuple[int, int]] = {}
    indent = name = first = last = None
    i, awaited = start, False
    while i < end:
        if _ignored(lines[i]):
            if lines[i].startswith(("---", "...")) and last:
                raise CannotAdd("a second document in it")
            i += 1
            continue
        if "\t" in lines[i][:_indent(lines[i])]:
            raise CannotAdd("tabs in its indentation")
        if indent is None:
            indent = _indent(lines[i])
        if _indent(lines[i]) < indent:
            raise CannotAdd("its indentation")
        if _indent(lines[i]) == indent and not re.match(r"\s*-(\s|$)", lines[i]):
            m = _KEY.match(lines[i].rstrip("\r\n"))
            if not m:
                raise CannotAdd("a line that isn't a name and a value")
            if name is not None:
                found[name] = (first, last)
            name, first = _plain(m[2]), i
            if name in found:
                raise CannotAdd("a name that is there twice")
        elif name is None:
            raise CannotAdd("a list where names were expected")
        if re.match(r"\s*(- +)*\?(\s|$)", lines[i]):
            raise CannotAdd("a name written over more than one line")
        last, awaited = _value_end(lines, i, end, awaited)
        i = last
    if name is not None:
        found[name] = (first, last)
    return found


def _inside(lines: list[str], span: tuple[int, int]) -> dict[str, tuple[int, int]]:
    """The entries of the mapping that belongs to the key at span[0]; none when it is empty."""
    value = _without_comment(_KEY.match(lines[span[0]].rstrip("\r\n"))[3])
    if value not in ("", "{}", "null", "~"):
        raise CannotAdd("names and values on one line")
    return _entries(lines, span[0] + 1, span[1])


def _not_in_a_value(lines: list[str], at: int, indent: int) -> None:
    """A second look at the place for a new line: a comment deeper than it is may be the rest of a value."""
    following = next((l for l in lines[at:] if l.strip()), "")
    if following.lstrip().startswith("#") and _indent(following) > indent:
        raise CannotAdd("a line that may be a comment or part of a value")


def _add_entry(lines: list[str], parent: tuple[int, int], block: list[str]) -> None:
    """Put the template's lines for one key at the end of the runtime mapping whose key is at parent[0]."""
    there = _inside(lines, parent)
    head = lines[parent[0]].rstrip("\r\n")
    indent = _indent(lines[next(iter(there.values()))[0]]) if there else _indent(head) + 2
    if not there and _without_comment(_KEY.match(head)[3]):                 # `users: {}`
        lines[parent[0]] = head[:_KEY.match(head).start(3)].rstrip() + "\n"
    if not lines[parent[1] - 1].endswith("\n"):
        lines[parent[1] - 1] += "\n"
    _not_in_a_value(lines, parent[1], indent)
    shift = indent - _indent(block[0])
    lines[parent[1]:parent[1]] = [(" " * (_indent(l) + shift) + l.rstrip("\n").lstrip() if l.strip() else "") + "\n" for l in block]


def _members(lines: list[str], span: tuple[int, int]) -> list[str]:
    """The names in the list that belongs to the key at span[0], written as `- name` lines or as [name, name]."""
    body = [_without_comment(_KEY.match(lines[span[0]].rstrip("\r\n"))[3])]
    body += [_without_comment(l) for l in lines[span[0] + 1:span[1]] if not _ignored(l)]
    text = " ".join(body).strip()
    if text.startswith("["):
        if not text.endswith("]"):
            raise CannotAdd("a list that doesn't end")
        names = [_plain(n) for n in text[1:-1].split(",") if n.strip()]
        if any(re.search(r"""[\[\]{}&*!|>"']|:\s""", n) for n in names):
            raise CannotAdd("a list of members that isn't a plain list")
        return names
    if body[0] not in ("", "null", "~") or any(not re.match(r"-\s+[^\s\[\]{}&*!|>-]", l) or re.search(r":(\s|$)", l) for l in body[1:]):
        raise CannotAdd("a list of members that isn't a plain list")
    return [_plain(l[1:]) for l in body[1:]]


def _add_member(lines: list[str], span: tuple[int, int], name: str) -> None:
    name = name if re.fullmatch(r"[A-Za-z_][\w.-]*", name) and name.lower() not in ("null", "true", "false", "yes", "no", "on", "off", "y", "n") \
        else '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'
    head = lines[span[0]].rstrip("\r\n")
    value = _KEY.match(head)[3] or ""
    items = [l for l in lines[span[0] + 1:span[1]] if not _ignored(l)]
    if _without_comment(value).startswith("[") or (items and items[0].lstrip().startswith("[")):
        at = next(i for i in range(span[1] - 1, span[0] - 1, -1) if "]" in re.sub(r"(^|\s)#.*$", "", lines[i]))
        code = re.match(r"(.*\])", re.sub(r"(\s)#.*$", "", lines[at].rstrip("\r\n")))[1]
        rest = lines[at][len(code):]
        lines[at] = code[:-1].rstrip() + (", " if _members(lines, span) else "") + name + "]" + rest
        return
    if not items and value:                                                 # `userMembers: null`
        lines[span[0]] = head[:_KEY.match(head).start(3)].rstrip() + "\n"
    if not lines[span[1] - 1].endswith("\n"):
        lines[span[1] - 1] += "\n"
    indent = _indent(items[0]) if items else _indent(head) + 2
    _not_in_a_value(lines, span[1], indent)
    lines.insert(span[1], " " * indent + "- " + name + "\n")


def _directories(text: str) -> tuple[list[str], dict[str, tuple[int, int]]]:
    """The file's lines, and the secrets collections in it that have `users`."""
    lines = _lines(text)
    top = _entries(lines, 0, len(lines))
    collections = _inside(lines, top["secretsCollections"]) if "secretsCollections" in top else {}
    return lines, {name: span for name, span in collections.items()
                   if any(re.match(r"\s*[\"']?users[\"']?\s*:", l) for l in lines[span[0] + 1:span[1]]) and "users" in _inside(lines, span)}


def _check_kept(before: str, after: str, template: str) -> None:
    """Raise CannotAdd unless everything that was in the directory is still there as it was, and the rest is the template's."""
    (old, were), (new, are), (source, shipped) = _directories(before), _directories(after), _directories(template)
    wrong = CannotAdd("what reading the result back showed")

    def text(lines: list[str], span: tuple[int, int]) -> str:
        return "".join(lines[span[0]:span[1]]).rstrip("\n")

    tops = _inside(old, _entries(old, 0, len(old))["secretsCollections"]), _inside(new, _entries(new, 0, len(new))["secretsCollections"])
    if list(tops[0]) != list(tops[1]) or list(were) != list(are):
        raise wrong
    for collection, span in tops[0].items():
        if collection not in shipped:
            if text(old, span) != text(new, tops[1][collection]):
                raise wrong
            continue
        sections, now = _inside(old, span), _inside(new, tops[1][collection])
        for section, at in sections.items():
            if section not in now:
                raise wrong
            if text(old, at) == text(new, now[section]):
                continue
            entries, entries_now = _inside(old, at), _inside(new, now[section])
            for name, entry in entries.items():
                if name not in entries_now:
                    raise wrong
                if text(old, entry) == text(new, entries_now[name]):
                    continue
                parts, parts_now = _inside(old, entry), _inside(new, entries_now[name])
                same = [k for k in parts if k != "userMembers"]
                members = _members(old, parts["userMembers"]) if "userMembers" in parts else []
                if section == "users" or "userMembers" not in parts_now or _members(new, parts_now["userMembers"])[:len(members)] != members \
                        or same != [k for k in parts_now if k != "userMembers"] or any(text(old, parts[k]) != text(new, parts_now[k]) for k in same):
                    raise wrong
    try:
        import yaml
    except ImportError:                                                     # not on every machine
        return

    def kept(was, now, key=None) -> bool:
        if was in (None, {}, []) and key is not None:
            return was == now or isinstance(now, (dict, list))
        if isinstance(was, dict):
            return isinstance(now, dict) and all(k in now and kept(v, now[k], k) for k, v in was.items())
        return now[:len(was)] == was if key == "userMembers" and isinstance(was, list) and isinstance(now, list) else was == now

    try:
        was, now, ships = (yaml.safe_load(t)["secretsCollections"] for t in (before, after, template))
        fine = kept(was, now)
        for collection in shipped:
            old_users, users = was[collection]["users"] or {}, now[collection]["users"] or {}
            fine = fine and all(v == old_users[u] if u in old_users else v == ships[collection]["users"][u] for u, v in users.items())
            fine = fine and set(ships[collection]["users"] or {}) <= set(users)
    except Exception:                                                       # its message could show what is in the file
        raise wrong from None
    if not fine:
        raise wrong


def add_accounts(runtime: str, template: str) -> tuple[str, list[str]]:
    """The runtime user directory with what only the template has added to it, and the names of the accounts added.
    Nothing that is in it is changed or removed. Raises CannotAdd if that can't be done, or can't be made sure of."""
    windows = "\r\n" in runtime
    unix = runtime.replace("\r\n", "\n")
    if re.search("[\r\x85\u2028\u2029]", unix) or (windows and unix.count("\n") != runtime.count("\r\n")):
        raise CannotAdd("its line ends")
    template = template.replace("\r\n", "\n")
    text, added = _add_accounts(unix, template)
    if text == unix:
        return runtime, added
    _check_kept(unix, text, template)
    return text.replace("\n", "\r\n") if windows else text, added


def _add_accounts(runtime: str, template: str) -> tuple[str, list[str]]:
    source, shipped = _directories(template)
    added: list[str] = []

    def span(*path: str) -> tuple[int, int] | None:
        at = _entries(lines, 0, len(lines)).get("secretsCollections")
        for name in path:
            at = _inside(lines, at).get(name) if at else None
        return at

    lines, present = _directories(runtime)
    for collection, where in shipped.items():
        if collection not in present:
            raise CannotAdd("no users where they were expected")
        sections = _inside(source, where)
        new = [u for u in _inside(source, sections["users"]) if u not in _inside(lines, span(collection, "users"))]
        for section, at in sections.items():
            if span(collection, section) is None:
                _add_entry(lines, span(collection), source[at[0]:at[1]])
                continue
            try:
                entries = _inside(source, at)
            except CannotAdd:                                               # one value, or a list: the runtime's stays
                continue
            there = set(_inside(lines, span(collection, section)))
            for name, entry in entries.items():
                if name not in there:
                    _add_entry(lines, span(collection, section), source[entry[0]:entry[1]])
                elif section != "users" and new:
                    try:
                        listed = _inside(source, entry).get("userMembers")
                    except CannotAdd:
                        continue
                    for user in [u for u in _members(source, listed) if u in new] if listed else []:
                        members = span(collection, section, name, "userMembers")
                        if members is None:
                            _add_entry(lines, span(collection, section, name), [source[listed[0]].split(":")[0] + ":\n"])
                            members = span(collection, section, name, "userMembers")
                        if user not in _members(lines, members):
                            _add_member(lines, members, user)
        added += new
    return "".join(lines), added


def swap_in(path: Path, text: str, read: os.stat_result | None) -> None:
    """Replace the file as a whole, with the owner and permissions it had. `read` is what the file was when it was read."""
    path = Path(os.path.realpath(path))
    new = path.with_name(f".{path.name}.new")
    new.unlink(missing_ok=True)                                             # from a start that was stopped
    try:
        with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if read is None:
            mask = os.umask(0o077)
            os.umask(mask)
            os.chmod(new, 0o666 & ~mask)
        else:
            mode, made = stat.S_IMODE(read.st_mode), os.stat(new)
            if (made.st_uid, made.st_gid) != (read.st_uid, read.st_gid):
                try:
                    os.chown(new, read.st_uid, read.st_gid)
                except OSError:
                    if made.st_uid != read.st_uid and mode & 0o006 != 0o006:
                        raise CannotAdd("its owner, which this user can't set on a new file") from None
            os.chmod(new, mode)
            now = os.stat(path)
            if (now.st_ino, now.st_size, now.st_mtime_ns) != (read.st_ino, read.st_size, read.st_mtime_ns):
                raise CannotAdd("a change that somebody made to it just now")
        os.replace(new, path)
    finally:
        new.unlink(missing_ok=True)


def _keep_accounts(dst: Path, template: str, values: dict[str, str]) -> list[str] | None:
    """Add to the user directory that is there, or install it. None if the template isn't a user directory."""
    if not re.search(r"""(?m)^\s+["']?users["']?\s*:""", template):
        return None
    filled, problems = render(template, values)
    read = os.stat(dst) if dst.exists() else None
    added: list[str] = []
    why = None
    try:
        current = dst.read_bytes().decode("utf-8") if read else ""
        text = filled
        if current.strip():
            windows = "\r\n" in current and not re.search(r"(?<!\r)\n", current)
            text, problems = refresh_existing(current.replace("\r\n", "\n") if windows else current, template, values)
            text = text.replace("\n", "\r\n") if windows else text
            try:
                text, added = add_accounts(text, filled)
            except CannotAdd as reason:                                     # a changed service password still arrives
                why = reason
        if text != current:
            swap_in(dst, text, read)
    except UnicodeDecodeError:
        why = "its encoding"
    except (CannotAdd, OSError) as reason:
        if read is None:                                                    # without it nobody can sign in: stop here
            raise
        why, added = reason.strerror if isinstance(reason, OSError) else reason, []
    if why:
        print(f"[install-secrets] WARNING: {dst.name} is kept as it is, but new accounts could not be added to it, because of "
              f"{why}. To have the shipped file instead, remove this one and run this again.", file=sys.stderr)
    if added:
        print(f"[install-secrets] {dst.name}: added {len(added)} new account(s): {', '.join(added)}")
    return sorted(set(problems))


def install(src_dir: Path, dst_dir: Path, values: dict[str, str], keep_existing: bool = False,
            keep_accounts: bool = False) -> list[str]:
    """Install every template file; return the placeholder names (or secrets) that could not be filled in."""
    dst_dir.mkdir(parents=True, exist_ok=True)
    missing: set[str] = set()
    for src in sorted(src_dir.glob("*.omsecrets")):
        dst = dst_dir / src.name
        template = src.read_text()
        if keep_existing and dst.exists():
            current = dst.read_text()
            text, unfilled = refresh_existing(current, template, values)
            missing.update(unfilled)
            if text != current:
                write_in_place(dst, text)
            continue
        kept = _keep_accounts(dst, template, values) if keep_accounts else None
        if kept is not None:
            missing.update(kept)
            continue
        text, unfilled = render(template, values)
        missing.update(unfilled)
        write_in_place(dst, text)
    return sorted(missing)


def main(argv: list[str]) -> int:
    args = argv[1:]
    keep_existing = "--keep-existing" in args
    keep_accounts = "--keep-accounts" in args
    args = [a for a in args if a not in ("--keep-existing", "--keep-accounts")]
    if len(args) != 2:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    values = placeholder_values()
    for name, value in values.items():
        if value and not value.isalnum():
            # Written as it is into YAML (and, for PROVISIONER_PASSWORD, into Airflow's connection URI).
            print(f"[install-secrets] WARNING: {name} has characters other than letters and digits; it may break the "
                  f"secrets file or Airflow's connection. Use letters and digits only.", file=sys.stderr)
    missing = install(Path(args[0]), Path(args[1]), values, keep_existing=keep_existing, keep_accounts=keep_accounts)
    for name in missing:
        print(f"[install-secrets] WARNING: could not fill in {name}; that secret cannot sign in. Check "
              f"compose-configs/shared-infra/.env (run compose-configs/shared-infra/gen-env.sh), then run this again.",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
