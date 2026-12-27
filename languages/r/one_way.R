# The confirmatory tests' variance and degrees of freedom, one clustering at a time, by the
# package of one of the method's authors (LG1; docs/confirmatory.md, sections 2 to 5).
#
#   Rscript languages/r/one_way.R /tmp/r-check
#
# Reads cases.csv there, and nothing of ours but the data. Writes r_one_way.csv.
#
# The estimate, sum(y) / sum(d), is the slope of y / sqrt(d) on sqrt(d) with no intercept.

suppressPackageStartupMessages(library(dfadjust))

# dfadjust 1.1.0 stops with "incorrect number of dimensions" when a regression has one
# regressor, as ours has: `Q[ord, ]` turns a one-column matrix into a vector. This mends that
# one expression in a copy of the function, and refuses to run if it is not found exactly once.
mended <- function() {
  text <- deparse(dfadjust::dfadjustSE, width.cutoff = 500L)
  at <- grep("Q <- Q[ord, ]", text, fixed = TRUE)
  if (length(at) == 0L && any(grepl("Q[ord, , drop = FALSE]", text, fixed = TRUE))) {
    return(dfadjust::dfadjustSE)  # mended by the package itself
  }
  stopifnot(length(at) == 1L)
  text[at] <- sub("Q[ord, ]", "Q[ord, , drop = FALSE]", text[at], fixed = TRUE)
  f <- eval(parse(text = text))
  environment(f) <- environment(dfadjust::dfadjustSE)
  f
}
adjust <- mended()

one <- function(case, by) {
  root <- sqrt(case$d)
  fit <- lm(I(case$y / root) ~ 0 + root)
  cluster <- factor(case[[by]])
  # rho0 = TRUE: a negative correlation counts as none, as in section 4.
  with <- adjust(fit, cluster, IK = TRUE, rho0 = TRUE)
  without <- adjust(fit, cluster, IK = FALSE)
  data.frame(
    case = case$case[1], cluster = by,
    estimate = with$coefficients[1, "Estimate"],
    se = with$coefficients[1, "HC2 se"],
    df0 = without$coefficients[1, "df"],
    # The package gives a covariance; section 4's correlation is that over the mean square.
    rho = with$rho / (with$rho + with$sig),
    df = with$coefficients[1, "df"]
  )
}

# The package as published, without the mend: a second regressor that touches one added row
# only, in a cluster of its own, changes neither the first coefficient nor its variance.
published <- function(case, by) {
  x1 <- c(sqrt(case$d), 0)
  x2 <- c(rep(0, nrow(case)), 1)
  fit <- lm(c(case$y / sqrt(case$d), 0) ~ 0 + x1 + x2)
  got <- dfadjust::dfadjustSE(fit, factor(c(case[[by]], "added")), IK = FALSE)
  got$coefficients[1, c("HC2 se", "df")]
}

folder <- commandArgs(trailingOnly = TRUE)[1]
data <- read.csv(file.path(folder, "cases.csv"))
rows <- list()
for (case in split(data, data$case)) {
  for (by in c("player", "game")) {
    row <- one(case, by)
    same <- published(case, by)
    stopifnot(isTRUE(all.equal(unname(same), c(row$se, row$df0), tolerance = 1e-9)))
    rows[[length(rows) + 1L]] <- row
  }
}
out <- do.call(rbind, rows)
for (name in c("estimate", "se", "df0", "rho", "df")) {
  out[[name]] <- formatC(out[[name]], digits = 17, format = "g")
}
write.csv(out, file.path(folder, "r_one_way.csv"), row.names = FALSE, quote = FALSE)
cat(nrow(out), "answers, dfadjust", as.character(packageVersion("dfadjust")), "\n")
