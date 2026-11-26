#!/usr/bin/env bash
# Install SimPhyNI <version> into the env at $1.
# SIMPHYNI_SRC may name a local checkout or any pip spec (e.g. an unreleased branch);
# otherwise the release tag on GitHub is used. The installed source is recorded in the env.
set -euo pipefail
prefix=$1 version=$2
src=${SIMPHYNI_SRC:-git+https://github.com/jpeyemi/SimPhyNI@v${version}}
"$prefix/bin/python" -m pip install --quiet "$src"
desc=$src
if git -C "$src" rev-parse --git-dir >/dev/null 2>&1; then
  desc="$src @ $(git -C "$src" rev-parse --short HEAD)$(git -C "$src" diff --quiet HEAD -- simphyni || echo '+dirty')"
elif [ -f "$src/.source" ]; then   # copied checkout: provenance recorded at copy time
  desc="$src ($(cat "$src/.source"))"
fi
echo "$desc" > "$prefix/.simphyni_source"
"$prefix/bin/python" -c "import simphyni, sys; v = getattr(simphyni, '__version__', '?'); print('installed simphyni', v); sys.exit(v not in ('?', '$version'))"
