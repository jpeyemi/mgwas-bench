#!/usr/bin/env python
"""FaST-LMM as run through pyseer (--lmm), adapted from the SimPhyNI paper's
scripts/runFastLMM.py and scripts/phylogeny_distance.py.

Kinship: the phylogenetic var-covar matrix C (C[i, j] = root-to-MRCA(i, j) path
length), i.e. what pyseer's ``phylogeny_distance.py --lmm`` writes. It is computed
here with a tips x edges incidence product, which gives the same matrix as
dendropy's ``pdm.mrca(i, j).distance_from_root()`` loop in that script, much faster.

Each trait that occurs in a pair is run once as the phenotype, with its partners
as presence/absence "genes". So every pair is tested in both orientations, and,
as in the paper's load_fastlmm, the orientation with the smaller lrt-pvalue is
kept for each unordered pair.

Direction: sign of pyseer's beta in the kept orientation (+1 if beta > 0, else -1),
as in the paper's load_fastlmm.

Speed: the paper spawned the pyseer CLI once per phenotype. Here a pool of worker
processes imports pyseer once and calls ``pyseer.__main__.main()`` per phenotype
with the same argument list (pyseer --phenotypes P --pres G --similarity C --lmm),
capturing its stdout: same code path, without ~2 s of start-up per call.

Deviation from the paper: the paper wrote the phenotype file without a header,
so pyseer (which reads a header line) silently dropped the first tip. Here the
file has a header, so every tip is analysed.
"""
import argparse
import contextlib
import io
import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

# Parallelism is across worker processes, so BLAS must be single-threaded. Set before numpy is
# imported: on Linux the workers are forked and inherit an already-initialised BLAS thread pool
# (with $OMP_NUM_THREADS threads each), which oversubscribed the CPUs ~200x on Sherlock.
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[_v] = "1"

import dendropy
import numpy as np
import pandas as pd


# -------------------------------------------------------------- kinship (C)
def phylo_C(path: str) -> pd.DataFrame:
    tree = dendropy.Tree.get(path=path, schema="newick", preserve_underscores=True)
    leaves = tree.leaf_nodes()
    idx = {id(n): i for i, n in enumerate(leaves)}
    edges = [n for n in tree.preorder_node_iter() if n.parent_node is not None]
    B = np.zeros((len(leaves), len(edges)))
    for j, n in enumerate(edges):
        for lf in n.leaf_iter():
            B[idx[id(lf)], j] = 1.0
    w = np.array([n.edge.length or 0.0 for n in edges])
    labels = [n.taxon.label for n in leaves]
    return pd.DataFrame((B * w) @ B.T, index=labels, columns=labels)


# ----------------------------------------------------------- per-phenotype
def _init(traits_csv, kin, workdir):
    global X, KIN, WORK, pyseer_main
    X = pd.read_csv(traits_csv, index_col=0)
    X.index = X.index.astype(str)
    X.index.name = "samples"
    KIN, WORK = kin, workdir
    from pyseer.__main__ import main as pyseer_main


def run_pheno(job):
    ph, partners = job
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        pf, gf = Path(tmp) / "pheno.tsv", Path(tmp) / "pres.tsv"
        X[[ph]].to_csv(pf, sep="\t")
        g = X[partners].T
        g.index.name = "Gene"
        g.to_csv(gf, sep="\t")
        argv = ["pyseer", "--phenotypes", str(pf), "--pres", str(gf), "--similarity", KIN,
                "--lmm", "--cpu", "1"]
        out, err = io.StringIO(), io.StringIO()
        old = sys.argv
        sys.argv = argv
        code = 0
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                pyseer_main()
        except SystemExit as e:
            code = e.code or 0
        except Exception as e:      # noqa: BLE001
            code = repr(e)
        finally:
            sys.argv = old
    if code:
        return ph, None, f"{code}: {err.getvalue()[-300:]}"
    txt = out.getvalue()
    if not txt.strip():
        return ph, None, "no output"
    df = pd.read_csv(io.StringIO(txt), sep="\t", dtype={"variant": str})
    return ph, df[["variant", "beta", "lrt-pvalue"]], None


def main():
    ap = argparse.ArgumentParser()
    for o in ("--tree", "--traits", "--pairs", "--outdir"):
        ap.add_argument(o, required=True)
    ap.add_argument("--threads", type=int, default=1)
    a = ap.parse_args()
    out = Path(a.outdir)
    pairs = pd.read_csv(a.pairs, dtype=str)

    work = out / "work"
    work.mkdir(exist_ok=True)
    kin = work / "phylogeny_similarity.tsv"
    phylo_C(a.tree).to_csv(kin, sep="\t")

    partners: dict[str, list[str]] = {}
    for t1, t2 in zip(pairs.trait1, pairs.trait2):
        partners.setdefault(t1, []).append(t2)
        partners.setdefault(t2, []).append(t1)

    # one BLAS thread per worker (spawned workers inherit this before importing numpy)
    for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[v] = "1"
    best: dict[frozenset, tuple[float, float]] = {}     # unordered pair -> (p, beta)
    with ProcessPoolExecutor(max(1, a.threads), initializer=_init,
                             initargs=(a.traits, str(kin), str(work))) as ex:
        for ph, df, err in ex.map(run_pheno, list(partners.items()), chunksize=4):
            if df is None:
                print(f"pyseer failed for phenotype {ph}: {err}", flush=True)
                continue
            for v, beta, p in zip(df["variant"], df["beta"], df["lrt-pvalue"]):
                if not np.isfinite(p):
                    continue
                k = frozenset((ph, v))
                if k not in best or p < best[k][0]:
                    best[k] = (float(p), float(beta))

    rows = []
    for t1, t2 in zip(pairs.trait1, pairs.trait2):
        k = frozenset((t1, t2))
        if k in best:
            p, beta = best[k]
            rows.append(("pyseer", t1, t2, p, 1 if beta > 0 else -1))
    pd.DataFrame(rows, columns=["variant", "trait1", "trait2", "pvalue", "direction"]).to_csv(
        out / "results.csv", index=False)


if __name__ == "__main__":
    main()
