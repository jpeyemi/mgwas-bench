"""
panx_data.py — fetch, parse and cache PanX pangenomes for benchmarking.

PanX (https://pangenome.org) serves each species at
``https://data.master.pangenome.org/dataset/<Species>/`` with

* ``strain_tree.nwk`` — core-genome strain tree (tips = RefSeq accessions)
* ``geneCluster.json`` — one record per gene cluster; the ``locus`` field is a
  space-separated list of locus tags prefixed by the strain accession
  (e.g. ``NZ_CP009751_B1917_RS02880``).

``fetch_species`` turns these into two cached files per species::

    <cache>/<Species>/tree.nwk        midpoint-rooted, internal nodes named
    <cache>/<Species>/genes.parquet   strains x clusters, uint8 presence/absence
    <cache>/<Species>/genes_meta.csv  cluster id, gene name, annotation, count

Only clusters present in 1-99 % of strains are stored (core and singleton genes
carry no association signal and would only waste disk).  The raw JSON is
deleted after parsing unless ``keep_raw=True``.
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from ete3 import Tree

BASE_URL = "https://data.master.pangenome.org/dataset"
SPECIES_LIST_URL = "https://pangenome.org/javascripts/species-list-info.js"

# The 11 PanX species used for the species-tree benchmark in the SimPhyNI
# paper (Fig. S11).  All have > 100 strains in PanX.
PAPER_SPECIES = [
    "Bacillus_subtilis", "Bordetella_pertussis", "Escherichia_coli",
    "Helicobacter_pylori", "Klebsiella_pneumoniae", "Listeria_monocytogenes",
    "Mycobacterium_tuberculosis", "Pseudomonas_aeruginosa",
    "Salmonella_enterica", "Staphylococcus_aureus", "Streptococcus_pyogenes",
]

_ACC_RE = re.compile(r"^((?:NC|NZ|AC|NT|NW)_[A-Z]*\d+)")


def _get(url: str, timeout: int = 120, retries: int = 6) -> bytes:
    err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "simphyni-benchmark"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # network is flaky; back off and retry
            err = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"failed to fetch {url}: {err}")


def list_panx_species() -> list[str]:
    """All RefSeq-derived species listed on pangenome.org."""
    js = _get(SPECIES_LIST_URL).decode()
    obj = js[js.index("{"): js.index("var species_search_dt")].rstrip().rstrip(";")
    data = json.loads(obj)
    out: list[str] = []
    for group in data.values():
        out.extend(group["members"])
    return out


def count_tips(newick: str) -> int:
    return len(Tree(newick, format=1).get_leaves())


def discover_species(cache: Path, min_tips: int = 100,
                     species: list[str] | None = None) -> pd.DataFrame:
    """Return (species, n_tips) for PanX species with more than ``min_tips``.

    Only the small strain trees are downloaded.  Results are cached in
    ``<cache>/species_index.csv`` so discovery runs once.
    """
    cache.mkdir(parents=True, exist_ok=True)
    idx_path = cache / "species_index.csv"
    known = pd.read_csv(idx_path) if idx_path.exists() else pd.DataFrame(columns=["species", "n_tips"])
    done = set(known["species"])
    todo = [s for s in (species or list_panx_species()) if s not in done]
    rows = []
    for sp in todo:
        try:
            rows.append({"species": sp, "n_tips": count_tips(_get(f"{BASE_URL}/{sp}/strain_tree.nwk").decode())})
        except Exception as e:
            print(f"  [discover] {sp}: {e}")
    if rows:
        known = pd.concat([known, pd.DataFrame(rows)], ignore_index=True)
        known.to_csv(idx_path, index=False)
    return known[known["n_tips"] > min_tips].sort_values("n_tips").reset_index(drop=True)


def _accession(locus: str) -> str | None:
    m = _ACC_RE.match(locus)
    return m.group(1) if m else None


def parse_gene_clusters(clusters: list[dict], tips: list[str],
                        min_frac: float = 0.01, max_frac: float = 0.99) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build a strains x clusters presence/absence matrix from geneCluster.json records."""
    tip_idx = {t: i for i, t in enumerate(tips)}
    n = len(tips)
    cols, meta, mats = [], [], []
    for rec in clusters:
        present = np.zeros(n, dtype=np.uint8)
        for loc in rec["locus"].split():
            acc = _accession(loc)
            if acc in tip_idx:
                present[tip_idx[acc]] = 1
        k = int(present.sum())
        if not (min_frac * n <= k <= max_frac * n):
            continue
        cid = f"GC{int(rec['geneId']):08d}"
        cols.append(cid)
        mats.append(present)
        meta.append({"cluster": cid, "gene_name": rec.get("GName", ""),
                     "annotation": rec.get("ann", ""), "n_strains": k,
                     "duplicated": rec.get("dupli", "")})
    mat = pd.DataFrame(np.column_stack(mats) if mats else np.zeros((n, 0), np.uint8),
                       index=pd.Index(tips, name="strain"), columns=cols)
    return mat, pd.DataFrame(meta)


def prepare_tree(newick: str) -> Tree:
    """Midpoint-root, clamp negative branches, and name internal nodes."""
    t = Tree(newick, format=1)
    for n in t.traverse():
        if n.dist < 0:
            n.dist = 0.0
    t.set_outgroup(t.get_midpoint_outgroup())
    t.name = "root"
    k = 0
    for n in t.traverse("levelorder"):
        if not n.is_leaf() and n is not t:
            n.name = f"internal_{k}"
            k += 1
    return t


def fetch_species(species: str, cache: Path, keep_raw: bool = False,
                  force: bool = False) -> Path:
    """Download + parse one species; returns its cache directory."""
    out = cache / species
    if (out / "genes.parquet").exists() and (out / "tree.nwk").exists() and not force:
        return out
    out.mkdir(parents=True, exist_ok=True)
    print(f"[panx] fetching {species} ...", flush=True)
    newick = _get(f"{BASE_URL}/{species}/strain_tree.nwk").decode()
    tree = prepare_tree(newick)
    raw = _get(f"{BASE_URL}/{species}/geneCluster.json", timeout=600)
    if keep_raw:
        (out / "geneCluster.json").write_bytes(raw)
    clusters = json.loads(raw)
    del raw
    mat, meta = parse_gene_clusters(clusters, tree.get_leaf_names())
    tree.write(format=1, outfile=str(out / "tree.nwk"))
    mat.to_parquet(out / "genes.parquet")
    meta.to_csv(out / "genes_meta.csv", index=False)
    print(f"[panx] {species}: {len(mat)} strains, {mat.shape[1]} variable clusters", flush=True)
    return out


def load_species(species: str, cache: Path) -> tuple[Tree, pd.DataFrame, pd.DataFrame]:
    d = cache / species
    tree = Tree(str(d / "tree.nwk"), format=1)
    genes = pd.read_parquet(d / "genes.parquet")
    meta = pd.read_csv(d / "genes_meta.csv")
    return tree, genes, meta


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Fetch PanX species into the benchmark cache.")
    ap.add_argument("--cache", default=str(Path(__file__).parent / "data"))
    ap.add_argument("--species", nargs="*", default=None,
                    help="Species to fetch (default: paper panel)")
    ap.add_argument("--discover", action="store_true",
                    help="List all PanX species with > --min-tips strains")
    ap.add_argument("--min-tips", type=int, default=100)
    ap.add_argument("--keep-raw", action="store_true")
    a = ap.parse_args()
    cache = Path(a.cache)
    if a.discover:
        print(discover_species(cache, a.min_tips).to_string(index=False))
    else:
        for sp in a.species or PAPER_SPECIES:
            fetch_species(sp, cache, keep_raw=a.keep_raw)
