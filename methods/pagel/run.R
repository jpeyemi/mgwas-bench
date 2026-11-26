#!/usr/bin/env Rscript
# Pagel's (1994) test of correlated evolution for each listed pair, via phytools::fitPagel.
# Adapted from the SimPhyNI paper's Synthetic_Analysis/snakemake_pipeline/scripts/run_pagel.R
# (Zenodo 10.5281/zenodo.20345400): same model (fitMk, ARD, dep.var = "xy"), same
# zero-length-branch fix, same direction rule. Pairs are run in parallel with mclapply.
#
# usage: Rscript run.R --tree T --traits X.csv --pairs P.csv --outdir OUT --threads N

suppressPackageStartupMessages({
  library(ape)
  library(phytools)
  library(parallel)
})

parse_args <- function(argv) {
  out <- list(threads = "1")
  i <- 1
  while (i <= length(argv)) {
    key <- sub("^--", "", argv[i])
    out[[key]] <- argv[i + 1]
    i <- i + 2
  }
  for (k in c("tree", "traits", "pairs", "outdir"))
    if (is.null(out[[k]])) stop("missing --", k)
  out$threads <- as.integer(out$threads)
  out
}
args <- parse_args(commandArgs(trailingOnly = TRUE))

tree   <- read.tree(args$tree)
traits <- as.matrix(read.csv(args$traits, row.names = 1, check.names = FALSE))
pairs  <- read.csv(args$pairs, stringsAsFactors = FALSE, colClasses = "character")
if (!all(rownames(traits) %in% tree$tip.label))
  stop("trait rows do not match tree tips")

# fitPagel errors on zero-length branches (paper: replace with 1e-6).
tree$edge.length[tree$edge.length == 0] <- 1e-6

rn <- rownames(traits)
variable <- colSums(traits) > 0 & colSums(traits) < nrow(traits)

analyze_pair <- function(i) {
  t1 <- pairs$trait1[i]; t2 <- pairs$trait2[i]
  # Constant traits cannot be tested (the paper dropped these pairs) -> NA.
  if (!variable[[t1]] || !variable[[t2]]) return(c(NA_real_, NA_real_))
  x <- setNames(traits[, t1], rn)
  y <- setNames(traits[, t2], rn)
  res <- tryCatch(
    fitPagel(tree, x, y, method = "fitMk", model = "ARD", dep.var = "xy"),
    error = function(e) NULL)
  if (is.null(res)) return(c(NA_real_, NA_real_))
  # Direction as in the paper: states are 0|0, 0|1, 1|0, 1|1; if loss rates out of 1|1
  # exceed gain rates into 1|1 the pair is called avoidance (-1), otherwise +1.
  Q <- res$dependent.Q
  dir <- if ((Q[4, 2] + Q[4, 3]) > (Q[2, 4] + Q[3, 4])) -1 else 1
  c(unname(res$P[1]), dir)
}

res <- mclapply(seq_len(nrow(pairs)), analyze_pair,
                mc.cores = max(1L, args$threads), mc.preschedule = FALSE)
bad <- vapply(res, function(r) inherits(r, "try-error") || length(r) != 2, logical(1))
res[bad] <- list(c(NA_real_, NA_real_))
m <- do.call(rbind, res)

out <- data.frame(variant = "pagel", trait1 = pairs$trait1, trait2 = pairs$trait2,
                  pvalue = m[, 1], direction = ifelse(is.na(m[, 2]), 0L, as.integer(m[, 2])))
write.csv(out, file.path(args$outdir, "results.csv"), row.names = FALSE, na = "NA")
cat("pagel:", sum(is.finite(out$pvalue)), "/", nrow(out), "pairs tested\n")
