#!/usr/bin/env Rscript
# treeWAS (Collins & Didelot 2018): terminal, simultaneous and subsequent scores.
# Adapted from the SimPhyNI paper's Synthetic_Analysis/snakemake_pipeline/scripts/run_treewas_homo.R
# (Zenodo 10.5281/zenodo.20345400). As in the paper, every trait that occurs in a pair is
# used in turn as the phenotype against the whole trait matrix as "SNPs" (phen.type =
# "discrete", p.value = 1, p.value.correct = FALSE, so treeWAS reports raw empirical
# p-values for every locus above the null minimum), so each pair is scored in both
# orientations. Per pair and score we keep the orientation with the larger |score|, as the
# paper's evaluate_methods.py::load_htreewas did, and take direction = sign(score).
# Pairs that treeWAS does not report (|score| not above any simulated null score) get
# p = 1, direction 0, as in the paper; pairs whose phenotype runs all failed get NA.
#
# usage: Rscript run.R --tree T --traits X.csv --pairs P.csv --outdir OUT --threads N

suppressPackageStartupMessages({
  library(ape)
  library(treeWAS)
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

TESTS <- c("terminal", "simultaneous", "subsequent")
rn <- rownames(traits)
binary <- apply(traits, 2, function(col) length(unique(col[!is.na(col)])) == 2)
phenos <- intersect(unique(c(pairs$trait1, pairs$trait2)), colnames(traits)[binary])
message("treeWAS: ", length(phenos), " phenotypes x ", ncol(traits), " loci, ",
        args$threads, " thread(s)")

run_pheno <- function(k) {
  pname <- phenos[k]
  phen <- setNames(traits[, pname], rn)
  r <- tryCatch(
    treeWAS(traits, phen, tree = tree,
            phen.type = "discrete", p.value = 1, p.value.correct = FALSE,
            plot.tree = FALSE, plot.manhattan = FALSE, plot.null.dist = FALSE,
            seed = k),   # fixed per-phenotype seed for reproducibility (paper: unseeded)
    error = function(e) { message("phenotype ", pname, ": ", conditionMessage(e)); NULL })
  if (is.null(r)) return(NULL)
  d <- do.call(rbind, lapply(TESTS, function(t) {
    sig <- r[[t]]$sig.snps
    if (is.null(sig) || !is.data.frame(sig) || nrow(sig) == 0) return(NULL)
    data.frame(variant = t, phenotype = pname, genotype = rownames(sig),
               score = sig[, "score"], pvalue = sig[, "p.value"], stringsAsFactors = FALSE)
  }))
  if (is.null(d)) d <- data.frame(variant = character(), phenotype = character(),
                                  genotype = character(), score = numeric(), pvalue = numeric())
  d
}

capture.output(   # treeWAS prints progress to stdout
  res <- mclapply(seq_along(phenos), run_pheno, mc.cores = max(1L, args$threads),
                  mc.preschedule = FALSE),
  file = stderr())
ok_pheno <- phenos[vapply(res, is.data.frame, logical(1))]   # NULL / try-error = failed run
hits <- do.call(rbind, Filter(is.data.frame, res))
if (!is.null(hits))   # per-orientation scores, kept for diagnostics
  write.csv(hits, file.path(args$outdir, "treewas_hits.csv"), row.names = FALSE)

key <- function(a, b) ifelse(a <= b, paste(a, b, sep = "|"), paste(b, a, sep = "|"))
pairs$k <- key(pairs$trait1, pairs$trait2)
out <- list()
for (t in TESTS) {
  h <- if (is.null(hits)) NULL else hits[hits$variant == t & hits$phenotype != hits$genotype, ]
  p <- rep(1, nrow(pairs)); d <- rep(0L, nrow(pairs))
  if (!is.null(h) && nrow(h)) {
    h$k <- key(h$phenotype, h$genotype)
    h <- h[h$k %in% pairs$k, ]
    h <- h[order(-abs(h$score)), ]
    h <- h[!duplicated(h$k), ]
    i <- match(pairs$k, h$k)
    p[!is.na(i)] <- h$pvalue[i[!is.na(i)]]
    d[!is.na(i)] <- as.integer(sign(h$score[i[!is.na(i)]]))
  }
  # a pair is only untested if neither of its traits ran successfully
  untested <- !(pairs$trait1 %in% ok_pheno | pairs$trait2 %in% ok_pheno)
  p[untested] <- NA; d[untested] <- 0L
  out[[t]] <- data.frame(variant = t, trait1 = pairs$trait1, trait2 = pairs$trait2,
                         pvalue = p, direction = d)
}
out <- do.call(rbind, out)
write.csv(out, file.path(args$outdir, "results.csv"), row.names = FALSE, na = "NA")
message("treeWAS: ", length(ok_pheno), " / ", length(phenos), " phenotype runs succeeded")
