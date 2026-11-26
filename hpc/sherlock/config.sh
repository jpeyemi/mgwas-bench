# Settings for the Sherlock scripts; sourced by every script. Override any of them in the
# environment, e.g.  MAX_PARALLEL=50 ./submit.sh
# Layout follows /etc/agents/storage.md and software.md:
#   code + method envs (personal, ~8 GB)  -> $HOME        (GROUP_HOME has no room)
#   raw per-pair results, package caches  -> $SCRATCH     (disposable / reproducible)
#   per-task temporary files              -> $L_SCRATCH_JOB
: "${BENCH_ROOT:=$HOME/mgwas-bench}"
: "${REPO_URL:=https://github.com/jpeyemi/mgwas-bench.git}"
: "${MAMBA_ROOT_PREFIX:=$HOME/micromamba}"
: "${BENCH_ENVS:=$HOME/mgwas-bench-envs}"
: "${BENCH_RAW:=$SCRATCH/mgwas-bench/raw}"
: "${PARTITION:=normal}"
: "${MAX_PARALLEL:=100}"                              # concurrent tasks per array
: "${MAX_ARRAY:=1000}"                                # SLURM MaxArraySize
: "${LOGS:=$SCRATCH/mgwas-bench/logs}"
# Unreleased SimPhyNI: a checkout on Sherlock or a pip spec; empty = the v<version> tag
: "${SIMPHYNI_SRC:=$HOME/src/SimPhyNI-3.0.0}"

export BENCH_ROOT REPO_URL MAMBA_ROOT_PREFIX BENCH_ENVS BENCH_RAW PARTITION MAX_PARALLEL MAX_ARRAY LOGS SIMPHYNI_SRC
export CONDA_PKGS_DIRS="$SCRATCH/mgwas-bench/cache/pkgs"
export PIP_CACHE_DIR="$SCRATCH/mgwas-bench/cache/pip"
export XDG_CACHE_HOME="$SCRATCH/mgwas-bench/cache/xdg"
export BENCH_CONDA="$MAMBA_ROOT_PREFIX/bin/micromamba"
export PATH="$MAMBA_ROOT_PREFIX/bin:$PATH"
CORE_ENV="$BENCH_ENVS/_core"
BENCH_PY="$CORE_ENV/bin/python"
# per-task temporary files on the node-local SSD
export TMPDIR="${L_SCRATCH_JOB:-${TMPDIR:-/tmp}}"
