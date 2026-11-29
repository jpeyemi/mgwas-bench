"""Build the PanX semi-synthetic tiers (see bench/plasmode.py and docs/GENERATOR.md).

Layout:
    data/panx/<Species>/tree.nwk                 PanX strain tree (midpoint-rooted, <= 500 tips)
    data/panx/<Species>/source/genes.parquet     real accessory genes (5-95 %), bit-packed
    data/panx/<Species>/source/genes_meta.csv    PanX cluster annotations
    data/panx/<Species>/source/mk2_fits.csv      per-gene Mk2 fits used as priors (own engine)
    data/panx/<Species>/<scenario>/traits.parquet, pairs.parquet
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from pathlib import Path

import numpy as np
import pandas as pd
from ete3 import Tree

from . import data as D
from . import plasmode as PM

OUT = D.DATA / "panx"
# PanX cache made by bench/panx_data.py (fetch_species); override with $PANX_CACHE
DEFAULT_CACHE = Path(os.environ.get(
    "PANX_CACHE", Path.home() / "Documents/SimPhyNI-archive/panx-benchmark/benchmarks/panx/data"))
SCENARIOS = ["plasmode", "cogain", "hardnull", "joint"]


def _seed(*parts) -> int:
    return int(hashlib.sha1("|".join(parts).encode()).hexdigest()[:8], 16)


def build(species: list[str], scenarios=SCENARIOS, cache: Path = DEFAULT_CACHE, force=False) -> None:
    for sp_name in species:
        t0 = time.time()
        src = Path(cache) / sp_name
        sdir = OUT / sp_name
        (sdir / "source").mkdir(parents=True, exist_ok=True)
        tree = Tree(str(src / "tree.nwk"), 1)
        genes = pd.read_parquet(src / "genes.parquet")
        genes.index = genes.index.astype(str)
        sp = PM.Species(tree, genes)
        (sdir / "tree.nwk").write_text(tree.write(format=1) + "\n")
        D.write_traits(sp.genes, sdir / "source" / "genes.parquet")
        if (src / "genes_meta.csv").exists():
            meta = pd.read_csv(src / "genes_meta.csv")
            meta[meta.cluster.isin(sp.genes.columns)].to_csv(sdir / "source" / "genes_meta.csv", index=False)
        sp.params.round(6).to_csv(sdir / "source" / "mk2_fits.csv")
        for sc in scenarios:
            edir = sdir / sc
            if (edir / "pairs.parquet").exists() and not force:
                continue
            edir.mkdir(exist_ok=True)
            rng = np.random.default_rng(_seed(sp_name, sc))
            X, pairs = PM.build_dataset(sp, sc, rng)
            D.write_traits(X, edir / "traits.parquet")
            pairs.to_parquet(edir / "pairs.parquet", index=False, compression="zstd")
            print(f"{sp_name}/{sc}: {X.shape[1]} traits, {len(pairs)} pairs "
                  f"({pairs.groupby('stratum').size().to_dict()})", flush=True)
        print(f"{sp_name}: {len(sp.ft.leaves)} tips, {sp.genes.shape[1]} accessory genes, "
              f"{time.time() - t0:.0f} s", flush=True)
    (OUT / "README.md").write_text(
        "PanX semi-synthetic datasets; built by `python -m bench data panx` (bench/panx.py).\n"
        "Source pangenomes: PanX, https://pangenome.org (Ding, Baumdicker & Neher 2018, NAR 46:e5).\n"
        "See docs/GENERATOR.md for the generator design.\n")
    D.write_manifest()
