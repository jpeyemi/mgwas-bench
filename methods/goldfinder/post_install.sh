#!/usr/bin/env bash
# Install goldfinder (no conda/PyPI package, no GitHub releases or tags) from the pinned
# commit: the source tree goes to <prefix>/share/goldfinder; run.py calls
# <prefix>/share/goldfinder/goldfinder/goldfinder.py.
set -euo pipefail
prefix="$1"; sha="$2"
dest="$prefix/share/goldfinder"
rm -rf "$dest"; mkdir -p "$dest"
curl -fsSL "https://github.com/fbaumdicker/goldfinder/archive/${sha}.tar.gz" \
  | tar -xz -C "$dest" --strip-components=1
test -f "$dest/goldfinder/goldfinder.py"
echo "$sha" > "$dest/COMMIT"
