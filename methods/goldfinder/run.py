#!/usr/bin/env python
"""Goldfinder, adapted from the SimPhyNI paper's scripts/runGOLDfinder.py.

goldfinder.py (installed at <env>/share/goldfinder by post_install.sh) is run once per score
with the paper's options: -c both -a 1.0 -pcor none -n --seed 42. With alpha = 1 and no
correction every testable pair is written to the *_significant_pairs.csv files, so the
association and dissociation files hold raw one-sided p-values for all pairs.

Goldfinder tests all pairs of its input; we keep the requested ones. Like the paper (and
Coinfinder), each pair takes the smaller of its association / dissociation p-values and that
test's sign (+1 / -1); a pair in neither file gets p = 1, direction 0.

Deviations from the paper (both for run time; see method.yaml notes):
- GENES_SIMULATED = 5,000 instead of the default 50,000 (-g). Goldfinder's null distribution
  scores all pairs of simulated genes, so its cost is quadratic in -g and independent of the
  number of input traits. On a 500-tip tree (CPU time): terminal ~1 min at 5,000 and ~4 min
  at 10,000; subsequent (the slowest) 0.7 / 3.5 / ~22 min at 2,000 / 4,000 / 10,000, i.e.
  ~9 CPU-h per run extrapolated at 50,000. 5,000 simulated genes still give 1.25e7 null
  pairs, far finer than the BH thresholds used.
- Because that cost is per run, traits are not split into the paper's 500-trait batches
  unless the trait set exceeds BATCH_TRAITS. Runs (score x batch) execute in parallel, one
  thread each.
"""
import argparse
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

SCORES = ["terminal", "simultaneous", "subsequent", "coinfinder"]
BATCH_TRAITS = 4000
GENES_SIMULATED = 5000
GOLDFINDER = Path(sys.prefix) / "share" / "goldfinder" / "goldfinder" / "goldfinder.py"

ap = argparse.ArgumentParser()
for a in ("--tree", "--traits", "--pairs", "--outdir"):
    ap.add_argument(a, required=True)
ap.add_argument("--threads", type=int, default=1)
a = ap.parse_args()

out = Path(a.outdir)
work = out / "work"
work.mkdir(parents=True, exist_ok=True)

X = pd.read_csv(a.traits, index_col=0)
X.index = X.index.astype(str)
X.columns = X.columns.astype(str)
pairs = pd.read_csv(a.pairs, dtype=str)

# Batches of pairs whose union of traits stays within BATCH_TRAITS.
batches, cur, cur_traits = [], [], set()
for t1, t2 in zip(pairs.trait1, pairs.trait2):
    new = {t1, t2} - cur_traits
    if cur and len(cur_traits) + len(new) > BATCH_TRAITS:
        batches.append((cur, cur_traits))
        cur, cur_traits = [], set()
        new = {t1, t2}
    cur.append((t1, t2))
    cur_traits |= new
if cur:
    batches.append((cur, cur_traits))

matrices = []
for b, (_, traits) in enumerate(batches):
    p = work / f"matrix_{b}.csv"
    X[[c for c in X.columns if c in traits]].T.to_csv(p)  # genes as rows, genomes as columns
    matrices.append(p)

env = dict(os.environ, NUMBA_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
           OPENBLAS_NUM_THREADS="1", MPLBACKEND="Agg")


def read_pairs(path):
    """{frozenset(g1, g2): raw p} from a *_significant_pairs.csv file."""
    if not path.exists() or path.stat().st_size == 0:
        return {}
    df = pd.read_csv(path, dtype={"Gene_1": str, "Gene_2": str})
    return {frozenset((g1, g2)): float(p)
            for g1, g2, p in zip(df.Gene_1, df.Gene_2, df["p-value unadj"])}


def run(job):
    score, b = job
    od = work / f"gf_{score}_{b}"
    cmd = [sys.executable, str(GOLDFINDER), "-i", str(matrices[b]), "-t", str(Path(a.tree).resolve()),
           "-f", "matrix", "-c", "both", "-s", score, "-o", str(od), "-a", "1.0", "-pcor", "none",
           "-n", "-vis", "no", "--seed", "42", "-g", str(GENES_SIMULATED)]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=work)
    (work / f"log_{score}_{b}.txt").write_text(proc.stdout[-20000:] + "\n" + proc.stderr[-20000:])
    if proc.returncode != 0:
        raise RuntimeError(f"goldfinder {score} batch {b} failed:\n{proc.stderr[-3000:]}")
    return (score, b, read_pairs(od / f"{score}_association_significant_pairs.csv"),
            read_pairs(od / f"{score}_dissociation_significant_pairs.csv"))


jobs = [(s, b) for s in SCORES for b in range(len(batches))]
with ThreadPoolExecutor(max_workers=max(1, a.threads)) as ex:
    done = list(ex.map(run, jobs))

rows = []
for score, b, assoc, dissoc in done:
    for t1, t2 in batches[b][0]:
        k = frozenset((t1, t2))
        pa, pd_ = assoc.get(k), dissoc.get(k)
        if pa is None and pd_ is None:
            rows.append((score, t1, t2, 1.0, 0))
        elif pd_ is None or (pa is not None and pa <= pd_):
            rows.append((score, t1, t2, pa, 1))
        else:
            rows.append((score, t1, t2, pd_, -1))
pd.DataFrame(rows, columns=["variant", "trait1", "trait2", "pvalue", "direction"]).to_csv(
    out / "results.csv", index=False)
