# One sample per call. A well with insufficient QC-passing cells remains uncalled.
suppressPackageStartupMessages({
  library(Matrix)
  library(SingleCellExperiment)
  library(scDblFinder)
  library(BiocParallel)
})
args <- commandArgs(TRUE)
stopifnot(length(args) == 3L, packageVersion("scDblFinder") == "1.24.0")
f <- file(args[1], "rb")
ints <- function(n, size=4L) readBin(f, "integer", n=n, size=size,
                                    signed=(size == 4L), endian="little")
hdr <- ints(3L)
n <- hdr[2]
ptr <- ints(n+1L)
idx <- ints(hdr[3], 2L)
counts <- ints(hdr[3], 2L)
well <- ints(n)
pass <- ints(n, 1L)
stopifnot(length(pass) == n, all(pass %in% 0:1), length(ints(1)) == 0)
close(f)
x <- new("dgCMatrix", Dim=hdr[1:2], p=ptr, i=idx, x=as.numeric(counts))
dimnames(x) <- list(paste0("g", seq_len(nrow(x))), paste0("i", seq_len(n)))
status <- rep(-1L, n)
for (cells in split(which(pass == 1L), well[pass == 1L])) {
  if (length(cells) < 100L) next
  seed <- as.integer(args[3]) + well[cells[1]]
  y <- x[, cells, drop=FALSE]
  y <- y[Matrix::rowSums(y) > 0, , drop=FALSE]
  set.seed(seed)
  z <- scDblFinder(y, clusters=FALSE, verbose=FALSE,
                   BPPARAM=SerialParam(RNGseed=seed, progressbar=FALSE))
  stopifnot(identical(colnames(z), colnames(y)), all(is.finite(z$scDblFinder.score)),
            all(z$scDblFinder.class %in% c("singlet", "doublet")))
  status[cells] <- as.integer(z$scDblFinder.class == "doublet")
}
stopifnot(any(status == 0L))
writeBin(status, args[2], size=4L, endian="little")
