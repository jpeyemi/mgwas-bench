"""Fast checks of the plasmode generator on a small random tree (no PanX data needed)."""
import numpy as np
import pandas as pd
import pytest
Tree = pytest.importorskip("ete3").Tree

from bench import phylosim as P
from bench import plasmode as PM


def _tree(n=60, seed=0):
    t = Tree()
    t.populate(n, random_branches=True)
    rng = np.random.default_rng(seed)
    for k, nd in enumerate(t.traverse()):
        nd.dist = float(rng.exponential(0.1)) if nd.up else 0.0
        if not nd.is_leaf():
            nd.name = f"n{k}"
    return t


def test_stochastic_map_is_consistent():
    t = _tree(); ft = P.flatten(t); rng = np.random.default_rng(1)
    tips = P.simulate_independent(t, [0.4], [8.0], rng)[:, 0]
    for _ in range(20):
        m = PM.stochastic_map(ft, tips, 0.4, 8.0, rng)
        assert (m.node_state[ft.leaves] == tips).all()
        for v in ft.preorder[1:]:
            end = m.changes[v][-1][1] if m.changes[v] else m.node_state[ft.parent[v]]
            assert end == m.node_state[v]
        assert 0 <= m.time_in_1 <= ft.total_length + 1e-9


def test_poisson_ge1_mean():
    rng = np.random.default_rng(0)
    for mu in (1e-8, 0.7, 5.0):
        x = np.array([PM._poisson_ge1(mu, rng) for _ in range(5000)])
        assert x.min() >= 1 and abs(x.mean() - mu / (1 - np.exp(-mu))) < 0.1


def test_solve_regimes():
    s0, s1 = PM.solve_regimes(0.3, 2.0, 0.4)
    assert abs((1 - 0.4) * s0 + 0.4 * s1 - 0.3) < 1e-9
    assert abs(PM.logit(s1) - PM.logit(s0) - 2.0) < 1e-6


def test_interaction_sign():
    t = _tree(200, 2); ft = P.flatten(t); rng = np.random.default_rng(3)
    tips = P.simulate_independent(t, [0.5], [5.0], rng)[:, 0]
    lor = {}
    for psi in (-6.0, 6.0):
        vals = []
        for _ in range(30):
            m = PM.stochastic_map(ft, tips, 0.5, 5.0, rng)
            b = PM.simulate_on_map(ft, m, 0.5, 5.0, psi, rng)
            vals.append(PM.tip_log_or(tips, b))
        lor[psi] = np.median(vals)
    assert lor[6.0] > 1 and lor[-6.0] < -1
