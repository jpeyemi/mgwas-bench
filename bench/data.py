"""Benchmark datasets: conversion from the Zenodo archive, tiers and loading.

Canonical layout (one directory per tree, one per effect size):

    data/synthetic/<tree>/tree.nwk              rooted, internal nodes named
    data/synthetic/<tree>/es<k>/traits.parquet  one row per trait, tips bit-packed
    data/synthetic/<tree>/es<k>/pairs.parquet   labelled pairs + covariates
    data/manifest.json                          provenance and sha256 per file

Bit-packed parquet keeps the full synthetic set (66 datasets) at ~9 MB, against
~200 MB of CSV in the archive, so it can live in git; methods still receive plain CSV through
``Dataset.materialize`` because that is what every tool reads.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data"
SYNTH = DATA / "synthetic"

# effect_sizes in the paper's snakemake config, indexed by es<k>
EFFECT_SIZES = [0.0, 0.15, 0.5, 0.70, 1.0, 2.0]
TREES = [f"msprime_{i}" for i in range(11)]


# --------------------------------------------------------------------------
# Conversion from the archive
# --------------------------------------------------------------------------
def _sanitize(s: str) -> str:
    # same rule as reformat_string_for_filepath in the paper's Snakefile
    for k, v in {" ": "_", "\\": "", "/": "", ":": "", "*": "", "?": "", '"': "",
                 "<": "", ">": "", "|": "", ".": "_", "~": ""}.items():
        s = s.replace(k, v)
    return re.sub(r"[^a-zA-Z0-9_.-]", "", s)


def _reformat_tree(newick: str) -> str:
    # same rule as process_tree in the paper's Snakefile
    from ete3 import Tree
    try:
        t = Tree(newick)
    except Exception:
        t = Tree(newick, 1)
    t.name = "root"
    for idx, node in enumerate(t.iter_descendants("levelorder")):
        if not node.is_leaf() and node.name == "":
            node.name = f"internal_{idx}"
    return t.write(format=1)


def write_traits(X: pd.DataFrame, path: Path) -> None:
    """Store a tips x traits 0/1 matrix as one row per trait with packed bits."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    bits = [np.packbits(X[c].to_numpy(np.uint8)).tobytes() for c in X.columns]
    tbl = pa.table({"trait": list(X.columns), "bits": bits})
    tbl = tbl.replace_schema_metadata({"tips": json.dumps(list(map(str, X.index)))})
    pq.write_table(tbl, path, compression="zstd")


def read_traits(path: Path, traits=None) -> pd.DataFrame:
    import pyarrow.parquet as pq
    tbl = pq.read_table(path)
    tips = json.loads(tbl.schema.metadata[b"tips"])
    df = tbl.to_pandas().set_index("trait")
    if traits is not None:
        df = df.loc[list(traits)]
    M = np.unpackbits(np.frombuffer(b"".join(df.bits), np.uint8).reshape(len(df), -1),
                      axis=1, count=len(tips))
    return pd.DataFrame(M.T, index=pd.Index(tips, name="tip"), columns=df.index.rename(None))


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def convert_from_zenodo(trees=TREES, es_idx=range(6), out: Path = SYNTH) -> None:
    from . import zenodo
    z = zenodo.open_archive()
    base = zenodo.ROOT + "Synthetic_Analysis/synthetic_data/"
    names = set(z.namelist())
    for tree in trees:
        tdir = out / tree
        tdir.mkdir(parents=True, exist_ok=True)
        if not (tdir / "tree.nwk").exists():
            nwk = z.read(base + f"{tree}/tree.nwk").decode().strip()
            (tdir / "tree.nwk").write_text(_reformat_tree(nwk) + "\n")
        for k in es_idx:
            edir = tdir / f"es{k}"
            if (edir / "pairs.parquet").exists():
                continue
            edir.mkdir(exist_ok=True)
            X = pd.read_csv(z.open(base + f"{tree}/es{k}/synthetic_data.csv"), index_col=0)
            X.index = X.index.astype(str)
            X.index.name = "tip"
            colmap = {c: _sanitize(c) for c in X.columns}
            X = (X.rename(columns=colmap).fillna(0) > 0).astype(np.uint8)
            pl = pd.read_csv(z.open(base + f"{tree}/es{k}/pair_labels.csv"))
            stats_name = base + f"{tree}/es{k}/synth_stats.csv"
            if stats_name in names and z.getinfo(stats_name).file_size > 0:
                st = pd.read_csv(z.open(stats_name))[["trait1", "trait2", "prev_trait1",
                                                     "prev_trait2", "log_odds_ratio"]]
                pl = pl.merge(st, on=["trait1", "trait2"], how="left")
            pl["trait1"] = pl["trait1"].map(colmap)
            pl["trait2"] = pl["trait2"].map(colmap)
            pl["prev_trait1"] = X[pl["trait1"]].mean().values
            pl["prev_trait2"] = X[pl["trait2"]].mean().values
            pl["effect_size"] = EFFECT_SIZES[k]
            # at effect size 0 the "interacting" pairs carry no interaction
            pl["truth"] = (pl["direction"] if EFFECT_SIZES[k] > 0 else 0 * pl["direction"]).astype(np.int8)
            pl.insert(0, "pair_id", [f"{a}|{b}" for a, b in zip(pl.trait1, pl.trait2)])
            pl = pl.drop(columns=[c for c in ("d1", "d2") if c in pl])
            write_traits(X, edir / "traits.parquet")
            pl.to_parquet(edir / "pairs.parquet", compression="zstd", index=False)
            print(f"converted {tree}/es{k}: {X.shape[0]} tips x {X.shape[1]} traits, {len(pl)} pairs")
    write_manifest()


def write_manifest() -> None:
    from . import zenodo
    files = {str(p.relative_to(DATA)): _sha256(p)
             for root in (SYNTH, DATA / "panx") for p in sorted(root.rglob("*")) if p.is_file()}
    man = {"source": {"doi": zenodo.DOI, "record": zenodo.RECORD,
                      "archive_path": zenodo.ROOT + "Synthetic_Analysis/synthetic_data/",
                      "effect_sizes": EFFECT_SIZES},
           "files": files}
    (DATA / "manifest.json").write_text(json.dumps(man, indent=1) + "\n")


def verify_manifest() -> list[str]:
    man = json.loads((DATA / "manifest.json").read_text())
    return [f for f, h in man["files"].items()
            if not (DATA / f).exists() or _sha256(DATA / f) != h]


# --------------------------------------------------------------------------
# Tiers
# --------------------------------------------------------------------------
def load_tiers() -> dict:
    return yaml.safe_load((REPO / "config" / "tiers.yaml").read_text())


def _rank(ids: pd.Series) -> np.ndarray:
    # stable pseudo-random order, so smaller tiers are nested in larger ones
    return np.array([int(hashlib.sha1(i.encode()).hexdigest()[:12], 16) for i in ids])


def select_pairs(pairs: pd.DataFrame, n: dict | None) -> pd.DataFrame:
    if not n:
        return pairs
    pairs = pairs.assign(_r=_rank(pairs.pair_id)).sort_values("_r")
    keep = [pairs[pairs.direction == d].head(n[k]) for k, d in (("pos", 1), ("neg", -1), ("indep", 0))]
    return pd.concat(keep).drop(columns="_r").sort_index()


def tier_datasets(tier: str) -> list[str]:
    t = load_tiers()[tier]
    if t.get("source") == "panx":
        return [f"panx/{sp}/{sc}" for sp in t["species"] for sc in t["scenarios"]]
    return [f"{tree}/es{k}" for tree in t["trees"] for k in t["es"]]


@dataclass
class Dataset:
    id: str
    tree_path: Path
    traits: pd.DataFrame
    pairs: pd.DataFrame

    @property
    def tree(self) -> str:
        parts = self.id.split("/")
        return parts[1] if parts[0] == "panx" else parts[0]

    def materialize(self, d: Path) -> dict:
        d.mkdir(parents=True, exist_ok=True)
        paths = {"tree": d / "tree.nwk", "traits": d / "traits.csv", "pairs": d / "pairs.csv"}
        paths["tree"].write_text(self.tree_path.read_text())
        self.traits.to_csv(paths["traits"])
        self.pairs[["trait1", "trait2"]].to_csv(paths["pairs"], index=False)
        return paths

    def shard(self, k: int, n: int) -> "Dataset":
        """Slice k of n of the pairs, grouped by trait1 so methods that run each trait as a
        phenotype (treeWAS, pyseer) repeat little work across shards. The trait matrix is
        kept whole, so methods whose null depends on all traits (treeWAS) are unchanged."""
        g = _rank(self.pairs.trait1) % n
        return Dataset(self.id, self.tree_path, self.traits, self.pairs[g == k].reset_index(drop=True))


def load_dataset(ds_id: str, tier: str = "full") -> Dataset:
    if ds_id.startswith("panx/"):          # panx/<species>/<scenario>
        edir = DATA / ds_id
        tree_path = edir.parent / "tree.nwk"
    else:                                  # <tree>/es<k>, the paper's synthetic data
        tree, es = ds_id.split("/")
        edir = SYNTH / tree / es
        tree_path = SYNTH / tree / "tree.nwk"
    pairs = select_pairs(pd.read_parquet(edir / "pairs.parquet"), load_tiers()[tier].get("pairs"))
    used = pd.unique(pairs[["trait1", "trait2"]].values.ravel())
    X = read_traits(edir / "traits.parquet", used)
    return Dataset(ds_id, tree_path, X, pairs.reset_index(drop=True))
