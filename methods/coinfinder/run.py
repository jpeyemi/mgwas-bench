#!/usr/bin/env python
"""Coinfinder, adapted from the SimPhyNI paper's scripts/runCoinfinder.py.

Coinfinder is run twice, all-vs-all on the given traits: -a (association, direction +1)
and -d (dissociation, direction -1), each with -n (no multiple-testing correction).
As in the paper, each pair gets the smaller of the two p-values and that run's sign;
pairs reported by neither run (coinfinder only writes pairs with p <= its default
significance level, 0.05) get p = 1 and direction 0.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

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

# Long (edge) format: "trait<TAB>tip" for every present cell.
present = X.stack()
present = present[present == 1]
with open(work / "edges.tsv", "w") as f:
    for tip, trait in present.index:
        f.write(f"{trait}\t{tip}\n")

# Coinfinder fails on zero-length branches; replace them with a small epsilon (as the paper).
nwk = Path(a.tree).read_text()
nwk = re.sub(r":0(?:\.0*)?(?=[,);])", ":1e-6", nwk)
(work / "tree.nwk").write_text(nwk)


# Use the env's own coinfinder/Rscript (cwd changes below, so PATH entries must be absolute).
BIN = Path(sys.prefix) / "bin"
ENV = dict(os.environ, PATH=f"{BIN}{os.pathsep}{os.environ.get('PATH', '')}")


def run(flag, name):
    prefix = work / name
    cmd = [str(BIN / "coinfinder"), "-i", str(work / "edges.tsv"), "-p", str(work / "tree.nwk"), flag,
           "-o", str(prefix), "-n", "-x", str(a.threads)]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=work, env=ENV)
    sys.stdout.write(proc.stdout[-5000:])
    sys.stderr.write(proc.stderr[-5000:])
    if proc.returncode != 0:
        sys.exit(f"coinfinder {flag} failed with exit code {proc.returncode}")
    p = Path(f"{prefix}_pairs.tsv")
    if not p.exists() or p.stat().st_size == 0:
        return {}
    df = pd.read_csv(p, sep="\t", dtype={"Source": str, "Target": str})
    return {frozenset((s, t)): float(pv) for s, t, pv in zip(df.Source, df.Target, df.p)}


assoc = run("-a", "assoc")
dissoc = run("-d", "dissoc")

rows = []
for t1, t2 in zip(pairs.trait1, pairs.trait2):
    k = frozenset((t1, t2))
    pa, pd_ = assoc.get(k), dissoc.get(k)
    if pa is None and pd_ is None:
        rows.append((t1, t2, 1.0, 0))
    elif pd_ is None or (pa is not None and pa <= pd_):
        rows.append((t1, t2, pa, 1))
    else:
        rows.append((t1, t2, pd_, -1))
res = pd.DataFrame(rows, columns=["trait1", "trait2", "pvalue", "direction"])
res.insert(0, "variant", "coinfinder")
res.to_csv(out / "results.csv", index=False)
