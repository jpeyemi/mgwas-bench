#!/usr/bin/env bash
# One-time setup. Run inside a compute allocation (installs are not for login nodes):
#   srun -p dev -c 4 --mem=16G -t 1:00:00 bash ~/mgwas-bench/hpc/sherlock/setup.sh
# Installs micromamba and the small core env, and verifies the data checksums.
set -euo pipefail
source "$(dirname "$0")/config.sh"
[ -n "${SLURM_JOB_ID:-}" ] || { echo "run this inside a Slurm job (see header)"; exit 1; }
mkdir -p "$LOGS" "$BENCH_RAW" "$CONDA_PKGS_DIRS" "$PIP_CACHE_DIR" "$XDG_CACHE_HOME"
if [ ! -x "$BENCH_CONDA" ]; then
  mkdir -p "$MAMBA_ROOT_PREFIX"
  curl -Ls https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xj -C "$MAMBA_ROOT_PREFIX" bin/micromamba
fi
"$BENCH_CONDA" --version
if [ ! -x "$BENCH_PY" ]; then
  "$BENCH_CONDA" create -y -q -p "$CORE_ENV" -c conda-forge \
    python=3.12 numpy pandas pyarrow pyyaml packaging certifi
fi
cd "$BENCH_ROOT" && "$BENCH_PY" -m bench data verify && "$BENCH_PY" -m bench list
echo "next: sbatch $BENCH_ROOT/hpc/sherlock/build_envs.sbatch"
