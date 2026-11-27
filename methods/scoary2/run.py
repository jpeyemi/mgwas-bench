#!/usr/bin/env python
"""Scoary2 on the requested trait pairs, adapted from the SimPhyNI paper's
scripts/runScoary.py.

As in the paper, each pair is a separate Scoary2 run: trait1 is the phenotype
(traits file) and trait2 the single "gene" (genes file, gene-count:, format), with
--n-permut 1000 and the tree passed as --newicktree; everything else is the
Scoary2 default (multiple_testing bonferroni:0.999, pairwise comparisons on).
The paper called the scoary2 CLI once per pair; here each worker process imports
scoary once and calls scoary.scoary() per pair, which is the same code path
without ~3 s of import/JIT start-up per pair.

p-value: Scoary2's empirical_p (label-switching permutation p of the pairwise
comparisons), which is what the paper's evaluate_methods.py thresholded for the
headline "Scoary" result. (The paper ranked by fq*ep for its AUCs and used
fisher_p for its "Fisher's" row; neither is reported here since the benchmark
scores one p-value per variant and Fisher's exact is its own method.)

Direction: from Scoary2's odds_ratio of the tip 2x2 table, as in the paper's
load_scoary: +1 if odds_ratio > 1 else -1 (an undefined/NaN odds ratio gives -1,
matching the paper).

Pairs for which Scoary2 writes no result (e.g. a constant trait) are omitted and
so scored as p = 1.
"""
import argparse
import glob
import os
import shutil
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

N_PERMUT = 1000


def _init(traits_csv, tree, workdir):
    global scoary, X, TREE, WORK
    import logging
    # Scoary2 prints a banner and progress bars per call; silence the workers
    # (concurrent multibyte output also garbles the captured log).
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, 1)
    os.dup2(devnull, 2)
    from scoary import scoary
    logging.disable(logging.WARNING)
    X = pd.read_csv(traits_csv, index_col=0)
    X.index = X.index.astype(str)
    TREE, WORK = tree, workdir


def run_pair(job):
    i, t1, t2 = job
    d = Path(tempfile.mkdtemp(dir=WORK, prefix=f"p{i}_"))
    try:
        X[[t1]].to_csv(d / "t1.csv")             # phenotype
        X[[t2]].T.to_csv(d / "t2.csv")           # one "gene" per row
        try:
            scoary(genes=str(d / "t2.csv"), traits=str(d / "t1.csv"), outdir=str(d / "out"),
                   gene_data_type="gene-count:,", n_permut=N_PERMUT, newicktree=TREE, n_cpus=1,
                   random_state=42)   # fixed seed for reproducible permutations (paper: unseeded)
        except (Exception, SystemExit) as e:   # scoary exits when nothing passes filters
            return ("failed", t1, t2, repr(e))
        res = glob.glob(str(d / "out" / "traits" / "*" / "result.tsv"))
        if not res:
            return None
        r = pd.read_csv(res[0], sep="\t").iloc[0]
        # empirical_p is absent when Scoary2 skips the permutation step (the paper
        # concatenated these rows, giving NaN, then fillna(1.0))
        return (t1, t2, r.get("empirical_p", float("nan")), r["odds_ratio"])
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    for o in ("--tree", "--traits", "--pairs", "--outdir"):
        ap.add_argument(o, required=True)
    ap.add_argument("--threads", type=int, default=1)
    a = ap.parse_args()
    pairs = pd.read_csv(a.pairs, dtype=str)
    work = Path(a.outdir) / "work"
    work.mkdir(exist_ok=True)
    # Scoary2 opens an SQLite key-value store at import, by default ~/.cache/keyvaluestore.db.
    # Shared by concurrent runs (and on NFS on clusters) it locks up ("database is locked") and
    # every worker dies; give each run its own store in the work directory instead.
    os.environ["KEY_VALUE_STORE_DB"] = str(work / "keyvaluestore.db")
    jobs = [(i, t1, t2) for i, (t1, t2) in enumerate(zip(pairs.trait1, pairs.trait2))]
    with ProcessPoolExecutor(max(1, a.threads), initializer=_init,
                             initargs=(a.traits, a.tree, str(work))) as ex:
        rows = [r for r in ex.map(run_pair, jobs, chunksize=4) if r is not None]
    for r in rows:
        if r[0] == "failed":
            print(f"scoary2 failed for {r[1]},{r[2]}: {r[3]}", flush=True)
    rows = [r for r in rows if r[0] != "failed"]

    out = pd.DataFrame(rows, columns=["trait1", "trait2", "pvalue", "odds_ratio"])
    out["pvalue"] = out["pvalue"].fillna(1.0)          # paper: empirical_p.fillna(1.0)
    out["direction"] = [1 if o > 1 else -1 for o in out.odds_ratio.astype(float)]
    out.insert(0, "variant", "scoary2")
    out[["variant", "trait1", "trait2", "pvalue", "direction"]].to_csv(
        Path(a.outdir) / "results.csv", index=False)


if __name__ == "__main__":
    main()
