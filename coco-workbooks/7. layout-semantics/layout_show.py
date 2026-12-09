# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""Display helpers for the layout-semantics workbooks: a compact folder tree, a before/after tree, tables and a score bar.

Standard library only. In Jupyter the tables and the bar are shown as HTML; anywhere else (and as the text/plain form) they are text.
Nothing here computes a score or a finding: it only shows what it is given.
"""
import html
import re
from pathlib import Path


def _show(markup, text):
    """Show HTML in a notebook, with `text` as its plain form; print `text` when there is no notebook."""
    try:
        from IPython import get_ipython
        from IPython.display import display
    except ImportError:
        get_ipython = None
    if get_ipython is None or get_ipython() is None:
        print(text)
    else:
        display({"text/html": markup, "text/plain": text}, raw=True)


# ---- folder trees -----------------------------------------------------------------------------------------------------------------------

def _read(root):
    """The tree below `root` as nested dicts: a folder is a dict, a file is None."""
    tree = {}
    for path in sorted(Path(root).rglob("*")):
        node = tree
        parts = path.relative_to(root).parts
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node.setdefault(parts[-1], {} if path.is_dir() else None)
    return tree


def _count(node):
    return 1 if node is None else sum(_count(child) for child in node.values())


def _files(n):
    return f"{n} file" if n == 1 else f"{n} files"


def _matches(pattern, parts):
    """`pattern` is a /-separated path in which `*` stands for part of ONE name and `#` for a number."""
    wanted = pattern.split("/")
    if len(wanted) != len(parts):
        return False
    return all(re.fullmatch(re.escape(w).replace(r"\*", ".*").replace(r"\#", r"\d+"), p) for w, p in zip(wanted, parts))


def show_tree(root, depth=3, annotate=None):
    """Print the tree below `root` down to `depth` folder levels.

    Folders whose names differ only in a number are shown once ("sub-01 … sub-06 (6)"), with the first one opened.
    `annotate` maps a path pattern to the words printed beside the first entry that matches it.
    """
    notes = dict(annotate or {})
    lines = []

    def note_for(parts):
        for pattern in list(notes):
            if _matches(pattern, parts):
                return notes.pop(pattern)
        return ""

    def walk(node, parts, indent):
        for name in sorted(n for n in node if node[n] is None):
            lines.append((indent + name, note_for(parts + [name])))
        groups = {}
        for name in sorted(n for n in node if node[n] is not None):
            groups.setdefault(re.sub(r"\d+", "#", name), []).append(name)
        for names in groups.values():
            first = names[0]
            here = parts + [first]
            label = f"{first}/" if len(names) == 1 else f"{first} … {names[-1]} ({len(names)})/"
            if len(here) >= depth:
                counts = [_count(node[n]) for n in names]
                if len(names) == 1:
                    label += f"  {_files(counts[0])}"
                elif min(counts) == max(counts):
                    label += f"  {_files(counts[0])} each"
                else:
                    label += f"  {min(counts)} to {max(counts)} files each"
                lines.append((indent + label, note_for(here)))
            else:
                lines.append((indent + label, note_for(here)))
                walk(node[first], here, indent + "    ")

    walk(_read(root), [], "")
    width = max((len(text) for text, note in lines if note), default=0)
    print("\n".join(f"{text:<{width}}   <- {note}" if note else text for text, note in lines))


def _compare(before, after, changed, prefix, indent, rows):
    same = 0
    for name in sorted(set(before) | set(after), key=lambda n: (before.get(n, after.get(n)) is not None, n)):
        path = prefix + name
        is_before, is_after = name in before, name in after
        node = before[name] if is_before else after[name]
        folder = node is not None
        label = indent + name + ("/" if folder else "")
        if is_before and is_after:
            if folder:
                inner = []
                _compare(before[name], after[name], changed, path + "/", indent + "    ", inner)
                if any(mark for _, _, mark in inner):
                    rows.append((label, label, ""))
                    rows.extend(inner)
                else:
                    same += 1
            elif path in changed:
                rows.append((label, label + "   (contents changed)", "~"))
            else:
                same += 1
        else:
            if folder:
                label += f"  {_files(_count(node))}"
            rows.append((label, "", "-") if is_before else ("", label, "+"))
    if same:
        text = f"{indent}… {same} unchanged"
        rows.append((text, text, ""))


def show_compare(before_root, after_root, left="before", right="after"):
    """Show two trees side by side, only where they differ: `-` gone, `+` new, `~` same name, different contents."""
    before, after = Path(before_root), Path(after_root)
    changed = {p.relative_to(before).as_posix() for p in before.rglob("*")
               if p.is_file() and (after / p.relative_to(before)).is_file() and p.read_bytes() != (after / p.relative_to(before)).read_bytes()}
    rows = []
    _compare(_read(before), _read(after), changed, "", "", rows)

    width = max(len(left), *(len(a) for a, _, _ in rows))
    text = "\n".join([f"  {left:<{width}} | {right}"] + [f"{mark or ' '} {a:<{width}} | {b}" for a, b, mark in rows])
    tint = {"-": "rgba(220,60,60,.18)", "+": "rgba(40,160,80,.18)", "~": "rgba(220,160,0,.20)", "": "transparent"}
    cell = "text-align:left;white-space:pre;font-family:monospace;padding:0 10px;"
    body = "".join(
        f'<tr style="background:{tint[mark]}"><td style="{cell}">{mark or " "}</td>'
        f'<td style="{cell}">{html.escape(a)}</td><td style="{cell}border-left:1px solid #8886">{html.escape(b)}</td></tr>'
        for a, b, mark in rows)
    head = "".join(f'<th style="{cell}">{html.escape(h)}</th>' for h in ("", left, right))
    _show(f'<table style="border-collapse:collapse"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>', text)


# ---- tables and scores ------------------------------------------------------------------------------------------------------------------

def show_table(headers, rows, caption=""):
    """Show rows as a table. Every value is shown as text."""
    rows = [[str(v) for v in row] for row in rows]
    widths = [max([len(h)] + [len(r[i]) for r in rows]) for i, h in enumerate(headers)]

    def line(values):
        return "  ".join(f"{v:<{w}}" for v, w in zip(values, widths)).rstrip()

    text = "\n".join(([caption] if caption else []) + [line(headers), line(["-" * w for w in widths])]
                     + ([line(r) for r in rows] or ["(none)"]))
    style = "text-align:left;vertical-align:top;padding:3px 10px;"
    head = "".join(f'<th style="{style}">{html.escape(h)}</th>' for h in headers)
    body = "".join("<tr>" + "".join(f'<td style="{style}">{html.escape(v)}</td>' for v in row) + "</tr>" for row in rows)
    if not rows:
        body = f'<tr><td style="{style}" colspan="{len(headers)}">(none)</td></tr>'
    title = f'<caption style="{style}font-weight:bold">{html.escape(caption)}</caption>' if caption else ""
    _show(f'<table style="margin-left:0">{title}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>', text)


def show_score(headline, conformant, checked):
    """The headline, the two counts and a bar of conformant against non-conformant checked items."""
    other = checked - conformant
    sentence = f"{headline}. {conformant} of {checked} checked items conform; {other} do not."
    share = 100 * conformant / checked if checked else 0
    cells = 40
    filled = cells if not other else min(cells - 1, int(cells * conformant / checked))
    text = f"{sentence}\n[{'#' * filled}{'.' * (cells - filled)}]"
    shown = share if not other else min(share, 98.0)   # a bar with anything wrong in it always shows some red
    bar = (f'<div style="display:flex;width:420px;max-width:100%;height:14px;border:1px solid #8886">'
           f'<div style="width:{shown}%;background:#2e9e5b"></div><div style="width:{100 - shown}%;background:#d2483f"></div></div>')
    _show(f"<p><b>{html.escape(sentence)}</b></p>{bar}", text)
