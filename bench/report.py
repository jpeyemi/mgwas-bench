"""Aggregate per-dataset scores and build the results site and RESULTS.md."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import methods as MM

SITE = MM.REPO / "site"
BUILD = SITE / "_build"
TIER_ORDER = ["full", "panx-plasmode", "panx-cogain", "panx-hardnull", "panx-joint", "quick", "smoke"]

# null FPR at alpha = 0.05, as a multiple of alpha
CALIBRATION = ((1.5, "good", "Calibrated"), (3.0, "warning", "Inflated"), (np.inf, "critical", "Miscalibrated"))


def load_scores(tiers=None) -> pd.DataFrame:
    frames = [pd.read_csv(p) for p in sorted((MM.RESULTS / "scores").glob("*/*.csv"))]
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["version"] = df.version.astype(str)
    return df[df.tier.isin(tiers)] if tiers else df


def _version_key(v: str):
    try:
        from packaging.version import Version
        return (0, Version(v))
    except Exception:
        return (1, v)


def short_version(v: str) -> str:
    """Commit-pinned versions are shown as 12-character SHAs."""
    return v[:12] if len(v) > 12 and all(c in "0123456789abcdef" for c in v) else v


def recall_by_strength(assoc: pd.DataFrame) -> dict:
    """Recall (BH q < 0.05) at each planted strength, as columns recall_at[<strength>].

    Paper tiers plant one effect size per dataset: mean recall over the datasets at that size.
    PanX tiers plant every strength in each dataset (strata I=+v and I=-v, equal numbers): the
    mean of the two signs is the recall at |I| = v.
    """
    out = {}
    if assoc.empty:
        return out
    signed = [c for c in assoc.columns if c.startswith("recall_BH@0.05[I=") and assoc[c].notna().any()]
    if signed:
        levels = sorted({abs(float(c.split("=")[1].rstrip("]"))) for c in signed})
        for v in levels:
            cols = [c for c in signed if abs(float(c.split("=")[1].rstrip("]"))) == v]
            out[f"recall_at[{v:g}]"] = float(assoc[cols].mean(axis=1).mean())
    else:
        for v, g in assoc.groupby("effect_size"):
            out[f"recall_at[{v:g}]"] = float(g["recall_BH@0.05"].mean())
    return out


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """One row per (tier, method, variant, version)."""
    rows = []
    for (tier, method, variant, version), g in df.groupby(["tier", "method", "variant", "version"]):
        ok = g[g.status == "ok"]
        assoc = ok[ok.effect_size > 0]
        r = {"tier": tier, "method": method, "variant": variant, "version": short_version(version),
             "label": g.label.iloc[0], "n_datasets": g.dataset.nunique(),
             "n_failed": int((g.status != "ok").sum()), "date": g.date.max()}
        for sel in ("BH@0.05", "BY@0.01"):
            r[f"recall_{sel}"] = assoc[f"recall_{sel}"].mean() if len(assoc) else np.nan
            calls = ok[f"calls_{sel}"].sum() if len(ok) else 0
            r[f"fdp_{sel}"] = ok[f"false_calls_{sel}"].sum() / calls if calls else 0.0
            r[f"false_calls_null_{sel}"] = int(ok.loc[ok.effect_size == 0, f"false_calls_{sel}"].sum()) if len(ok) else 0
        for c in ("avg_precision", "recall@prec0.95", "pr_auc_pos", "pr_auc_neg", "roc_auc_pos", "roc_auc_neg"):
            r[c] = assoc[c].mean() if len(assoc) else np.nan
        r.update(recall_by_strength(assoc))
        # confounder (co-gain) and per-class null rates: mean over datasets
        for c in [c for c in g.columns if c.startswith(("confounder_", "null_fpr@0.05["))]:
            r[c] = ok[c].mean() if len(ok) else np.nan
        if len(ok):
            w = ok.n_null
            for c in ("null_fpr@0.05", "null_fpr@0.01"):
                r[c] = float(np.average(ok[c], weights=w))
            r["null_ks"] = ok.null_ks.mean()
            r["null_lambda_gc"] = ok.null_lambda_gc.median()
            r["coverage"] = ok.coverage.mean()
        r["wall_s_median"] = g.wall_s.median()
        r["max_rss_mb"] = g.max_rss_mb.max()
        ratio = r.get("null_fpr@0.05", np.nan) / 0.05
        for lim, status, text in CALIBRATION:
            if ratio <= lim:
                r["calibration"], r["calibration_label"] = status, text
                break
        else:
            r["calibration"], r["calibration_label"] = "unknown", "No data"
        rows.append(r)
    return pd.DataFrame(rows)


def by_effect(df: pd.DataFrame) -> pd.DataFrame:
    ok = df[df.status == "ok"].assign(version=df.version.map(short_version))
    cols = ["recall_BH@0.05", "fdp_BH@0.05", "avg_precision", "null_fpr@0.05"]
    return ok.groupby(["tier", "method", "variant", "version", "label", "effect_size"])[cols].mean().reset_index()


def by_stratum(df: pd.DataFrame) -> pd.DataFrame:
    ok = df[(df.status == "ok") & (df.effect_size > 0)].assign(version=df.version.map(short_version))
    cols = [c for c in ok.columns if c.startswith("recall_BH@0.05[")]
    out = ok.groupby(["tier", "method", "variant", "version", "label"])[cols].mean().reset_index()
    return out.rename(columns={c: c.split("[")[1].rstrip("]") for c in cols})


def latest(summary: pd.DataFrame) -> pd.DataFrame:
    """Leaderboard rows: the most recent version of each method in each tier."""
    keep = []
    for (tier, method), g in summary.groupby(["tier", "method"]):
        v = max(g.version.unique(), key=_version_key)
        keep.append(g[g.version == v])
    return pd.concat(keep) if keep else summary


def _fmt(x, pct=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    return f"{100 * x:.1f}%" if pct else f"{x:.3g}"


def results_md(summary: pd.DataFrame) -> str:
    lines = ["# Results", "",
             f"_Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by `python -m bench report`. "
             "Interactive version: the GitHub Pages site built from this repo._", ""]
    lead = latest(summary)
    for tier in [t for t in TIER_ORDER if t in set(lead.tier)]:
        t = lead[lead.tier == tier]
        # all-null tiers (e.g. hard nulls) have no average precision: rank by FPR instead
        t = (t.sort_values("null_fpr@0.05") if t.avg_precision.isna().all()
             else t.sort_values("avg_precision", ascending=False, na_position="last"))
        if "confounder_bh@0.05" in t and t["confounder_bh@0.05"].notna().any():
            # co-gain tier: physically linked pairs are confounders; flagging them is an error
            t = t.sort_values("confounder_bh@0.05")
            lines += [f"## Tier `{tier}`", "",
                      "Ranked by the share of co-gained (physically linked) pairs flagged at BH q < 0.05. "
                      "Lower is better: co-location is a confounder, not evidence of epistasis.", "",
                      "| Rank | Method | Version | Co-gained pairs flagged (BH q < 0.05) | Flagged, A with ≤ 5 events | "
                      "Flagged at p < 0.05 | FPR (independent pairs) | Calibration |", "|---|---|---|---|---|---|---|---|"]
            for k, (_, r) in enumerate(t.iterrows(), 1):
                lines.append(f"| {k} | {r.label} | {r.version} | {_fmt(r['confounder_bh@0.05'], True)} | "
                             f"{_fmt(r.get('confounder_bh@0.05[<=5]'), True)} | {_fmt(r['confounder_fpr@0.05'], True)} | "
                             f"{_fmt(r.get('null_fpr@0.05'), True)} | {r.calibration_label} |")
            lines.append("")
            continue
        # recall at each planted strength (effect size, or |I| in the PanX tiers)
        sc = sorted([c for c in t.columns if c.startswith("recall_at[") and t[c].notna().any()],
                    key=lambda c: float(c[10:-1]))
        what = "\\|I\\| =" if tier.startswith("panx") else "effect"
        lines += [f"## Tier `{tier}`", "",
                  "| Rank | Method | Version | Average precision | FPR (null pairs, p < 0.05) | Recall (BH q < 0.05) | "
                  + "".join(f"Recall at {what} {c[10:-1]} | " for c in sc) + "Calibration |",
                  "|---|---|---|---|---|---|" + "---|" * len(sc) + "---|"]
        for k, (_, r) in enumerate(t.iterrows(), 1):
            lines.append(
                f"| {k} | {r.label} | {r.version} | {_fmt(r.avg_precision)} | {_fmt(r.get('null_fpr@0.05'), True)} | "
                f"{_fmt(r['recall_BH@0.05'], True)} | " + "".join(f"{_fmt(r[c], True)} | " for c in sc)
                + f"{r.calibration_label} |")
        classes = [c for c in t.columns if c.startswith("null_fpr@0.05[") and t[c].notna().any()]
        if t.avg_precision.isna().all() and classes:
            lines += ["", "FPR by null class (p < 0.05):", "",
                      "| Method | " + " | ".join(c[14:-1].replace("_", " ") for c in classes) + " |",
                      "|---" * (len(classes) + 1) + "|"]
            for _, r in t.iterrows():
                lines.append(f"| {r.label} | " + " | ".join(_fmt(r[c], True) for c in classes) + " |")
        lines.append("")
    lines += ["Methods are ranked by **average precision**: the area under the precision-recall curve "
              "when pairs are ordered by p-value, averaged over datasets with a planted effect. A pair counts as a "
              "hit only if it is truly associated and the sign is right. **FPR** is the share of independent pairs "
              "with p < 0.05, pooled over all datasets (a calibrated test gives 5%). **Recall** is the share of "
              "planted pairs called at Benjamini-Hochberg q < 0.05. **Calibration** compares the FPR with "
              "α = 0.05: up to 1.5× α is Calibrated, up to 3× is Inflated, and anything above that is Miscalibrated. "
              "All other metrics are in the per-dataset score files; see [METRICS.md](METRICS.md).", ""]
    return "\n".join(lines)


def _records(df: pd.DataFrame) -> list:
    return json.loads(df.replace({np.nan: None}).to_json(orient="records"))


def build(tiers=None) -> None:
    df = load_scores()
    if df.empty:
        print("no scores found under results/scores/")
        return
    summary = summarize(df)
    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / "data").mkdir(exist_ok=True)
    df.to_csv(BUILD / "data" / "scores_per_dataset.csv", index=False)
    summary.to_csv(BUILD / "data" / "summary.csv", index=False)
    payload = {
        "generated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "tiers": [t for t in TIER_ORDER if t in set(summary.tier)],
        "summary": _records(summary),
        "latest": _records(latest(summary)),
        "by_effect": _records(by_effect(df)),
        "by_stratum": _records(by_stratum(df)),
        "methods": {n: {"label": m.label, "upstream": m.upstream, "notes": m.notes}
                    for n in MM.all_methods() for m in [MM.Method.load(n)]},
    }
    html = (SITE / "template.html").read_text().replace("/*__DATA__*/null", json.dumps(payload))
    (BUILD / "index.html").write_text(html)
    (MM.REPO / "RESULTS.md").write_text(results_md(summary))
    print(f"wrote {BUILD / 'index.html'} and RESULTS.md ({len(summary)} method-version rows)")
