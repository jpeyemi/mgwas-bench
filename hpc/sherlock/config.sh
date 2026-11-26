# Settings for the Sherlock scripts; source'd by every script. Override any of them in the
# environment, e.g.  PARTITION=owners ./submit.sh
: "${BENCH_ROOT:=$GROUP_HOME/mgwas-bench}"            # repository checkout
: "${REPO_URL:=https://github.com/jpeyemi/mgwas-bench.git}"
: "${MAMBA_ROOT_PREFIX:=$GROUP_HOME/micromamba}"      # micromamba binary + package cache
: "${BENCH_ENVS:=$GROUP_HOME/mgwas-bench-envs}"       # one conda env per method@version
: "${PARTITION:=normal}"                              # e.g. normal, owners, or "normal,owners"
: "${MAX_PARALLEL:=200}"                              # concurrent tasks per array
: "${MAX_ARRAY:=1000}"                                # SLURM MaxArraySize on Sherlock
: "${LOGS:=$SCRATCH/mgwas-bench/logs}"
# Unreleased SimPhyNI: a checkout on Sherlock or a pip spec; empty = the v<version> tag
: "${SIMPHYNI_SRC:=}"

export BENCH_ROOT REPO_URL MAMBA_ROOT_PREFIX BENCH_ENVS PARTITION MAX_PARALLEL MAX_ARRAY LOGS SIMPHYNI_SRC
export BENCH_CONDA="$MAMBA_ROOT_PREFIX/bin/micromamba"
export PATH="$MAMBA_ROOT_PREFIX/bin:$PATH"
CORE_ENV="$BENCH_ENVS/_core"
BENCH_PY="$CORE_ENV/bin/python"
