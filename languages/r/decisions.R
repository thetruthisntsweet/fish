# From three tests to the verdicts: docs/confirmatory.md, sections 6 to 8 (LG1).
#
#     Rscript languages/r/decisions.R FOLDER
#
# Written from that page and not from the Python. Reads
#   FOLDER/r_two_way.csv  the estimate, standard error and degrees of freedom two_way.R found
#   FOLDER/families.csv   which tests make up each family, and what else its verdicts need
# and writes FOLDER/r_decisions.csv, one row a family. The bootstraps' intervals are read, since a
# second program would draw other games. Base R only: pt, qt and p.adjust do the statistics.

hypotheses <- c("H1a", "H2a", "H2c")
two_sided <- "H2c"

# Section 6. `shift` is added to the estimate: adding shift * d to every y does just that.
answer <- function(test, shift, two) {
  if (test$outcome != "tested") {
    return(list(testable = FALSE, r = NA, p = 1, lower = NA, low95 = NA, high95 = NA,
                low90 = NA, high90 = NA))
  }
  r <- test$estimate + shift
  z <- r / test$se
  p <- if (two) {
    min(1, 2 * pt(abs(z), test$df, lower.tail = FALSE))
  } else {
    pt(z, test$df, lower.tail = FALSE)
  }
  wide <- qt(0.975, test$df) * test$se
  narrow <- qt(0.95, test$df) * test$se
  list(testable = TRUE, r = r, p = p, lower = if (two) NA else r - narrow, low95 = r - wide,
       high95 = r + wide, low90 = r - narrow, high90 = r + narrow)
}

bounds <- function(text) as.numeric(strsplit(text, " ", fixed = TRUE)[[1]])

inside <- function(low, high, margin) !is.na(low) && !is.na(high) && low > -margin && high < margin

decide <- function(family, tests) {
  found <- lapply(hypotheses, function(h) {
    test <- tests[tests$case == family[[paste0(h, "_case")]], ]
    stopifnot(nrow(test) == 1)
    answer(test, family[[paste0(h, "_shift")]], h == two_sided)
  })
  names(found) <- hypotheses

  # Section 7. A comparison with something that is not a number is NA, and does not pass.
  blind <- bounds(family$hand_blind)
  using <- bounds(family$hand_using)
  passed <- isTRUE(all(blind < 0.01)) && isTRUE(all(using > 0.01)) && family$size_holds
  p <- vapply(found, function(x) x$p, 0)
  if (!passed) p["H2a"] <- 1
  adjusted <- p.adjust(p, method = "holm")
  verdict <- vapply(hypotheses, function(h) {
    x <- found[[h]]
    if (!x$testable) return("not testable")
    if (h == "H2a" && !passed) return("not interpretable")
    if (h == "H2a" && !(x$r > 0 && all(x$r > blind))) return("not supported")
    if (adjusted[[h]] <= 0.05) "supported" else "not supported"
  }, "")

  # Section 8.
  margin <- max(0.0140, 2.80 * family$se150)
  cohort <- found$H1a$testable && inside(found$H1a$low90, found$H1a$high90, margin) &&
    inside(family$cohort_low, family$cohort_high, margin)
  known <- inside(family$known_low, family$known_high, 0.0140)

  out <- list(family = family$family)
  for (h in hypotheses) {
    for (column in c("p", "lower", "low95", "high95", "low90", "high90")) {
      out[[paste(h, column, sep = "_")]] <- found[[h]][[column]]
    }
    out[[paste0(h, "_holm")]] <- adjusted[[h]]
    out[[paste0(h, "_verdict")]] <- verdict[[h]]
  }
  c(out, margin = margin, cohort_equivalent = cohort, known_equivalent = known)
}

main <- function(folder) {
  tests <- read.csv(file.path(folder, "r_two_way.csv"))
  families <- read.csv(file.path(folder, "families.csv"),
                       colClasses = c(hand_blind = "character", hand_using = "character"))
  answers <- lapply(seq_len(nrow(families)), function(i) {
    lapply(decide(families[i, ], tests), function(x) {
      if (is.numeric(x) && !is.na(x)) sprintf("%.17g", x) else as.character(x)
    })
  })
  table <- do.call(rbind, lapply(answers, as.data.frame))
  write.csv(table, file.path(folder, "r_decisions.csv"), row.names = FALSE, na = "")
  cat(nrow(table), "families decided in R\n")
}

folder <- commandArgs(trailingOnly = TRUE)
if (length(folder) != 1) stop("usage: Rscript decisions.R FOLDER")
main(folder)
