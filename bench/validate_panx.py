"""Realism checks for the PanX semi-synthetic tiers: do synthetic partner genes look like real
genes? Writes docs/generator_validation.md. Run: python -m bench.validate_panx"""
from __future__ import annotations

import numpy as np
import pandas as pd
from ete3 import Tree

from . import data as D
from . import phylosim as P
from . import plasmode as PM

PCT = [10, 25, 50, 75, 90]


def clumping(tree: Tree, X: pd.DataFrame) -> np.ndarray:
    """Fitch changes per minority-state tip: ~0 = one clade, 1 = maximally scattered."""
    f = P.fitch_changes(tree, X).to_numpy()
    p = X.mean().to_numpy()
    return f / (np.minimum(p, 1 - p) * len(X))


def species_report(sp_name: str, rng) -> dict:
    sdir = D.DATA / "panx" / sp_name
    tree = Tree(str(sdir / "tree.nwk"), 1)
    real = D.read_traits(sdir / "source" / "genes.parquet")
    out = {"species": sp_name, "tips": len(real), "genes": real.shape[1]}
    sample = real.sample(n=min(1000, real.shape[1]), axis=1, random_state=1)
    out["real"] = clumping(tree, sample)
    for sc, strata in (("plasmode", ["null"]), ("hardnull", ["clade_shift", "burst", "restricted"])):
        pairs = pd.read_parquet(sdir / sc / "pairs.parquet")
        X = D.read_traits(sdir / sc / "traits.parquet")
        for st in strata:
            b = pairs.loc[pairs.stratum == st, "trait2"]
            out[f"{sc}:{st}"] = clumping(tree, X[b])
            if st == "null":
                out["null_lor"] = pairs.loc[pairs.stratum == "null", "tip_log_or"].to_numpy()
    a = rng.choice(real.columns, 500); b = rng.choice(real.columns, 500)
    out["realreal_lor"] = np.array([PM.tip_log_or(real[x].values, real[y].values) for x, y in zip(a, b) if x != y])
    return out


def main():
    rng = np.random.default_rng(0)
    species = D.load_tiers()["panx-plasmode"]["species"]
    reps = [species_report(s, rng) for s in species]
    q = lambda x: " / ".join(f"{v:.2f}" for v in np.percentile(x, PCT))
    lines = ["# Generator validation (PanX tiers)", "",
             "Clumping = Fitch changes per minority-state tip (≈0: confined to one clade; 1: maximally "
             "scattered). Percentiles 10 / 25 / 50 / 75 / 90. `real` is a random sample of the species' "
             "accessory genes; the synthetic rows are partner genes (trait B) from each class.", ""]
    for r in reps:
        lines += [f"## {r['species'].replace('_', ' ')} ({r['tips']} tips, {r['genes']} accessory genes)", "",
                  "| genes | clumping (10/25/50/75/90) |", "|---|---|",
                  f"| real | {q(r['real'])} |"]
        for k in ("plasmode:null", "hardnull:clade_shift", "hardnull:burst", "hardnull:restricted"):
            lines.append(f"| synthetic {k} | {q(r[k])} |")
        lines += ["", f"Tip log odds ratio, plasmode null pairs: {q(r['null_lor'])}; random real × real "
                  f"pairs: {q(r['realreal_lor'])}.", ""]
    allr = lambda k: np.concatenate([r[k] for r in reps])
    lines = lines[:4] + ["## All species pooled", "", "| genes | clumping (10/25/50/75/90) |", "|---|---|",
                         f"| real | {q(allr('real'))} |"] + \
        [f"| synthetic {k} | {q(allr(k))} |" for k in ("plasmode:null", "hardnull:clade_shift",
                                                     "hardnull:burst", "hardnull:restricted")] + \
        ["", f"Tip log odds ratio: plasmode null {q(allr('null_lor'))}; real × real {q(allr('realreal_lor'))}.", ""] + lines[4:]
    (D.REPO / "docs").mkdir(exist_ok=True)
    (D.REPO / "docs" / "generator_validation.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:14]))


if __name__ == "__main__":
    main()
