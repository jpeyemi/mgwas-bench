"""Method registry, environments and the run loop.

Every method lives in ``methods/<name>/`` with a ``method.yaml``:

    name: scoary2
    label: Scoary2
    upstream: {source: pypi, package: scoary-2}   # where new releases are found
    version: 0.0.15                                # pinned; bumped by check-releases
    env: env.yaml                                  # conda spec, "{version}" substituted
    entry: [python, run.py]                        # run inside that env
    threads: 4
    timeout_min: 60
    variants: {empirical: Scoary2, fisher: "Fisher's exact"}

and a wrapper implementing the common interface

    <entry> --tree tree.nwk --traits traits.csv --pairs pairs.csv --outdir OUT --threads N

that writes ``OUT/results.csv`` with columns
``variant, trait1, trait2, pvalue, direction`` (direction +1 / -1, or 0 if the
method gives none).
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from . import data as D
from . import metrics as M

REPO = D.REPO
METHODS = REPO / "methods"
ENVS = Path(os.environ.get("BENCH_ENVS", REPO / ".envs"))
RESULTS = REPO / "results"


@dataclass
class Method:
    name: str
    label: str
    version: str
    upstream: dict
    entry: list
    dir: Path
    env: str | None = "env.yaml"
    threads: int = 4
    timeout_min: int = 60
    variants: dict = field(default_factory=dict)
    tiers: list = field(default_factory=lambda: ["smoke", "quick", "full"])
    macos_subdir: str | None = None   # e.g. osx-64 when bioconda has no osx-arm64 build
    notes: str = ""

    @classmethod
    def load(cls, name: str) -> "Method":
        d = METHODS / name
        spec = yaml.safe_load((d / "method.yaml").read_text())
        spec["version"] = str(spec["version"])
        return cls(dir=d, **spec)

    @property
    def prefix(self) -> Path:
        return ENVS / f"{self.name}-{self.version}"

    def env_spec(self) -> str:
        return (self.dir / self.env).read_text().replace("{version}", self.version)

    def variant_label(self, v: str) -> str:
        return self.variants.get(v, self.label if v == self.name else f"{self.label} ({v})")


def all_methods() -> list[str]:
    return sorted(p.parent.name for p in METHODS.glob("*/method.yaml"))


# --------------------------------------------------------------------------
# Environments
# --------------------------------------------------------------------------
def _conda() -> str:
    for exe in (os.environ.get("BENCH_CONDA"), "micromamba", "mamba", "conda"):
        if exe and shutil.which(exe):
            return exe
    raise RuntimeError("no conda/mamba/micromamba found (set BENCH_CONDA)")


def ensure_env(m: Method, force: bool = False) -> Path:
    if m.env is None:
        return Path(sys.prefix)
    stamp = m.prefix / ".bench_env_spec"
    spec = m.env_spec()
    if not force and stamp.exists() and stamp.read_text() == spec:
        return m.prefix
    if m.prefix.exists():
        shutil.rmtree(m.prefix)
    ENVS.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as f:
        f.write(spec)
    exe = _conda()
    cmd = [exe, "env", "create", "-y" if "micromamba" in exe else "--quiet", "-p", str(m.prefix), "-f", f.name]
    cmd = [c for c in cmd if c]
    env = dict(os.environ)
    if m.macos_subdir and platform.system() == "Darwin":
        env["CONDA_SUBDIR"] = m.macos_subdir
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, env=env)
    post = m.dir / "post_install.sh"
    if post.exists():
        subprocess.run(["bash", str(post), str(m.prefix), m.version], check=True)
    stamp.write_text(spec)
    return m.prefix


def _resolve_entry(m: Method, prefix: Path) -> list[str]:
    exe, *rest = m.entry
    local = prefix / "bin" / exe
    exe = str(local) if local.exists() else exe
    return [exe] + [str(m.dir / r) if (m.dir / r).exists() else r for r in rest]


# --------------------------------------------------------------------------
# Running
# --------------------------------------------------------------------------
def raw_path(tier: str, m: Method, ds_id: str) -> Path:
    return RESULTS / "raw" / tier / m.name / m.version / (ds_id.replace("/", "__") + ".parquet")


def score_path(tier: str, m: Method) -> Path:
    return RESULTS / "scores" / tier / f"{m.name}@{m.version}.csv"


# Runs the wrapper in a fresh process so RUSAGE_CHILDREN covers this run's subtree only.
# It records peak RSS and CPU time (user + sys), which stays comparable on a loaded machine.
_LAUNCHER = ("import resource, subprocess, sys; rc = subprocess.run(sys.argv[2:]).returncode; "
             "u = resource.getrusage(resource.RUSAGE_CHILDREN); "
             "open(sys.argv[1], 'w').write(f'{u.ru_maxrss} {u.ru_utime + u.ru_stime}'); "
             "sys.exit(rc)")


def _usage(path: Path) -> tuple[float | None, float | None]:
    try:
        rss, cpu = path.read_text().split()
    except (OSError, ValueError):
        return None, None
    rss = int(rss) / (2**20 if platform.system() == "Darwin" else 2**10)
    return round(rss, 1), round(float(cpu), 1)


def run_one(m: Method, ds: D.Dataset, prefix: Path, tier: str, threads: int | None = None,
            keep: bool = False) -> dict:
    out = raw_path(tier, m, ds.id)
    meta_p = out.with_suffix(".json")
    if out.exists() and meta_p.exists():
        return json.loads(meta_p.read_text())
    work = Path(tempfile.mkdtemp(prefix=f"bench_{m.name}_"))
    paths = ds.materialize(work / "in")
    outdir = work / "out"
    outdir.mkdir()
    threads = threads or m.threads
    cmd = _resolve_entry(m, prefix) + ["--tree", str(paths["tree"]), "--traits", str(paths["traits"]),
                                       "--pairs", str(paths["pairs"]), "--outdir", str(outdir),
                                       "--threads", str(threads)]
    env = dict(os.environ, PATH=f"{prefix}/bin:{os.environ['PATH']}", OMP_NUM_THREADS=str(threads),
               BENCH_METHOD_VERSION=m.version)
    rss_file = work / "maxrss"
    cmd = [sys.executable, "-c", _LAUNCHER, str(rss_file)] + cmd
    t0 = time.perf_counter()
    status, err = "ok", ""
    try:
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, errors="replace", timeout=m.timeout_min * 60)
        (work / "log.txt").write_text(proc.stdout + "\n" + proc.stderr)
        if proc.returncode != 0:
            status, err = "error", proc.stderr[-2000:]
    except subprocess.TimeoutExpired:
        status, err = "timeout", f"exceeded {m.timeout_min} min"
    wall = time.perf_counter() - t0
    rss, cpu = _usage(rss_file)
    meta = {"method": m.name, "version": m.version, "dataset": ds.id, "tier": tier, "status": status,
            "wall_s": round(wall, 2), "cpu_s": cpu, "max_rss_mb": rss,
            "threads": threads, "platform": f"{platform.system()}-{platform.machine()}",
            "date": datetime.now(timezone.utc).isoformat(timespec="seconds"), "error": err}
    res_csv = outdir / "results.csv"
    if status == "ok" and not res_csv.exists():
        meta.update(status="error", error="wrapper wrote no results.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    if meta["status"] == "ok":
        res = pd.read_csv(res_csv, dtype={"trait1": str, "trait2": str})
        missing = {"variant", "trait1", "trait2", "pvalue", "direction"} - set(res.columns)
        if missing:
            meta.update(status="error", error=f"results.csv missing columns {sorted(missing)}")
        else:
            res.to_parquet(out, index=False)
    if meta["status"] != "ok":
        print(f"  [{m.name}] {ds.id}: {meta['status']}: {meta['error'][-500:]}", file=sys.stderr)
        keep = True
    meta_p.write_text(json.dumps(meta, indent=1))
    if not keep:
        shutil.rmtree(work, ignore_errors=True)
    else:
        meta["workdir"] = str(work)
    return meta


def run_method(name: str, tier: str, datasets: list[str] | None = None, threads: int | None = None,
               prefix: Path | None = None, keep: bool = False) -> pd.DataFrame:
    m = Method.load(name)
    prefix = Path(prefix).resolve() if prefix else ensure_env(m)
    rows = []
    for ds_id in datasets or D.tier_datasets(tier):
        ds = D.load_dataset(ds_id, tier)
        meta = run_one(m, ds, prefix, tier, threads, keep)
        print(f"  [{m.name} {m.version}] {ds_id}: {meta['status']} {meta['wall_s']} s", flush=True)
        rows.append(meta)
    return score_method(name, tier)


def score_method(name: str, tier: str) -> pd.DataFrame:
    m = Method.load(name)
    rows = []
    for ds_id in D.tier_datasets(tier):
        p = raw_path(tier, m, ds_id)
        meta_p = p.with_suffix(".json")
        if not meta_p.exists():
            continue
        meta = json.loads(meta_p.read_text())
        ds = D.load_dataset(ds_id, tier)
        base = {"method": m.name, "version": m.version, "tier": tier, "dataset": ds_id, "tree": ds.tree,
                "effect_size": float(ds.pairs.effect_size.iloc[0]), "status": meta["status"],
                "wall_s": meta["wall_s"], "cpu_s": meta.get("cpu_s"), "max_rss_mb": meta["max_rss_mb"], "threads": meta["threads"],
                "platform": meta["platform"], "date": meta["date"]}
        if meta["status"] != "ok":
            rows.append({**base, "variant": m.name, "label": m.label})
            continue
        res = pd.read_parquet(p)
        for v, g in res.groupby("variant"):
            rows.append({**base, "variant": v, "label": m.variant_label(v), **M.score(ds.pairs, g)})
    df = pd.DataFrame(rows)
    if len(df):
        sp = score_path(tier, m)
        sp.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(sp, index=False, float_format="%.6g")
    return df
