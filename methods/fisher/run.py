#!/usr/bin/env python
"""Fisher's exact test on the 2x2 tip table: the no-phylogeny reference."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import fisher_exact

ap = argparse.ArgumentParser()
for a in ("--tree", "--traits", "--pairs", "--outdir"):
    ap.add_argument(a, required=True)
ap.add_argument("--threads", type=int, default=1)
a = ap.parse_args()

X = pd.read_csv(a.traits, index_col=0).astype(bool)
pairs = pd.read_csv(a.pairs)
rows = []
for t1, t2 in zip(pairs.trait1, pairs.trait2):
    x, y = X[t1].values, X[t2].values
    tab = [[np.sum(x & y), np.sum(x & ~y)], [np.sum(~x & y), np.sum(~x & ~y)]]
    odds, p = fisher_exact(tab)
    rows.append((t1, t2, p, 1 if tab[0][0] * tab[1][1] >= tab[0][1] * tab[1][0] else -1))
out = pd.DataFrame(rows, columns=["trait1", "trait2", "pvalue", "direction"])
out.insert(0, "variant", "fisher")
out.to_csv(Path(a.outdir) / "results.csv", index=False)
