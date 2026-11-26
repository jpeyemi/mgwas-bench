#!/usr/bin/env bash
# One-time, light setup on a login node: checkout, micromamba, the small core env.
# Method environments are built by build_envs.sbatch on a compute node.
set -euo pipefail
source "$(dirname "$0")/config.sh"

if [ ! -d "$BENCH_ROOT/.git" ]; then
  git clone "$REPO_URL" "$BENCH_ROOT"
else
  git -C "$BENCH_ROOT" pull --ff-only
fi

if [ ! -x "$BENCH_CONDA" ]; then
  mkdir -p "$MAMBA_ROOT_PREFIX"
  curl -Ls https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xj -C "$MAMBA_ROOT_PREFIX" bin/micromamba
fi

if [ ! -x "$BENCH_PY" ]; then
  "$BENCH_CONDA" create -y -p "$CORE_ENV" -c conda-forge \
    python=3.12 numpy pandas pyarrow pyyaml packaging certifi
fi
mkdir -p "$LOGS"
cd "$BENCH_ROOT" && "$BENCH_PY" -m bench data verify && "$BENCH_PY" -m bench list
echo "next: sbatch $BENCH_ROOT/hpc/sherlock/build_envs.sbatch"
