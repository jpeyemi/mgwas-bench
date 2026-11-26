"""Look for newer upstream releases of every method.

For each ``methods/<name>/method.yaml`` the ``upstream`` block names a release
feed (see ``methods/README.md``):

    {source: pypi,   package: scoary-2}
    {source: conda,  channel: bioconda, package: pyseer}
    {source: cran,   package: phytools}
    {source: github, repo: owner/name}                 # GitHub releases
    {source: github, repo: owner/name, tags: true}     # highest version tag
    {source: github, repo: owner/name, commits: true}  # head of default branch
                                                       # (optional ``branch:``)

The latest *stable* version is compared with the pinned ``version``. With
``write=True`` only the ``version:`` line of method.yaml is rewritten, so
comments and formatting survive. A feed that fails produces a warning, never an
exception: the command always exits 0 so a scheduled job can act on whatever
updates were found.

Only the standard library and PyYAML are required; ``packaging`` is used for
version ordering when available.
"""
from __future__ import annotations

import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
METHODS = REPO / "methods"
TIMEOUT = 30
UA = "mgwas-benchmark-check-releases"

try:
    from packaging.version import InvalidVersion, Version
except ImportError:  # pragma: no cover - exercised only without packaging
    Version = None
    InvalidVersion = ValueError


# --------------------------------------------------------------------------
# Versions
# --------------------------------------------------------------------------
_PRE = re.compile(r"(?i)(?:\d|[._-])(a|alpha|b|beta|rc|c|pre|preview|dev)\d*(?:$|[._+-])")


def _strip_v(s: str) -> str:
    s = str(s).strip()
    for p in ("release-", "release_", "version-", "v", "V"):
        if s.startswith(p) and s[len(p):len(p) + 1].isdigit():
            return s[len(p):]
    return s


def parse_version(s: str):
    """A sortable key for ``s``, or None if it is not a recognisable version."""
    s = _strip_v(s)
    if Version is not None:
        try:
            return Version(s)
        except InvalidVersion:
            pass
    m = re.fullmatch(r"(\d+(?:[.-]\d+)*)", s)  # e.g. CRAN "1.9-23"
    if m:
        nums = tuple(int(x) for x in re.split(r"[.-]", m.group(1)))
        if Version is not None:
            return Version(".".join(map(str, nums)))
        return nums
    return None


def is_prerelease(s: str) -> bool:
    v = parse_version(s)
    if Version is not None and isinstance(v, Version):
        return v.is_prerelease or v.is_devrelease
    return bool(_PRE.search(_strip_v(s)))


def is_newer(new: str, old: str, commits: bool = False) -> bool:
    if commits:
        n, o = new.lower(), old.lower()
        return not (n.startswith(o) or o.startswith(n))
    pn, po = parse_version(new), parse_version(old)
    if pn is not None and po is not None and type(pn) is type(po):
        return pn > po
    return _strip_v(new) != _strip_v(old)


def _max_version(cands):
    best, key = None, None
    for c in cands:
        k = parse_version(c)
        if k is None or is_prerelease(c):
            continue
        if key is None or k > key:
            best, key = c, k
    return best


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------
def _ssl_context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


_CTX = _ssl_context()


def get_json(url: str, headers: dict | None = None):
    h = {"User-Agent": UA, "Accept": "application/json", **(headers or {})}
    last = None
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=TIMEOUT, context=_CTX) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code in (404, 401, 403, 410):
                raise RuntimeError(f"HTTP {e.code} for {url}") from None
            last = e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
    raise RuntimeError(f"{url}: {last}")


def _gh_headers() -> dict:
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    return h


# --------------------------------------------------------------------------
# Feeds: each returns the latest stable version string
# --------------------------------------------------------------------------
def latest_pypi(up: dict) -> str:
    pkg = up["package"]
    d = get_json(f"https://pypi.org/pypi/{urllib.parse.quote(pkg)}/json")
    live = [v for v, files in d.get("releases", {}).items()
            if files and not all(f.get("yanked") for f in files)]
    best = _max_version(live)
    if best is None:
        v = d["info"]["version"]
        if is_prerelease(v):
            raise RuntimeError(f"no stable release of {pkg} on PyPI")
        best = v
    return best


def latest_conda(up: dict) -> str:
    ch, pkg = up.get("channel", "conda-forge"), up["package"]
    d = get_json(f"https://api.anaconda.org/package/{ch}/{pkg}")
    subdirs = {"linux-64", "noarch"}
    ok = set()
    for f in d.get("files", []):
        attrs = f.get("attrs") or {}
        labels = f.get("labels") or ["main"]
        if attrs.get("subdir") in subdirs and "main" in labels:
            ok.add(str(f.get("version")))
    best = _max_version(ok)
    if best is None:
        raise RuntimeError(f"{ch}/{pkg}: no stable linux-64/noarch build "
                           f"(latest_version={d.get('latest_version')})")
    return best


def latest_cran(up: dict) -> str:
    d = get_json(f"https://crandb.r-pkg.org/{up['package']}")
    if "Version" not in d:
        raise RuntimeError(f"crandb: {d.get('error', 'no Version field')}")
    return d["Version"]


def latest_github(up: dict) -> str:
    repo = up["repo"].strip("/")
    api = f"https://api.github.com/repos/{repo}"
    h = _gh_headers()
    if up.get("commits"):
        branch = up.get("branch")
        if not branch:
            branch = get_json(api, h)["default_branch"]
        return get_json(f"{api}/commits/{urllib.parse.quote(branch, safe='')}", h)["sha"]
    if up.get("tags"):
        tags = get_json(f"{api}/tags?per_page=100", h)
        best = _max_version([t["name"] for t in tags])
        if best is None:
            raise RuntimeError(f"{repo}: no stable version tags")
        return best
    rels = get_json(f"{api}/releases?per_page=50", h)
    stable = [r["tag_name"] for r in rels if not r.get("draft") and not r.get("prerelease")]
    best = _max_version(stable)
    if best is None and stable:
        best = stable[0]  # newest non-prerelease whose tag is not a version
    if best is None:
        raise RuntimeError(f"{repo}: no stable GitHub releases (try tags: true or commits: true)")
    return best


FEEDS = {"pypi": latest_pypi, "conda": latest_conda, "cran": latest_cran, "github": latest_github}


# --------------------------------------------------------------------------
# method.yaml
# --------------------------------------------------------------------------
_VERSION_LINE = re.compile(r"""^(version:[ \t]*)(["']?)([^"'#\s]+)\2([ \t]*(?:#.*)?)$""", re.M)


def read_pinned(text: str) -> str | None:
    m = _VERSION_LINE.search(text)
    return m.group(3) if m else None


def _format_like(new: str, old: str, commits: bool) -> str:
    """Write ``new`` in the same style as the pinned ``old`` (v-prefix, SHA length)."""
    if commits:
        n = len(old) if re.fullmatch(r"[0-9a-fA-F]{7,40}", old) else 12
        return new[:n]
    core = _strip_v(new)
    if old[:1] in "vV" and old[1:2].isdigit():
        return old[0] + core
    return core


def set_version(text: str, new: str) -> str:
    def repl(m):
        q = m.group(2)
        if not q:
            # quote anything YAML would not read back as the same string (1.10 -> float)
            try:
                if yaml.safe_load(f"v: {new}")["v"] != new:
                    q = '"'
            except yaml.YAMLError:
                q = '"'
        return f"{m.group(1)}{q}{new}{q}{m.group(4)}"
    out, n = _VERSION_LINE.subn(repl, text, count=1)
    if n != 1:
        raise RuntimeError("no top-level 'version:' line")
    return out


def check_one(path: Path) -> dict:
    name = path.parent.name
    row = {"method": name, "old": None, "new": None, "source": None, "status": "", "error": ""}
    try:
        text = path.read_text()
        spec = yaml.safe_load(text) or {}
        up = spec.get("upstream") or {}
        src = up.get("source")
        row["source"] = src and f"{src}:{up.get('package') or up.get('repo')}" + (
            f"@{up['channel']}" if up.get("channel") else "") + (
            " (tags)" if up.get("tags") else "") + (" (commits)" if up.get("commits") else "")
        old = read_pinned(text) or str(spec.get("version", ""))
        row["old"] = old
        if src not in FEEDS:
            row["status"] = "skip"
            row["error"] = f"unknown upstream.source {src!r}"
            return row
        latest = FEEDS[src](up)
        commits = bool(up.get("commits"))
        row["new"] = _format_like(str(latest), old, commits)
        row["status"] = "update" if is_newer(str(latest), old, commits) else "current"
        row["_commits"] = commits
    except Exception as e:  # one bad feed must not stop the others
        row["status"] = "error"
        row["error"] = str(e)
    return row


def main(write: bool = False, json_out: str | None = None, methods_dir: Path = METHODS) -> int:
    paths = sorted(methods_dir.glob("*/method.yaml"))
    with ThreadPoolExecutor(max_workers=8) as ex:
        rows = list(ex.map(check_one, paths))

    w = max([len(r["method"]) for r in rows] + [6])
    vw = max([len(str(r[k] or "-")) for r in rows for k in ("old", "new")] + [6])
    print(f"{'method':{w}s}  {'pinned':{vw}s}  {'latest':{vw}s}  {'status':8s}  source")
    for r in rows:
        print(f"{r['method']:{w}s}  {str(r['old'] or '-'):{vw}s}  {str(r['new'] or '-'):{vw}s}  "
              f"{r['status']:8s}  {r['source'] or '-'}")
    for r in rows:
        if r["error"]:
            print(f"warning: {r['method']}: {r['error']}", file=sys.stderr)

    updates = [r for r in rows if r["status"] == "update"]
    if write:
        for r in updates:
            p = methods_dir / r["method"] / "method.yaml"
            try:
                p.write_text(set_version(p.read_text(), r["new"]))
                print(f"bumped {r['method']}: {r['old']} -> {r['new']}")
            except Exception as e:
                print(f"warning: could not update {p}: {e}", file=sys.stderr)
                r["status"] = "error"
        updates = [r for r in updates if r["status"] == "update"]
    if json_out:
        Path(json_out).write_text(json.dumps(
            [{k: r[k] for k in ("method", "old", "new", "source")} for r in updates], indent=1) + "\n")
    if not updates:
        print("all methods up to date" if not any(r["status"] == "error" for r in rows)
              else "no updates found (some feeds failed)")
    return 0


if __name__ == "__main__":
    sys.exit(main(write="--write" in sys.argv))
