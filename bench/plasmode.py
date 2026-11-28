"""Semi-synthetic ("plasmode") interacting traits on real pangenomes.

Trait A is a real accessory gene on its real PanX tree. Its evolutionary history is not fixed
to one reconstruction: each replicate draws a fresh stochastic map (Nielsen 2002; Huelsenbeck
et al. 2003) under a Mk2 model fitted with this module's own engine (``phylosim``), not with
SimPhyNI's ancestral state reconstruction (a custom method derived from PastML), so the generator
does not share a method's estimator.

Trait B is simulated along A's map. B's gain and loss rates depend on A's current state:

    regime a in {0, 1}:  gain = Lambda_B * s_a,  loss = Lambda_B * (1 - s_a)
    logit(s_1) - logit(s_0) = psi              (conditional log odds ratio, psi = 2 I ln 10)
    f_0 s_0 + f_1 s_1 = pi_B                   (B's expected prevalence matches a donor gene)

where f_a is the fraction of tree length A spends in state a on this map, and (pi_B, Lambda_B)
come from the Mk2 fit of a different real gene (the donor). psi = 0 gives exactly independent
null pairs with a realistic A. Pair classes:

    plasmode     psi = +-2 I ln 10, I in {0.25, 0.5, 1}; nulls psi = 0
    cogain       psi = 0, but at each gain of A on the map B is also gained with probability p
                 (operon / mobile-element co-transfer). These pairs are CONFOUNDERS: physically
                 linked genes are gained together because of where they sit, not because of
                 epistasis, so a good method should not flag them (truth 0, confounder = True),
                 especially when A has few evolutionary events
    clade_shift  null: B's rate is multiplied by k inside a random clade unrelated to A
    burst        null: B's rate is multiplied by k below one of A's gain branches (a rate shift
                 co-located with A's gain but independent of A's state)
    restricted   null: B is lineage-restricted, absent at the root and gained only inside 1-2
                 random clades unrelated to A (real genes' clumped tail that a homogeneous Mk misses)
    joint        both traits simulated jointly from the 4-state CTMC (phylosim.simulate_pairs,
                 the design of the SimPhyNI paper), using real genes' fitted rates: the control

Every pair records A's number of changes on the map, Fitch changes, prevalences and the
realised tip log odds ratio, so results can be stratified by how much signal a pair carries.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
import pandas as pd
from ete3 import Tree

from . import phylosim as P

LN10 = np.log(10.0)


def expit(x):
    return 1.0 / (1.0 + np.exp(-x))


def logit(p):
    return np.log(p) - np.log1p(-p)


# --------------------------------------------------------------------------
# Stochastic mapping of a 2-state F81 / Mk2 trait
# --------------------------------------------------------------------------
@dataclass
class Map:
    node_state: np.ndarray      # state at each node (preorder index)
    changes: list               # per node: list of (time from branch start, new state)
    time_in_1: float            # total branch length spent in state 1
    n_changes: int
    gain_nodes: np.ndarray      # nodes whose incoming branch carries a 0 -> 1 change


def _p_matrix(pi: float, lam: float, t: np.ndarray) -> np.ndarray:
    """F81 transition matrices P[t, from, to] with stationary (1 - pi, pi)."""
    e = np.exp(-lam * np.asarray(t))[:, None, None]
    s = np.array([1 - pi, pi])
    return s[None, None, :] + (np.eye(2)[None] - s[None, None, :]) * e


def _poisson_ge1(mu: float, rng: np.random.Generator) -> int:
    """Exact draw from Poisson(mu) conditioned on >= 1 (inverse CDF; safe for tiny mu)."""
    u = np.exp(-mu) + rng.random() * -np.expm1(-mu)   # uniform on (P(0), 1)
    k, pmf = 0, np.exp(-mu)
    cdf = pmf
    while cdf < u and k < 10_000:
        k += 1
        pmf *= mu / k
        cdf += pmf
    return max(k, 1)


def stochastic_map(ft: P.FlatTree, tips: np.ndarray, pi: float, lam: float,
                   rng: np.random.Generator) -> Map:
    """One draw of the full history of a binary trait given its tip states."""
    n = len(ft.parent)
    # PanX trees have zero-length branches; floor them so tips that differ across one stay
    # reachable (with bl = 0 the likelihood is exactly 0 and the draw is undefined)
    bl = np.maximum(ft.bl, 1e-9 * ft.total_length)
    bl[0] = 0.0
    Pt = _p_matrix(pi, lam, bl)
    L = np.ones((n, 2))
    leaf_of = {node: i for i, node in enumerate(ft.leaves)}
    for node in ft.postorder:
        if node in leaf_of:
            L[node] = 0.0
            L[node, int(tips[leaf_of[node]])] = 1.0
            continue
        v = np.ones(2)
        for c in ft.children[node]:
            v *= Pt[c] @ L[c]
        L[node] = v / v.sum()
    s = np.array([1 - pi, pi])
    state = np.zeros(n, dtype=np.int8)
    w = s * L[0]
    state[0] = rng.random() < w[1] / w.sum()
    changes = [[] for _ in range(n)]
    time_in_1 = 0.0
    n_changes = 0
    gains = []
    for node in ft.preorder[1:]:
        x = state[ft.parent[node]]
        w = Pt[node][x] * L[node]
        y = int(rng.random() < w[1] / w.sum())
        state[node] = y
        t = bl[node]
        # uniformisation at rate lam: virtual events redraw the state from s, so given the
        # endpoints, N = 0 has weight exp(-lam t) [x == y] and N >= 1 has (1 - exp(-lam t)) s_y
        a = np.exp(-lam * t) * (x == y)
        b = (1 - np.exp(-lam * t)) * s[y]
        cur, prev_t, segs = x, 0.0, []
        if t > 0 and rng.random() < b / (a + b):
            k = _poisson_ge1(lam * t, rng)
            times = np.sort(rng.random(k) * t)
            draws = (rng.random(k - 1) < pi).astype(int).tolist() + [y]
            for tm, st in zip(times, draws):
                if st != cur:
                    segs.append((tm, st))
                    time_in_1 += (tm - prev_t) * cur
                    prev_t, cur = tm, st
        time_in_1 += (t - prev_t) * cur
        changes[node] = segs
        n_changes += len(segs)
        if any(st == 1 for _, st in segs):
            gains.append(node)
    return Map(state, changes, time_in_1, n_changes, np.array(gains, dtype=int))


# --------------------------------------------------------------------------
# Simulating B along A's map
# --------------------------------------------------------------------------
def solve_regimes(pi_b: float, psi: float, f1: float) -> tuple[float, float]:
    """s_0, s_1 with logit(s_1) - logit(s_0) = psi and (1 - f1) s_0 + f1 s_1 = pi_b."""
    lo, hi = -30.0, 30.0
    for _ in range(80):
        mid = (lo + hi) / 2
        s0 = expit(mid)
        if (1 - f1) * s0 + f1 * expit(mid + psi) < pi_b:
            lo = mid
        else:
            hi = mid
    return float(expit(lo)), float(expit(lo + psi))


def simulate_on_map(ft: P.FlatTree, amap: Map, pi_b: float, lam_b: float, psi: float,
                    rng: np.random.Generator, cogain_p: float = 0.0,
                    rate_mult: np.ndarray | None = None, root_b: int | None = None) -> np.ndarray:
    """Tip states of B given A's history. rate_mult (per node) scales B's rate on a branch
    (0 = B cannot change there); root_b fixes B's root state."""
    f1 = amap.time_in_1 / max(ft.total_length, 1e-12)
    s = np.array(solve_regimes(pi_b, psi, f1))
    n = len(ft.parent)
    B = np.zeros(n, dtype=np.int8)
    B[0] = (rng.random() < s[amap.node_state[0]]) if root_b is None else root_b
    for node in ft.preorder[1:]:
        b = B[ft.parent[node]]
        a = amap.node_state[ft.parent[node]]
        lam = lam_b * (rate_mult[node] if rate_mult is not None else 1.0)
        prev_t = 0.0
        for tm, new_a in amap.changes[node] + [(ft.bl[node], None)]:
            d = tm - prev_t
            if d > 0:
                p1 = s[a] + (b - s[a]) * np.exp(-lam * d)
                b = int(rng.random() < p1)
            if new_a is not None:
                if new_a == 1 and a == 0 and cogain_p > 0 and rng.random() < cogain_p:
                    b = 1
                a = new_a
            prev_t = tm
        B[node] = b
    return B[ft.leaves]


def clade_nodes(ft: P.FlatTree, top: int) -> np.ndarray:
    """All nodes in the subtree rooted at ``top`` (including it)."""
    out, stack = [], [top]
    while stack:
        v = stack.pop()
        out.append(v)
        stack.extend(ft.children[v].tolist())
    return np.array(out)


def leaf_counts(ft: P.FlatTree) -> np.ndarray:
    cnt = np.zeros(len(ft.parent), dtype=int)
    cnt[ft.leaves] = 1
    for v in ft.postorder:
        if ft.parent[v] >= 0:
            cnt[ft.parent[v]] += cnt[v]
    return cnt


def tip_log_or(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a.astype(bool), b.astype(bool)
    n11, n10 = np.sum(a & b), np.sum(a & ~b)
    n01, n00 = np.sum(~a & b), np.sum(~a & ~b)
    return float(np.log((n11 + .5) * (n00 + .5) / ((n10 + .5) * (n01 + .5))))


# --------------------------------------------------------------------------
# Datasets
# --------------------------------------------------------------------------
DEFAULT_DESIGN = {
    "plasmode": {"I": [0.25, 0.5, 1.0], "per_level": 20, "null": 240},
    "cogain": {"p": [0.5, 0.9], "per_level": 60, "null": 240},
    "hardnull": {"k": 10.0, "clade_shift": 120, "burst": 120, "restricted": 120, "clade_frac": [0.05, 0.35]},
    "joint": {"I": [0.25, 0.5, 1.0], "per_level": 20, "null": 240},
}


class Species:
    """A PanX species: tree, accessory genes and their Mk2 fits (own engine)."""

    def __init__(self, tree: Tree, genes: pd.DataFrame, lo=0.05, hi=0.95):
        self.tree = tree
        self.ft = P.flatten(tree)
        g = genes.loc[self.ft.leaf_names]
        prev = g.mean()
        self.genes = g.loc[:, (prev >= lo) & (prev <= hi)].astype(np.uint8)
        fit = P.fit_mk2_grid(tree, self.genes)
        self.params = fit.join(P.fitch_changes(tree, self.genes)).assign(prevalence=self.genes.mean())
        self.leafn = leaf_counts(self.ft)

    def draw_a(self, rng, n, replace=False):
        ids = self.params.index.to_numpy()
        replace = replace or n > len(ids)
        return rng.choice(ids, size=n, replace=replace)

    def map_of(self, gene: str, rng) -> Map:
        p = self.params.loc[gene]
        return stochastic_map(self.ft, self.genes[gene].to_numpy(), p.pi_ml, p.lambda_ml, rng)

    def random_clade(self, rng, frac):
        n = len(self.ft.leaves)
        ok = np.flatnonzero((self.leafn >= frac[0] * n) & (self.leafn <= frac[1] * n))
        return int(rng.choice(ok)) if len(ok) else int(rng.integers(1, len(self.ft.parent)))


def _sim_partner(sp: Species, a: str, rng, psi=0.0, cogain_p=0.0, mult=None, hard=None,
                 k=10.0, frac=(0.05, 0.35), tries=40):
    """Simulate B for real gene a; resample the map and donor until B's prevalence is 5-95%."""
    for _ in range(tries):
        amap = sp.map_of(a, rng)
        donor = sp.params.loc[rng.choice(sp.params.index)]
        rm, root_b, pi_b = None, None, donor.pi_ml
        if hard == "restricted":
            # lineage-restricted B: absent at the root, can only be gained inside 1-2 random
            # clades (5-35% of tips) chosen independently of A
            region = P.random_regions(sp.tree, 1, rng, lo=frac[0], hi=frac[1])[:, 0]
            rm, root_b = region.astype(float), 0
            share = region[sp.ft.leaves].mean() if region.any() else 1.0
            pi_b = float(np.clip(donor.pi_ml / max(share, 1e-3), 0.05, 0.95))
        elif hard == "clade_shift":
            rm = np.ones(len(sp.ft.parent)); rm[clade_nodes(sp.ft, sp.random_clade(rng, frac))] = k
        elif hard == "burst":
            top = int(rng.choice(amap.gain_nodes)) if len(amap.gain_nodes) else sp.random_clade(rng, frac)
            rm = np.ones(len(sp.ft.parent)); rm[clade_nodes(sp.ft, top)] = k
        b = simulate_on_map(sp.ft, amap, pi_b, donor.lambda_ml, psi, rng, cogain_p, rm, root_b)
        if 0.05 <= b.mean() <= 0.95:
            return b, amap, donor.name
    return None


def build_dataset(sp: Species, scenario: str, rng, design=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (traits tips x traits, pairs)."""
    d = (design or DEFAULT_DESIGN)[scenario]
    jobs = []           # (direction, truth, effect, stratum, kwargs)
    if scenario in ("plasmode", "joint"):
        for I in d["I"]:
            for sign in (1, -1):
                jobs += [(sign, sign, I, f"I={sign * I:+g}", {"I": sign * I})] * d["per_level"]
        jobs += [(0, 0, 0.0, "null", {"I": 0.0})] * d["null"]
    elif scenario == "cogain":
        for p in d["p"]:
            jobs += [(0, 0, 0.0, f"cogain p={p:g}", {"cogain_p": p})] * d["per_level"]
        jobs += [(0, 0, 0.0, "null", {})] * d["null"]
    elif scenario == "hardnull":
        jobs += [(0, 0, 0.0, "clade_shift", {"hard": "clade_shift"})] * d["clade_shift"]
        jobs += [(0, 0, 0.0, "burst", {"hard": "burst"})] * d["burst"]
        jobs += [(0, 0, 0.0, "restricted", {"hard": "restricted"})] * d["restricted"]
    else:
        raise ValueError(scenario)

    cols, rows = {}, []
    a_genes = sp.draw_a(rng, len(jobs))
    leaf_names = sp.ft.leaf_names
    for j, ((direction, truth, eff, stratum, kw), a) in enumerate(zip(jobs, a_genes)):
        if scenario == "joint":
            pa, pb = sp.params.loc[a], sp.params.loc[rng.choice(sp.params.index)]
            for _ in range(40):
                A, B = P.simulate_pairs(sp.tree, [pa.pi_ml], [pb.pi_ml], [pa.lambda_ml], [pb.lambda_ml],
                                        [kw["I"]], rng)
                if 0.05 <= A.mean() <= 0.95 and 0.05 <= B.mean() <= 0.95:
                    break
            t1, t2 = f"jA_{j}", f"jB_{j}"
            cols[t1], cols[t2] = A[:, 0], B[:, 0]
            n_changes, donor = np.nan, pb.name
        else:
            psi = 2 * kw.get("I", 0.0) * LN10
            got = _sim_partner(sp, a, rng, psi=psi, cogain_p=kw.get("cogain_p", 0.0),
                               hard=kw.get("hard"), k=d.get("k", 10.0), frac=d.get("clade_frac", (0.05, 0.35)))
            if got is None:
                continue
            b, amap, donor = got
            t1, t2 = a, f"{a}__b{j}"
            cols.setdefault(t1, sp.genes[a].to_numpy())
            cols[t2] = b
            n_changes = amap.n_changes
        rows.append({"trait1": t1, "trait2": t2, "direction": direction, "truth": truth,
                     "effect_size": eff, "stratum": stratum, "donor_gene": donor,
                     "a_map_changes": n_changes,
                     "a_fitch": int(sp.params.fitch.get(a, np.nan)) if scenario != "joint" else np.nan})
    X = pd.DataFrame(cols, index=pd.Index(leaf_names, name="tip")).astype(np.uint8)
    pairs = pd.DataFrame(rows)
    pairs.insert(0, "pair_id", pairs.trait1 + "|" + pairs.trait2)
    pairs["confounder"] = pairs.stratum.str.startswith("cogain")
    # evolutionary evidence behind a pair: A's minimum number of changes (Fitch)
    pairs["events_bin"] = pd.cut(pairs.a_fitch, [-1, 5, 20, np.inf], labels=["<=5", "6-20", ">20"]).astype(str)
    pairs["prev_trait1"] = X[pairs.trait1].mean().values
    pairs["prev_trait2"] = X[pairs.trait2].mean().values
    pairs["tip_log_or"] = [tip_log_or(X[a].values, X[b].values) for a, b in zip(pairs.trait1, pairs.trait2)]
    pairs["scenario"] = scenario
    return X, pairs
