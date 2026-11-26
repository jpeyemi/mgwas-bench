#!/usr/bin/env python
"""SimPhyNI through its public CLI, as a user would run it."""
import argparse
import subprocess
from pathlib import Path

import pandas as pd

ap = argparse.ArgumentParser()
for a in ("--tree", "--traits", "--pairs", "--outdir"):
    ap.add_argument(a, required=True)
ap.add_argument("--threads", type=int, default=4)
a = ap.parse_args()
out = Path(a.outdir).resolve()
traits, tree = str(Path(a.traits).resolve()), str(Path(a.tree).resolve())

subprocess.run(["simphyni", "run", "-T", traits, "-t", tree, "-s", "bench",
                "-o", str(out / "simphyni"), "--temp-dir", str(out / "tmp"), "-c", str(a.threads),
                "--min-prev", "0", "--max-prev", "1", "--seed", "1"], check=True, cwd=out)

res = pd.read_csv(out / "simphyni" / "bench" / "simphyni_results_long.csv")
want = pd.read_csv(a.pairs)


def key(x, y):
    x, y = x.astype(str), y.astype(str)
    return x.where(x < y, y) + "|" + y.where(x < y, x)


res = res[key(res.T1, res.T2).isin(set(key(want.trait1, want.trait2)))]
pd.DataFrame({"variant": "simphyni", "trait1": res.T1, "trait2": res.T2,
              "pvalue": res.pval_naive, "direction": res.direction}).to_csv(out / "results.csv", index=False)
