#!/usr/bin/env bash
# Install treeWAS from GitHub at the pinned commit into the env.
# usage: bash post_install.sh <env prefix> <commit sha>
set -euo pipefail
prefix="$1"; ref="$2"
"$prefix/bin/Rscript" -e "
remotes::install_github('caitiecollins/treeWAS', ref = '$ref', upgrade = 'never',
                        dependencies = FALSE, build_vignettes = FALSE, force = TRUE)
library(treeWAS)
sha <- packageDescription('treeWAS')\$RemoteSha
message('treeWAS ', as.character(packageVersion('treeWAS')), ' @ ', sha)
stopifnot(startsWith(sha, '$ref'))
"
