"""Phylogenetic trait simulation utilities, copied from the SimPhyNI PanX benchmark
(benchmarks/panx/synth.py) and deliberately independent of SimPhyNI: benchmark data must not
share the estimators of a method under test.

Original notes:

synth.py — method-agnostic trait generators for the PanX benchmark.

Nothing here imports SimPhyNI: synthetic data must not change when the code
under test changes, and must not share SimPhyNI's own estimators (otherwise
the benchmark rewards a model match rather than a correct method).

Contents
--------
FlatTree               numpy view of an ETE3 tree (preorder/postorder, lengths)
subsample_tree         random tip subset, branch lengths preserved
fit_mk2_grid           ML (pi, Lambda) for every trait under the stationary Mk2/F81
                       model, by vectorised grid search
fitch_changes          Fitch/Hartigan parsimony change counts (multifurcations ok)
empirical_param_pool   per-gene (pi, Lambda) pool from real genes, two rate models
                       mirroring the paper: 'ml' (high transition) and
                       'parsimony' (low transition, changes / tree length)
simulate_independent   exact 2-state CTMC, root drawn from pi
simulate_pairs         exact 4-state CTMC with an injected interaction I,
                       target odds ratio OR = 10**(2*I) at stationarity

Rate matrix for interacting pairs
---------------------------------
States are indexed ``a + 2*b`` (trait1 = a, trait2 = b): 00, 10, 01, 11.
The stationary distribution s solves the Cornfield quadratic for (pi1, pi2, OR).
Only single-bit flips are allowed.

``q_form='conditional'`` (default): flipping trait t from state i to j while the
other trait is held fixed happens at rate ``Lambda_t * s_j / (s_i + s_j)``,
i.e. Lambda_t times P(t = new | other) under s.  Detailed balance holds
(s_i Q_ij = Lambda_t s_i s_j / (s_i + s_j) is symmetric), so s is stationary
and the target OR is exact; at I = 0 the chain factorises into two
independent F81 chains with rates Lambda_1, Lambda_2.

``q_form='paper'``: Q_ij = k * s_j with k = sqrt(Lambda_1 * Lambda_2), the form
described in the SimPhyNI Methods.  Note that at I = 0 this form is *not*
independent evolution (each trait's gain rate depends on the other's state),
so it is not used for null pairs.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from ete3 import Tree


# ---------------------------------------------------------------------------
# Tree helpers
# ---------------------------------------------------------------------------

@dataclass
class FlatTree:
    names: list
    parent: np.ndarray      # int, -1 at root
    bl: np.ndarray          # branch length to parent (0 at root)
    preorder: np.ndarray
    postorder: np.ndarray
    children: list          # list of int arrays
    leaves: np.ndarray      # node indices of leaves, in tree.get_leaves() order
    leaf_names: list
    total_length: float


def flatten(tree: Tree) -> FlatTree:
    nodes = list(tree.traverse("preorder"))
    idx = {n: i for i, n in enumerate(nodes)}
    parent = np.array([idx[n.up] if n.up is not None else -1 for n in nodes])
    bl = np.array([0.0 if n.up is None else max(n.dist, 0.0) for n in nodes])
    children = [np.array([idx[c] for c in n.children], dtype=int) for n in nodes]
    post = np.array([idx[n] for n in tree.traverse("postorder")])
    leaves_nodes = tree.get_leaves()
    return FlatTree(
        names=[n.name for n in nodes], parent=parent, bl=bl,
        preorder=np.arange(len(nodes)), postorder=post, children=children,
        leaves=np.array([idx[l] for l in leaves_nodes]),
        leaf_names=[l.name for l in leaves_nodes],
        total_length=float(bl.sum()),
    )


def subsample_tree(tree: Tree, n_tips: int, rng: np.random.Generator) -> Tree:
    """Random subset of ``n_tips`` leaves, branch lengths preserved."""
    t = tree.copy()
    leaves = t.get_leaf_names()
    if len(leaves) > n_tips:
        keep = [str(x) for x in rng.choice(leaves, size=n_tips, replace=False)]
        t.prune(keep, preserve_branch_length=True)
    # Collapse a unifurcating root left behind by pruning
    while len(t.children) == 1:
        child = t.children[0]
        child.detach()
        child.dist = 0.0
        t = child
    t.name = "root"
    k = 0
    for n in t.traverse("levelorder"):
        if not n.is_leaf() and n is not t:
            n.name = f"internal_{k}"
            k += 1
    return t


# ---------------------------------------------------------------------------
# Mk2 / F81 likelihood (vectorised over traits and a pi grid)
# ---------------------------------------------------------------------------

def _mk2_loglik(ft: FlatTree, X: np.ndarray, pi_grid: np.ndarray, lam: float) -> np.ndarray:
    """log P(tips | pi, lam) for every (pi in pi_grid, trait in X columns).

    X : (n_leaves, n_traits) in {0, 1}; returns (len(pi_grid), n_traits).
    """
    G, T = len(pi_grid), X.shape[1]
    pi1 = pi_grid[:, None]
    pi0 = 1.0 - pi1
    n_nodes = len(ft.parent)
    part = [None] * n_nodes
    logscale = np.zeros((G, T))
    leaf_pos = {node: i for i, node in enumerate(ft.leaves)}
    for node in ft.postorder:
        if node in leaf_pos:
            x = X[leaf_pos[node]][None, :]
            L = np.stack([np.broadcast_to(1.0 - x, (G, T)), np.broadcast_to(x, (G, T))], -1).astype(float)
        else:
            L = np.ones((G, T, 2))
            for c in ft.children[node]:
                e = np.exp(-lam * ft.bl[c])
                Lc = part[c]
                p00 = pi0 + pi1 * e; p01 = pi1 * (1 - e)
                p10 = pi0 * (1 - e); p11 = pi1 + pi0 * e
                m0 = p00 * Lc[..., 0] + p01 * Lc[..., 1]
                m1 = p10 * Lc[..., 0] + p11 * Lc[..., 1]
                L[..., 0] *= m0
                L[..., 1] *= m1
                part[c] = None
            s = L.max(-1)
            s = np.where(s > 0, s, 1.0)
            L /= s[..., None]
            logscale += np.log(s)
        part[node] = L
    root = ft.postorder[-1]
    Lr = part[root]
    return logscale + np.log(pi0 * Lr[..., 0] + pi1 * Lr[..., 1] + 1e-300)


def fit_mk2_grid(tree: Tree, X: pd.DataFrame, n_pi: int = 25, n_lam: int = 36) -> pd.DataFrame:
    """Grid ML estimate of (pi1, Lambda) per trait under a stationary Mk2 model.

    Lambda is the total transition rate (gain = Lambda*pi1, loss = Lambda*pi0),
    gridded so that the expected number of transitions over the whole tree,
    Lambda * total_length, spans 0.2 .. 4 * n_tips.
    """
    ft = flatten(tree)
    Xl = X.loc[ft.leaf_names].to_numpy().astype(float)
    pi_grid = 1.0 / (1.0 + np.exp(-np.linspace(-4.0, 4.0, n_pi)))
    n_tips = len(ft.leaves)
    lam_grid = np.geomspace(0.2, 4.0 * n_tips, n_lam) / ft.total_length
    best_ll = np.full(Xl.shape[1], -np.inf)
    best_pi = np.zeros(Xl.shape[1]); best_lam = np.zeros(Xl.shape[1])
    for lam in lam_grid:
        ll = _mk2_loglik(ft, Xl, pi_grid, lam)
        g = ll.argmax(0)
        v = ll[g, np.arange(ll.shape[1])]
        better = v > best_ll
        best_ll[better] = v[better]
        best_pi[better] = pi_grid[g[better]]
        best_lam[better] = lam
    return pd.DataFrame({"pi_ml": best_pi, "lambda_ml": best_lam, "loglik_ml": best_ll},
                        index=X.columns)


def fitch_changes(tree: Tree, X: pd.DataFrame) -> pd.Series:
    """Minimum number of state changes (Fitch/Hartigan) per trait."""
    ft = flatten(tree)
    Xl = X.loc[ft.leaf_names].to_numpy().astype(int)
    leaf_pos = {node: i for i, node in enumerate(ft.leaves)}
    sets = [None] * len(ft.parent)       # (T, 2) bool: state allowed
    changes = np.zeros(Xl.shape[1], dtype=int)
    for node in ft.postorder:
        if node in leaf_pos:
            x = Xl[leaf_pos[node]]
            sets[node] = np.stack([x == 0, x == 1], -1)
            continue
        cnt = sum(sets[c].astype(int) for c in ft.children[node])
        m = cnt.max(-1)
        changes += len(ft.children[node]) - m
        sets[node] = cnt == m[:, None]
        for c in ft.children[node]:
            sets[c] = None
    return pd.Series(changes, index=X.columns, name="fitch")


def empirical_param_pool(tree: Tree, genes: pd.DataFrame) -> pd.DataFrame:
    """Per-gene parameters under both rate models (see module docstring)."""
    ml = fit_mk2_grid(tree, genes)
    fitch = fitch_changes(tree, genes)
    L = flatten(tree).total_length
    pool = ml.join(fitch)
    pool["prevalence"] = genes.mean(0)
    pool["lambda_parsimony"] = np.maximum(pool["fitch"], 1) / L
    return pool


def sample_params(pool: pd.DataFrame, n: int, rng: np.random.Generator,
                  parsimony_frac: float = 0.5) -> pd.DataFrame:
    """Draw n (pi, Lambda) settings from the empirical pool, mixing rate models."""
    rows = pool.iloc[rng.integers(0, len(pool), n)]
    use_pars = rng.random(n) < parsimony_frac
    return pd.DataFrame({
        "source_gene": rows.index.values,
        "rate_model": np.where(use_pars, "parsimony", "ml"),
        "pi": np.where(use_pars, rows["prevalence"].values, rows["pi_ml"].values),
        "lambda": np.where(use_pars, rows["lambda_parsimony"].values, rows["lambda_ml"].values),
    })


# ---------------------------------------------------------------------------
# Simulators
# ---------------------------------------------------------------------------

def simulate_independent(tree: Tree, pi: np.ndarray, lam: np.ndarray,
                         rng: np.random.Generator) -> np.ndarray:
    """Exact 2-state CTMC per trait; root ~ Bernoulli(pi). Returns (n_leaves, n_traits)."""
    ft = flatten(tree)
    pi = np.asarray(pi, float); lam = np.asarray(lam, float)
    state = np.zeros((len(ft.parent), len(pi)), dtype=np.uint8)
    state[0] = rng.random(len(pi)) < pi
    for node in ft.preorder[1:]:
        e = np.exp(-lam * ft.bl[node])
        p1 = pi + (state[ft.parent[node]] - pi) * e
        state[node] = rng.random(len(pi)) < p1
    return state[ft.leaves]


def node_depths(ft: FlatTree) -> np.ndarray:
    d = np.zeros(len(ft.parent))
    for node in ft.preorder[1:]:
        d[node] = d[ft.parent[node]] + ft.bl[node]
    return d


def effective_branch_time(ft: FlatTree, t0: float) -> np.ndarray:
    """Portion of each branch lying below depth t0 (0 for branches entirely above it)."""
    d = node_depths(ft)
    par = np.where(ft.parent >= 0, d[np.maximum(ft.parent, 0)], 0.0)
    return np.maximum(0.0, d - np.maximum(par, t0))


def simulate_emergent(tree: Tree, pi: np.ndarray, lam: np.ndarray, t0: np.ndarray,
                      rng: np.random.Generator) -> np.ndarray:
    """2-state CTMC that is absent at the root and frozen until depth t0 (per trait).

    Models late emergence: no events are possible before t0 (e.g. a gene that
    entered the species after its early diversification).  Returns (n_leaves, n_traits).
    """
    ft = flatten(tree)
    pi = np.asarray(pi, float); lam = np.asarray(lam, float); t0 = np.asarray(t0, float)
    d = node_depths(ft)
    par = np.where(ft.parent >= 0, d[np.maximum(ft.parent, 0)], 0.0)
    state = np.zeros((len(ft.parent), len(pi)), dtype=np.uint8)
    for node in ft.preorder[1:]:
        t_eff = np.maximum(0.0, d[node] - np.maximum(par[node], t0))
        e = np.exp(-lam * t_eff)
        p1 = pi + (state[ft.parent[node]] - pi) * e
        state[node] = rng.random(len(pi)) < p1
    return state[ft.leaves]


def simulate_emergent_pairs(tree: Tree, pi1, pi2, lam1, lam2, interaction, t0,
                            rng: np.random.Generator, q_form: str = "conditional"):
    """Interacting pairs that start in state 00 and evolve only below depth t0[p]."""
    ft = flatten(tree)
    d = node_depths(ft)
    par = np.where(ft.parent >= 0, d[np.maximum(ft.parent, 0)], 0.0)
    n = len(pi1)
    A = np.zeros((len(ft.leaves), n), np.uint8); B = np.zeros_like(A)
    for p in range(n):
        s = stationary_joint(pi1[p], pi2[p], 10.0 ** (2.0 * interaction[p]))
        t_eff = np.maximum(0.0, d - np.maximum(par, t0[p]))
        cum = _transition_fn(rate_matrix(s, lam1[p], lam2[p], q_form), s)(t_eff).cumsum(-1)
        st = np.zeros(len(ft.parent), dtype=int)
        u = rng.random(len(ft.parent))
        for node in ft.preorder[1:]:
            st[node] = int(np.searchsorted(cum[node, st[ft.parent[node]]], u[node]))
        st = np.minimum(st, 3)
        A[:, p] = st[ft.leaves] & 1
        B[:, p] = st[ft.leaves] >> 1
    return A, B


def random_regions(tree: Tree, n: int, rng: np.random.Generator, lo: float = 0.05,
                   hi: float = 0.35, max_clades: int = 2) -> np.ndarray:
    """Draw n permitted regions; each is the union of 1..max_clades disjoint clades
    holding lo..hi of the tips.  Returns (n_nodes, n) bool over flatten(tree) order,
    True on every node of the region (the clade stems included)."""
    ft = flatten(tree)
    n_tips = len(ft.leaves)
    size = np.zeros(len(ft.parent), int)
    is_leaf = np.zeros(len(ft.parent), bool); is_leaf[ft.leaves] = True
    for node in ft.postorder:
        size[node] = 1 if is_leaf[node] else sum(size[c] for c in ft.children[node])
    cand = np.where((size >= lo * n_tips) & (size <= hi * n_tips) & (ft.parent >= 0))[0]
    if len(cand) == 0:
        raise RuntimeError("no clades of the requested size")
    desc = [None] * len(ft.parent)
    for node in ft.postorder:
        desc[node] = {node}.union(*[desc[c] for c in ft.children[node]]) if len(ft.children[node]) else {node}
    out = np.zeros((len(ft.parent), n), bool)
    for j in range(n):
        k = int(rng.integers(1, max_clades + 1))
        chosen: set = set()
        n_clades = tips = 0
        for c in rng.permutation(cand):
            if desc[c] & chosen:                       # overlaps a chosen clade
                continue
            if n_clades and tips + size[c] > hi * n_tips:
                continue
            chosen |= desc[c]
            n_clades += 1
            tips += size[c]
            if n_clades >= k:
                break
        out[list(chosen), j] = True
    return out


def simulate_in_region(tree: Tree, pi, lam, region: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """2-state CTMC, absent at the root, able to change only on branches inside
    region[:, j] (nodes in flatten order).  Returns (n_leaves, n_traits)."""
    ft = flatten(tree)
    pi = np.asarray(pi, float); lam = np.asarray(lam, float)
    state = np.zeros((len(ft.parent), len(pi)), dtype=np.uint8)
    for node in ft.preorder[1:]:
        t_eff = np.where(region[node], ft.bl[node], 0.0)
        e = np.exp(-lam * t_eff)
        p1 = pi + (state[ft.parent[node]] - pi) * e
        state[node] = rng.random(len(pi)) < p1
    return state[ft.leaves]


def simulate_pairs_in_region(tree: Tree, pi1, pi2, lam1, lam2, interaction, region: np.ndarray,
                             rng: np.random.Generator, q_form: str = "conditional"):
    """Pairs starting in 00 that evolve only inside region[:, p] (shared by both traits)."""
    ft = flatten(tree)
    n = len(pi1)
    A = np.zeros((len(ft.leaves), n), np.uint8); B = np.zeros_like(A)
    for p in range(n):
        s = stationary_joint(pi1[p], pi2[p], 10.0 ** (2.0 * interaction[p]))
        t_eff = np.where(region[:, p], ft.bl, 0.0)
        cum = _transition_fn(rate_matrix(s, lam1[p], lam2[p], q_form), s)(t_eff).cumsum(-1)
        st = np.zeros(len(ft.parent), dtype=int)
        u = rng.random(len(ft.parent))
        for node in ft.preorder[1:]:
            st[node] = int(np.searchsorted(cum[node, st[ft.parent[node]]], u[node]))
        st = np.minimum(st, 3)
        A[:, p] = st[ft.leaves] & 1
        B[:, p] = st[ft.leaves] >> 1
    return A, B


def stationary_joint(pi1: float, pi2: float, odds_ratio: float) -> np.ndarray:
    """s = [p00, p10, p01, p11] with marginals (pi1, pi2) and the given OR."""
    if abs(odds_ratio - 1.0) < 1e-12:
        p11 = pi1 * pi2
    else:
        a = 1.0 - odds_ratio
        b = 1.0 - pi1 - pi2 + odds_ratio * (pi1 + pi2)
        c = -odds_ratio * pi1 * pi2
        disc = np.sqrt(b * b - 4 * a * c)
        roots = np.array([(-b + disc) / (2 * a), (-b - disc) / (2 * a)])
        lo, hi = max(0.0, pi1 + pi2 - 1.0), min(pi1, pi2)
        ok = roots[(roots > lo - 1e-12) & (roots < hi + 1e-12)]
        p11 = ok.max() if odds_ratio > 1 else ok.min()
    s = np.array([1 - pi1 - pi2 + p11, pi1 - p11, pi2 - p11, p11])
    return np.clip(s, 1e-12, None) / np.clip(s, 1e-12, None).sum()


def rate_matrix(s: np.ndarray, lam1: float, lam2: float, q_form: str = "conditional") -> np.ndarray:
    Q = np.zeros((4, 4))
    k = np.sqrt(lam1 * lam2)
    for i in range(4):
        for bit, lam in ((1, lam1), (2, lam2)):
            j = i ^ bit
            Q[i, j] = lam * s[j] / (s[i] + s[j]) if q_form == "conditional" else k * s[j]
    Q[np.diag_indices(4)] = -Q.sum(1)
    return Q


def _transition_fn(Q: np.ndarray, s: np.ndarray):
    """P(t) = exp(Qt) via the symmetrised eigendecomposition (Q reversible wrt s)."""
    d = np.sqrt(s)
    S = (d[:, None] * Q) / d[None, :]
    S = 0.5 * (S + S.T)
    w, V = np.linalg.eigh(S)
    left = V / d[:, None]
    right = V.T * d[None, :]
    def P(t: np.ndarray) -> np.ndarray:          # (n_t, 4, 4)
        ew = np.exp(np.outer(t, w))
        out = np.einsum("ik,tk,kj->tij", left, ew, right)
        out = np.clip(out, 0, None)
        return out / out.sum(-1, keepdims=True)
    return P


def simulate_pairs(tree: Tree, pi1, pi2, lam1, lam2, interaction,
                   rng: np.random.Generator, q_form: str = "conditional") -> tuple[np.ndarray, np.ndarray]:
    """Simulate trait pairs with injected interaction I (OR = 10**(2I)).

    Returns (A, B), each (n_leaves, n_pairs) uint8.
    """
    ft = flatten(tree)
    n = len(pi1)
    A = np.zeros((len(ft.leaves), n), np.uint8)
    B = np.zeros_like(A)
    for p in range(n):
        s = stationary_joint(pi1[p], pi2[p], 10.0 ** (2.0 * interaction[p]))
        Q = rate_matrix(s, lam1[p], lam2[p], q_form)
        Pt = _transition_fn(Q, s)(ft.bl)
        cum = Pt.cumsum(-1)
        st = np.zeros(len(ft.parent), dtype=int)
        st[0] = rng.choice(4, p=s)
        u = rng.random(len(ft.parent))
        for node in ft.preorder[1:]:
            st[node] = int(np.searchsorted(cum[node, st[ft.parent[node]]], u[node]))
        st = np.minimum(st, 3)
        A[:, p] = st[ft.leaves] & 1
        B[:, p] = st[ft.leaves] >> 1
    return A, B


def prevalence_ok(X: np.ndarray, lo: float, hi: float) -> np.ndarray:
    m = X.mean(0)
    return (m >= lo) & (m <= hi)
