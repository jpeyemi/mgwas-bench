#!/usr/bin/env bash
# usage: post_install.sh <env prefix> <pyseer version>
set -euo pipefail
prefix=$1; version=$2
export PATH="$prefix/bin:$PATH"
# same glmnet_python archive pyseer's setup.py points to
"$prefix/bin/python" -m pip install --no-deps --no-build-isolation \
  "glmnet_python@https://github.com/johnlees/glmnet_python/archive/v1.0.2.zip"
"$prefix/bin/python" -m pip install --no-deps --no-build-isolation \
  "pyseer@https://github.com/mgalardini/pyseer/archive/refs/tags/${version}.zip"
"$prefix/bin/python" -c "import pyseer.__main__, pyseer; print('pyseer', pyseer.__version__)"
