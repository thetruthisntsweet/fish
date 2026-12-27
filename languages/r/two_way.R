# The two-way test of docs/confirmatory.md, sections 1 to 5, with every matrix written out (LG1).
#
#     Rscript languages/r/two_way.R FOLDER
#
# Written from that page and not from the Python. Reads FOLDER/two_way_cases.csv (case, y, d,
# player, game; no player means a game row) and writes FOLDER/r_two_way.csv.
#
# It is slow on purpose. For n rows it builds the n by n matrices Q and Omega and takes the traces
# as they are defined, so there is little algebra in which to go wrong. Base R only.

# One column for each cluster, 1 where the row is in it. Rows with no cluster (NA) are all 0.
membership <- function(cluster) {
  z <- outer(cluster, unique(cluster[!is.na(cluster)]), "==")
  z[is.na(z)] <- FALSE
  z * 1
}

same <- function(cluster) {
  s <- outer(cluster, cluster, "==")
  s[is.na(s)] <- FALSE
  s
}

# Section 3, for one clustering.
part <- function(z, e, d) {
  size <- abs(d)
  q <- colSums(z * d) / sum(d)
  m <- sweep(z, 2, q) # each cluster's residual total is a column of m times the errors
  w <- colSums(z * size)
  v <- colSums(m^2 * size) # its variance when the errors' variances are |d|
  stopifnot(all(abs(v - (w - 2 * q * w + q^2 * sum(size))) <= 1e-9 * sum(size)))
  if (any(v <= 1e-12 * sum(size))) {
    return(NULL)
  }
  list(m = m, factor = w / v, variance = sum(w / v * colSums(z * e)^2) / sum(d)^2)
}

# Section 4, for one clustering, before the limit on the two together.
correlation <- function(alike, e, d) {
  keep <- d != 0
  u <- e[keep] / sqrt(abs(d[keep]))
  pairs <- alike[keep, keep]
  diag(pairs) <- FALSE
  if (sum(pairs) == 0 || mean(u^2) == 0) {
    return(0)
  }
  min(max(sum(outer(u, u) * pairs) / (sum(pairs) * mean(u^2)), 0), 0.95)
}

quadratic <- function(p) p$m %*% (p$factor * t(p$m))

trace_of_product <- function(a, b) sum(a * t(b))

two_way <- function(y, d, player, game) {
  counted <- y != 0 | d != 0 # section 9
  y <- y[counted]
  d <- d[counted]
  player <- player[counted]
  game <- game[counted]
  out <- list(players = length(unique(player[!is.na(player)])), games = length(unique(game)),
              estimate = NA, v_player = NA, v_game = NA, v_seat = NA, se = NA, replaced = NA,
              rho_player = NA, rho_game = NA, df = NA, outcome = "tested")
  stopped <- function(why) {
    out$outcome <- why
    out
  }

  # Section 6's order of what cannot be tested.
  if (sum(d) == 0) return(stopped("no denominator"))
  out$estimate <- sum(y) / sum(d)
  if (out$players < 2) return(stopped("one player"))
  if (out$games < 2) return(stopped("one game"))
  e <- y - out$estimate * d
  seat <- ifelse(is.na(player), NA, seq_along(y))
  parts <- list(player = part(membership(player), e, d), game = part(membership(game), e, d),
                seat = part(membership(seat), e, d))
  if (any(vapply(parts, is.null, TRUE))) return(stopped("one cluster"))
  out$v_player <- parts$player$variance
  out$v_game <- parts$game$variance
  out$v_seat <- parts$seat$variance
  variance <- out$v_player + out$v_game - out$v_seat
  out$replaced <- variance < 0
  if (out$replaced) {
    larger <- if (out$v_player >= out$v_game) "player" else "game"
    q <- quadratic(parts[[larger]])
    variance <- parts[[larger]]$variance
  } else {
    q <- quadratic(parts$player) + quadratic(parts$game) - quadratic(parts$seat)
  }
  # The same variance as a quadratic form in the residuals: section 5's Q is the right one.
  stopifnot(abs(sum(e * (q %*% e)) / sum(d)^2 - variance) <=
              1e-8 * (out$v_player + out$v_game + out$v_seat))
  out$se <- sqrt(variance)
  if (variance == 0) return(stopped("no error"))

  rho <- c(correlation(same(player), e, d), correlation(same(game), e, d))
  if (sum(rho) > 0.95) rho <- rho * 0.95 / sum(rho)
  out$rho_player <- rho[1]
  out$rho_game <- rho[2]

  omega <- outer(sqrt(abs(d)), sqrt(abs(d))) *
    ((1 - sum(rho)) * diag(length(d)) + rho[1] * same(player) + rho[2] * same(game))
  q_omega <- q %*% omega
  out$df <- sum(diag(q_omega))^2 / trace_of_product(q_omega, q_omega)
  if (!(out$df > 0)) return(stopped("no freedom"))
  out
}

main <- function(folder) {
  data <- read.csv(file.path(folder, "two_way_cases.csv"),
                   colClasses = c("character", "numeric", "numeric", "integer", "integer"))
  tables <- split(data, factor(data$case, levels = unique(data$case)))
  answers <- lapply(names(tables), function(name) {
    rows <- tables[[name]]
    c(case = name, lapply(two_way(rows$y, rows$d, rows$player, rows$game), function(x) {
      if (is.double(x) && !is.na(x)) sprintf("%.17g", x) else as.character(x)
    }))
  })
  table <- do.call(rbind, lapply(answers, as.data.frame))
  write.csv(table, file.path(folder, "r_two_way.csv"), row.names = FALSE, na = "")
  cat(nrow(table), "tests worked out in R\n")
}

folder <- commandArgs(trailingOnly = TRUE)
if (length(folder) != 1) stop("usage: Rscript two_way.R FOLDER")
main(folder)
