import numpy as np
import pandas as pd
import pytest

from bench import data as D
from bench.__main__ import main


def test_traits_roundtrip(tmp_path):
    rng = np.random.default_rng(0)
    X = pd.DataFrame(rng.integers(0, 2, size=(11, 5)).astype(np.uint8),  # 11 tips: not a byte multiple
                     index=pd.Index([f"t{i}" for i in range(11)], name="tip"),
                     columns=[f"g{j}" for j in range(5)])
    p = tmp_path / "traits.parquet"
    D.write_traits(X, p)
    Y = D.read_traits(p)
    pd.testing.assert_frame_equal(Y.astype(np.uint8), X, check_names=False)
    assert list(Y.index) == list(X.index)
    sub = D.read_traits(p, ["g3", "g1"])
    assert list(sub.columns) == ["g3", "g1"]
    np.testing.assert_array_equal(sub["g3"].to_numpy(), X["g3"].to_numpy())


def test_select_pairs_nested():
    tiers = D.load_tiers()
    tree = tiers["smoke"]["trees"][0]
    es = tiers["smoke"]["es"][-1]
    pairs = pd.read_parquet(D.SYNTH / tree / f"es{es}" / "pairs.parquet")
    smoke = D.select_pairs(pairs, tiers["smoke"]["pairs"])
    quick = D.select_pairs(pairs, tiers["quick"]["pairs"])
    full = D.select_pairs(pairs, tiers["full"].get("pairs"))
    assert set(smoke.pair_id) < set(quick.pair_id) <= set(full.pair_id)
    for k, d in (("pos", 1), ("neg", -1), ("indep", 0)):
        assert (smoke.direction == d).sum() == min(tiers["smoke"]["pairs"][k], (pairs.direction == d).sum())


def test_tier_datasets_nested():
    s, q, f = (set(D.tier_datasets(t)) for t in ("smoke", "quick", "full"))
    assert s <= q <= f


def test_data_verify_passes(capsys):
    assert main(["data", "verify"]) == 0
    assert "all files match manifest" in capsys.readouterr().out


def test_env_build_writes_plain_conda_spec(tmp_path, monkeypatch):
    """ensure_env hands conda the env.yaml spec, not the stamp fingerprint."""
    import subprocess
    import yaml
    from bench import methods as MM
    monkeypatch.setattr(MM, "ENVS", tmp_path)
    monkeypatch.setattr(MM, "_conda", lambda: "conda")
    seen = {}

    def fake_run(cmd, check=True, env=None):
        if cmd[0] == "conda":
            seen["spec"] = open(cmd[cmd.index("-f") + 1]).read()
            (tmp_path / f"simphyni-{m.version}").mkdir(parents=True, exist_ok=True)
        return subprocess.CompletedProcess(cmd, 0)

    m = MM.Method.load("simphyni")
    monkeypatch.setattr(MM.subprocess, "run", fake_run)
    MM.ensure_env(m)
    assert yaml.safe_load(seen["spec"])["dependencies"]
    assert seen["spec"] == m.env_spec()
    assert (tmp_path / f"simphyni-{m.version}" / ".bench_env_spec").read_text() == MM.env_fingerprint(m)
