"""Offline tests of the release checker (no network)."""
import json

import pytest

from bench import releases as R


def test_set_version_preserves_formatting():
    txt = "name: x\n# keep me\nupstream: {source: pypi, package: x}\nversion: 1.9   # pinned\nenv: env.yaml\n"
    out = R.set_version(txt, "1.10")
    assert out == txt.replace("version: 1.9", 'version: "1.10"')  # quoted so YAML keeps a string
    assert R.read_pinned(out) == "1.10"
    assert R.set_version('version: "1.0"\n', "1.2.3") == 'version: "1.2.3"\n'
    assert R.set_version("version: 0.0.15\n", "0.0.16") == "version: 0.0.16\n"


@pytest.mark.parametrize("new,old,newer", [
    ("1.10", "1.9", True), ("1.9", "1.10", False), ("2.5-2", "2.5-10", False),
    ("v1.4.2", "1.4.2", False), ("1.4.3", "v1.4.2", True), ("0.0.16", "0.0.15", True),
])
def test_is_newer(new, old, newer):
    assert R.is_newer(new, old) is newer


def test_commits_compare_by_prefix():
    sha = "f44fe94e394d0123456789abcdef0123456789ab"
    assert not R.is_newer(sha, "f44fe94e394d", commits=True)
    assert R.is_newer(sha, "abcdef123456", commits=True)
    assert R._format_like(sha, "abcdef1", True) == "f44fe94"


def test_prerelease_and_max():
    assert R.is_prerelease("1.2rc1") and R.is_prerelease("2.0.0b1") and not R.is_prerelease("v1.2")
    assert R._max_version(["1.2", "1.10", "2.0rc1", "junk"]) == "1.10"


def test_main_offline(tmp_path, monkeypatch):
    for name, src, ver in (("a", "pypi", "1.0"), ("b", "cran", "2.0"), ("c", "nope", "1")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "method.yaml").write_text(
            f"name: {name}\nupstream: {{source: {src}, package: {name}}}\nversion: {ver}  # c\n")

    def fake_pypi(up):
        return "1.1"

    def broken(up):
        raise RuntimeError("feed down")

    monkeypatch.setitem(R.FEEDS, "pypi", fake_pypi)
    monkeypatch.setitem(R.FEEDS, "cran", broken)
    out = tmp_path / "u.json"
    assert R.main(write=True, json_out=str(out), methods_dir=tmp_path) == 0
    assert json.loads(out.read_text()) == [{"method": "a", "old": "1.0", "new": "1.1", "source": "pypi:a"}]
    assert 'version: "1.1"  # c' in (tmp_path / "a" / "method.yaml").read_text()
    assert "version: 2.0  # c" in (tmp_path / "b" / "method.yaml").read_text()
