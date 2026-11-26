#!/usr/bin/env python
"""SpydrPick (mutual information) on binary traits, adapted from the SimPhyNI paper's
scripts/runSpydrPick.py.

Traits become FASTA columns (0 -> A, 1 -> T, missing -> N). SpydrPick is run with
--no-filter-alignment, --maf-threshold 0, --no-aracne and --mi-values set to all
pairs, so it reports the raw MI of every trait pair. The p-value of a test pair is
its empirical upper-tail rank in the MI distribution over all trait pairs in the
input, as in the paper.

Background distribution: the paper fed all 7,200 traits of a dataset, so the
background was ~26M pairs. Here the input holds only the traits in the requested
pairs, so the background is all pairs among those traits (still dominated by
unrelated cross-pairs).

Direction: SpydrPick (MI) is unsigned. As in the paper, the sign comes from the
log odds ratio of the tip 2x2 table (+1 if > 0, else -1). Like the paper, an
undefined LOR (a zero cell) is reported as -1.
"""
import argparse
import glob
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
for a in ("--tree", "--traits", "--pairs", "--outdir"):
    ap.add_argument(a, required=True)
ap.add_argument("--threads", type=int, default=1)
a = ap.parse_args()

X = pd.read_csv(a.traits, index_col=0)
pairs = pd.read_csv(a.pairs, dtype=str)
cols = [str(c) for c in X.columns]
pos = {c: i + 1 for i, c in enumerate(cols)}      # SpydrPick positions are 1-based
n_total_pairs = len(cols) * (len(cols) - 1) // 2


def lor(x, y):
    n11 = np.sum((x == 1) & (y == 1)); n10 = np.sum((x == 1) & (y == 0))
    n01 = np.sum((x == 0) & (y == 1)); n00 = np.sum((x == 0) & (y == 0))
    if min(n11, n10, n01, n00) == 0:
        return 0.0
    return float(np.log(n11 * n00 / (n10 * n01)))


with tempfile.TemporaryDirectory() as tmp:
    fasta = Path(tmp) / "traits.fasta"
    lut = np.array(["A", "T"])
    V = X.to_numpy()
    with open(fasta, "w") as f:
        for tip, row in zip(X.index, V):
            seq = "".join("N" if not np.isfinite(v) else lut[int(v)] for v in row)
            f.write(f">{tip}\n{seq}\n")
    cmd = ["SpydrPick", str(fasta), "-v", "--no-filter-alignment", "--mi-values", str(n_total_pairs),
           "--maf-threshold", "0", "--no-aracne", "-t", str(a.threads)]
    r = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True)
    print(r.stdout[-2000:]); print(r.stderr[-2000:])
    if r.returncode != 0:
        raise SystemExit(f"SpydrPick failed ({r.returncode})")
    edges = glob.glob(str(Path(tmp) / "*.spydrpick_couplings.*edges"))
    if not edges:
        raise SystemExit("SpydrPick edges output not found")
    # columns: pos1 pos2 genome_distance ARACNE MI
    e = pd.read_csv(edges[0], sep=r"\s+", header=None, comment="#", usecols=[0, 1, 4],
                    names=["p1", "p2", "mi"])

lo, hi = np.minimum(e.p1, e.p2).to_numpy(), np.maximum(e.p1, e.p2).to_numpy()
mi_of = dict(zip(zip(lo, hi), e.mi.to_numpy()))
all_mi = np.sort(e.mi.to_numpy())
n = len(all_mi)
print(f"SpydrPick: {n} pairs computed (expected {n_total_pairs})")

rows = []
for t1, t2 in zip(pairs.trait1, pairs.trait2):
    key = (min(pos[t1], pos[t2]), max(pos[t1], pos[t2]))
    mi = mi_of.get(key, np.nan)
    if np.isnan(mi) or n == 0:
        rows.append((t1, t2, 1.0, 0))           # paper: p = 1, no direction
        continue
    p = (n - np.searchsorted(all_mi, mi, side="left")) / n   # share of MI >= observed
    d = 1 if lor(X[t1].to_numpy(), X[t2].to_numpy()) > 0 else -1
    rows.append((t1, t2, p, d))

out = pd.DataFrame(rows, columns=["trait1", "trait2", "pvalue", "direction"])
out.insert(0, "variant", "spydrpick")
out.to_csv(Path(a.outdir) / "results.csv", index=False)
