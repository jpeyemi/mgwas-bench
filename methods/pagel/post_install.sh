#!/usr/bin/env bash
# Ensure the pinned CRAN version of phytools is installed in the env.
# usage: bash post_install.sh <env prefix> <version>
set -euo pipefail
prefix="$1"; version="$2"
"$prefix/bin/Rscript" -e "
v <- '$version'
have <- tryCatch(as.character(packageVersion('phytools')), error = function(e) '')
if (!nzchar(have) || package_version(have) != package_version(v)) {
  message('phytools ', have, ' != pinned ', v, '; installing from CRAN')
  remotes::install_version('phytools', version = v, repos = 'https://cloud.r-project.org',
                           upgrade = 'never', dependencies = TRUE)
}
stopifnot(packageVersion('phytools') == package_version(v))
message('phytools ', as.character(packageVersion('phytools')))
"
