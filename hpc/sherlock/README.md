# Full tier on Sherlock

The full tier is the paper's design: 66 datasets × 3,600 pairs. Pagel and treeWAS are far
too slow for GitHub runners, so the full tier runs on Sherlock. Each method becomes a SLURM array
of independent tasks, sized from the `hpc:` block in its `method.yaml`.

| Method | Tasks | Per task | Expected cost |
|---|---|---|---|
| Pagel | 66 datasets × 15 shards = 990 | 4 CPUs, 8 GB, ≤ 12 h | ~4,000 CPU-h (≈ 60 CPU-s per pair) |
| treeWAS | 66 × 6 shards = 396 | 8 CPUs, 32 GB, ≤ 16 h | ~1,000–2,000 CPU-h |
| Coinfinder | 66 | 8 CPUs, 16 GB, ≤ 24 h | a few hundred CPU-h |
| SimPhyNI, Scoary2, pyseer, Fisher | 66 datasets each, batched | 1–8 CPUs | < 100 CPU-h each |

**Sharding.** Shards split a dataset's pairs, grouped by `trait1`. Every shard still sees the whole
trait matrix, so treeWAS's null (simulated from all loci) is the same as in an unsharded run.
`bench merge` reassembles the shards, and the merged result is identical to an unsharded run
(checked on Fisher).

## Steps

```bash
ssh sherlock
git clone https://github.com/jpeyemi/mgwas-bench.git $HOME/mgwas-bench
cd $HOME/mgwas-bench/hpc/sherlock

# Optional: an unreleased SimPhyNI, as a checkout or a pip spec (default: the v<version> tag)
# export SIMPHYNI_SRC=$HOME/src/SimPhyNI

srun -p dev -c 4 --mem=16G -t 1:00:00 bash setup.sh   # micromamba + core env, inside a job
sbatch build_envs.sbatch      # builds every method env, then runs the smoke tier as a Linux check
./submit.sh                   # full tier: one array per method + a collect job
./status.sh                   # progress
```

- `submit.sh` only submits unfinished tasks, so re-running it after failures or timeouts resubmits
  just those.
- Arrays larger than `MAX_ARRAY` (default 1,000) are split into several arrays.
- To run a subset: `./submit.sh pagel treewas`.
- When every array has finished, `collect.sbatch` merges shards, scores, rebuilds `RESULTS.md`,
  commits `results/scores/full/` and pushes. If the push fails, push from `$BENCH_ROOT` by hand.

Settings are in `config.sh`: partition, concurrency, paths. Override any of them through the
environment, e.g. `PARTITION=normal,owners ./submit.sh`. Method envs live in
`$HOME/mgwas-bench-envs` (~8 GB); raw per-pair results go to `$SCRATCH/mgwas-bench/raw` and are
not committed.

## Syncing with a local checkout

- `hpc/sherlock/push_code.sh` copies local code to Sherlock. It never touches cluster-written files
  (full-tier scores, raw results, envs), so it's safe while jobs run. Don't use a bare
  `rsync --delete`: it would delete `results/scores/full/`.
- `hpc/sherlock/pull_scores.sh` copies the full-tier scores back. Then commit and push them, and the
  Pages site rebuilds.
- If scores are lost, regenerate them from the raw results in a job, e.g.
  `srun -p dev -c 2 -t 30:00 python -m bench merge <methods> --tier full`.

