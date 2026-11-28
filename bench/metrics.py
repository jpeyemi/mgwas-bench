"""Per-dataset metrics for one method's results on one labelled dataset.

Truth comes from ``pairs.truth`` (+1, -1, 0). A pair counts as a hit only if
it is truly associated *and* the method reports the right sign, so sign
errors count as false discoveries. Pairs a method did not return are scored as
p = 1 with no direction.

Metric families
  coverage     share of labelled pairs with a finite p-value
  calibration  on independent pairs: FPR at alpha, FPR / alpha, KS distance
               from Uniform(0,1), genomic-control lambda
  selection    BH (headline) q < 0.05 and BY q < 0.01 (the paper's rule) and
               q < 0.05: recall, observed FDP, number of calls
  ranking      average precision and recall at precision >= 0.95 (ordering by
               p), plus the paper's per-direction PR-AUC / ROC-AUC on signed
               -log10 p
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ALPHAS = (0.05, 0.01)
SELECTION = (("BH", "bh", 0.05), ("BY", "by", 0.01), ("BY", "by", 0.05))
CHI2_MEDIAN_1DF = 0.454936423119572


def adjust(p: np.ndarray, method: str) -> np.ndarray:
    """Benjamini-Hochberg ('bh') or Benjamini-Yekutieli ('by') adjusted p-values."""
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    c = np.sum(1.0 / np.arange(1, n + 1)) if method == "by" else 1.0
    q = p[order] * n * c / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(q, 1.0)
    return out


def _pr_curve(y: np.ndarray, score: np.ndarray):
    """Precision and recall at every distinct score threshold (descending)."""
    order = np.argsort(-score, kind="mergesort")
    s, y = score[order], y[order]
    last = np.r_[np.flatnonzero(np.diff(s)), len(s) - 1]   # end of each tie block
    tp = np.cumsum(y)[last]
    fp = (last + 1) - tp
    return tp / (tp + fp), tp / max(y.sum(), 1)


def average_precision(y, score) -> float:
    y, score = np.asarray(y, int), np.asarray(score, float)
    if y.sum() == 0:
        return np.nan
    prec, rec = _pr_curve(y, score)
    return float(np.sum(np.diff(np.r_[0.0, rec]) * prec))


def recall_at_precision(y, score, target=0.95) -> float:
    y, score = np.asarray(y, int), np.asarray(score, float)
    if y.sum() == 0:
        return np.nan
    prec, rec = _pr_curve(y, score)
    ok = prec >= target
    return float(rec[ok].max()) if ok.any() else 0.0


def roc_auc(y, score) -> float:
    y, score = np.asarray(y, int), np.asarray(score, float)
    n1, n0 = y.sum(), len(y) - y.sum()
    if n1 == 0 or n0 == 0:
        return np.nan
    r = pd.Series(score).rank().to_numpy()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def ks_uniform(p: np.ndarray) -> float:
    p = np.sort(np.asarray(p, float))
    n = len(p)
    if n == 0:
        return np.nan
    i = np.arange(1, n + 1)
    return float(max(np.max(i / n - p), np.max(p - (i - 1) / n)))


def lambda_gc(p: np.ndarray) -> float:
    from statistics import NormalDist
    p = np.clip(np.asarray(p, float), 1e-300, 1)
    if len(p) == 0:
        return np.nan
    z = np.array([NormalDist().inv_cdf(x / 2) for x in p])
    return float(np.median(z ** 2) / CHI2_MEDIAN_1DF)


def neglog10(p) -> np.ndarray:
    return -np.log10(np.clip(np.asarray(p, float), 1e-300, 1.0))


def align(pairs: pd.DataFrame, res: pd.DataFrame) -> pd.DataFrame:
    """Join a method's results onto the labelled pairs (order-insensitive)."""
    r = res.copy()
    swap = r.trait1.astype(str) > r.trait2.astype(str)
    r["k"] = np.where(swap, r.trait2 + "|" + r.trait1, r.trait1 + "|" + r.trait2)
    r = r.sort_values("pvalue").drop_duplicates("k")
    left = pairs.copy()
    sw = left.trait1 > left.trait2
    left["k"] = np.where(sw, left.trait2 + "|" + left.trait1, left.trait1 + "|" + left.trait2)
    m = left.merge(r[["k", "pvalue", "direction"]].rename(columns={"direction": "pred"}), on="k", how="left")
    m["found"] = np.isfinite(m.pvalue)
    m["pvalue"] = m.pvalue.where(m.found, 1.0).clip(0, 1)
    m["pred"] = m.pred.fillna(0).astype(int)
    return m.drop(columns="k")


def score(pairs: pd.DataFrame, res: pd.DataFrame, strata: str | None = "d_stratum") -> dict:
    m = align(pairs, res)
    p, truth, pred = m.pvalue.to_numpy(), m.truth.to_numpy(), m.pred.to_numpy()
    hit = (truth != 0) & (pred == truth)
    n_true = int((truth != 0).sum())
    # confounders (e.g. co-gained, physically linked genes) are not associated: calls on them
    # are false, but they are kept out of the calibration of the null
    conf = m["confounder"].to_numpy(bool) if "confounder" in m else np.zeros(len(m), bool)
    null = (truth == 0) & ~conf
    out = {"n_pairs": len(m), "n_true": n_true, "n_null": int(null.sum()),
           "n_confounder": int(conf.sum()), "coverage": float(m.found.mean())}

    # calibration on independent pairs
    pn = p[null]
    for a in ALPHAS:
        out[f"null_fpr@{a}"] = float(np.mean(pn < a)) if len(pn) else np.nan
        out[f"null_fpr_ratio@{a}"] = out[f"null_fpr@{a}"] / a
    out["null_ks"] = ks_uniform(pn)
    out["null_lambda_gc"] = lambda_gc(pn)

    # null FPR per null class (e.g. hard-null types), when the pairs carry strata
    if strata and strata in m:
        st = m[strata].to_numpy()
        for c in pd.unique(st[null]):
            g = null & (st == c)
            out[f"null_fpr@0.05[{c}]"] = float(np.mean(p[g] < 0.05))

    # confounders: share flagged (lower is better), overall and by the evolutionary evidence
    if conf.any():
        q_bh = adjust(p, "bh")
        groups = [("", conf)]
        if "events_bin" in m:
            groups += [(f"[{b}]", conf & (m.events_bin.to_numpy() == b)) for b in ("<=5", "6-20", ">20")]
        for tag, g in groups:
            out[f"confounder_fpr@0.05{tag}"] = float(np.mean(p[g] < 0.05)) if g.any() else np.nan
            out[f"confounder_bh@0.05{tag}"] = float(np.mean(q_bh[g] < 0.05)) if g.any() else np.nan

    # selection
    for name, meth, q in SELECTION:
        called = adjust(p, meth) < q
        tp = int((called & hit).sum())
        nc = int(called.sum())
        tag = f"{name}@{q}"
        out[f"calls_{tag}"] = nc
        out[f"false_calls_{tag}"] = nc - tp
        out[f"fdp_{tag}"] = (nc - tp) / nc if nc else 0.0
        out[f"recall_{tag}"] = tp / n_true if n_true else np.nan
        if strata and strata in m and n_true:
            for s, g in m[truth != 0].groupby(strata):
                idx = g.index.to_numpy()
                out[f"recall_{tag}[{s}]"] = float((called[idx] & hit[idx]).mean())

    # ranking
    lp = neglog10(p)
    out["avg_precision"] = average_precision(hit, lp)
    out["recall@prec0.95"] = recall_at_precision(hit, lp)
    for d, nm in ((1, "pos"), (-1, "neg")):
        y = (truth == d).astype(int)
        signed = np.where(pred == d, lp, -lp)
        out[f"pr_auc_{nm}"] = average_precision(y, signed)
        out[f"roc_auc_{nm}"] = roc_auc(y, signed)
    out["sign_error_rate"] = (float((((truth != 0) & (pred == -truth)) & (p < 0.05)).sum()
                                    / max(((truth != 0) & (p < 0.05)).sum(), 1)) if n_true else np.nan)
    return out
