#!/usr/bin/env bash
# Copies the Dr.Egeria command templates of one pyegeria release into the
# repositories that carry a copy:
#
#   1. egeria-workspaces  templates/{basic,advanced}/         (the Portal reads these)
#   2. egeria-workspaces  exchange-quickstart/Templates/Dr-Egeria-Templates/
#                         -- only the command families this copy already carries
#   3. trellis            config/dr-egeria-templates/{basic,advanced}/
#
# Usage:  sync_templates.sh <pyegeria tag, e.g. v6.3.8>
#
# The templates come from egeria-python's sample-data/templates/ AT THE TAG
# (git archive), not from the working tree, so the copy matches a released
# pyegeria and the commit message can name the tag and its commit.
#
# This script never deletes anything. A file in a destination with no
# template at the tag (a command removed or renamed upstream) is listed as
# STALE at the end, with the paths to remove in a reviewed `git rm`.
# The destinations' README files are never touched: only basic/ and
# advanced/ are copied.
#
# Environment (defaults in brackets):
#   EGERIA_PYTHON  egeria-python checkout     [$HOME/localGit/Egeria V6/egeria-python]
#   WORKSPACES     egeria-workspaces checkout [the checkout this script is in]
#   TRELLIS        trellis checkout           [$HOME/localGit/Egeria V6/trellis]
#   SKIP_TRELLIS=1 copy into egeria-workspaces only
#
# Use a branch (or a worktree) of each repository made for the sync, not a
# checkout someone else is working in, and review `git status` before
# committing.
set -euo pipefail

TAG="${1:-}"
if [ -z "$TAG" ]; then
  echo "Usage: $0 <pyegeria tag, e.g. v6.3.8>" >&2
  exit 2
fi

HERE="$(cd "$(dirname "$0")" && pwd)"
EGERIA_PYTHON="${EGERIA_PYTHON:-$HOME/localGit/Egeria V6/egeria-python}"
WORKSPACES="${WORKSPACES:-$(git -C "$HERE" rev-parse --show-toplevel)}"
TRELLIS="${TRELLIS:-$HOME/localGit/Egeria V6/trellis}"

if ! git -C "$EGERIA_PYTHON" rev-parse -q --verify "$TAG^{commit}" >/dev/null; then
  echo "No tag $TAG in $EGERIA_PYTHON. Fetch the tags first: git -C \"$EGERIA_PYTHON\" fetch --tags <odpi remote>" >&2
  exit 1
fi
COMMIT="$(git -C "$EGERIA_PYTHON" rev-parse "$TAG^{commit}")"

SRC_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/dr-egeria-templates-XXXXXX")"
git -C "$EGERIA_PYTHON" archive "$COMMIT" sample-data/templates | tar -x -C "$SRC_ROOT"
SRC="$SRC_ROOT/sample-data/templates"
for level in basic advanced; do
  if [ ! -d "$SRC/$level" ]; then
    echo "$TAG has no sample-data/templates/$level" >&2
    exit 1
  fi
done
echo "Source: egeria-python $TAG ($COMMIT), extracted to $SRC_ROOT"
echo

STALE_LIST="$SRC_ROOT/stale.txt"
: > "$STALE_LIST"

# copy_tree <source dir> <destination dir>: copy every file, keep the rest.
copy_tree () {
  mkdir -p "$2"
  # -rt, not -a: file modes are not part of a markdown template.
  rsync -rt "$1/" "$2/"
}

# list_stale <destination dir> <source dir>: destination files the source lacks.
list_stale () {
  local dst="$1" src="$2" rel
  [ -d "$dst" ] || return 0
  while IFS= read -r -d '' f; do
    rel="${f#"$dst"/}"
    [ -e "$src/$rel" ] || printf '%s\n' "$f" >> "$STALE_LIST"
  done < <(find "$dst" -type f -name '*.md' -print0)
}

sync_full () {   # <label> <destination root holding basic/ and advanced/>
  echo "== $1 =="
  for level in basic advanced; do
    copy_tree "$SRC/$level" "$2/$level"
    list_stale "$2/$level" "$SRC/$level"
  done
  echo "   copied basic/ and advanced/"
}

sync_families () {   # <label> <destination root>: only the families already there
  echo "== $1 =="
  local level fam n=0
  for level in basic advanced; do
    [ -d "$2/$level" ] || continue
    for famdir in "$2/$level"/*/; do
      fam="$(basename "$famdir")"
      if [ -d "$SRC/$level/$fam" ]; then
        copy_tree "$SRC/$level/$fam" "$2/$level/$fam"
        n=$((n + 1))
      fi
      list_stale "$2/$level/$fam" "$SRC/$level/$fam"
    done
  done
  echo "   copied $n family folders (families already in this copy only)"
}

sync_full     "egeria-workspaces templates/" "$WORKSPACES/templates"
sync_families "egeria-workspaces exchange-quickstart copy" "$WORKSPACES/exchange-quickstart/Templates/Dr-Egeria-Templates"
if [ "${SKIP_TRELLIS:-0}" != "1" ]; then
  sync_full "trellis config/dr-egeria-templates/" "$TRELLIS/config/dr-egeria-templates"
fi
echo

if [ -s "$STALE_LIST" ]; then
  echo "STALE: these files have no template at $TAG (removed or renamed upstream)."
  echo "Nothing was deleted. Review them, then remove them with git rm in their repository:"
  sed 's/^/  /' "$STALE_LIST"
else
  echo "No stale files."
fi
echo
echo "Review before committing:"
echo "  git -C \"$WORKSPACES\" status --short -- templates exchange-quickstart/Templates"
[ "${SKIP_TRELLIS:-0}" = "1" ] || echo "  git -C \"$TRELLIS\" status --short -- config/dr-egeria-templates"
echo "Name the tag and $COMMIT in the commit message."
