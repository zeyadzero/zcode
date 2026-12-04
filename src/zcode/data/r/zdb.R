# zdb.R — Z Code Lua/R debugger core for R.
# Pure R, no packages. Breakpoint injection via parse(keep.source=TRUE) + srcrefs:
# a .zdb_break(line) call is injected before every statement, so breakpoints and
# stepping are real. Protocol over fds: commands in on ZDB_CMD_FD, events out on
# ZDB_EVT_FD (tab-separated), target program output stays on stdout/stderr.
#
# Env: ZDB_TARGET (file to debug), ZDB_BPS (comma-separated initial breakpoint
# lines), ZDB_CMD_FD, ZDB_EVT_FD. Optional ZDB_ENTRY_ONLY=1 to skip injection
# (plain run).

.zdb <- new.env()
.zdb$bp_lines <- integer(0)
.zdb$bp_cond <- character(0)   # parallel to bp_lines; "" = unconditional
.zdb_truthy <- function(v) {
  if (is.logical(v) && length(v) == 1 && !is.na(v)) return(isTRUE(v))
  if (is.numeric(v) && length(v) == 1 && !is.na(v)) return(v != 0)
  FALSE
}
# starts in step mode so the run stops at the first statement (entry stop);
# the adapter resumes with continue/step/next/out from there
.zdb$mode <- "step"            # continue | step | next | out
.zdb$stop_depth <- 0L
.zdb$running <- TRUE

.zdb_open <- function() {
  cmd_fd <- Sys.getenv("ZDB_CMD_FD")
  evt_fd <- Sys.getenv("ZDB_EVT_FD")
  .zdb$cmd_con <- file(sprintf("/proc/self/fd/%s", cmd_fd), open = "r", blocking = TRUE)
  .zdb$evt_con <- file(sprintf("/proc/self/fd/%s", evt_fd), open = "w", blocking = TRUE)
}

zdb_emit <- function(...) {
  writeLines(paste(..., sep = "\t"), .zdb$evt_con)
  flush(.zdb$evt_con)
}

.zdb_fmt_val <- function(v) {
  out <- tryCatch(capture.output(str(v, max.level = 1, give.attr = FALSE)),
                  error = function(e) paste0("<", conditionMessage(e), ">"))
  s <- paste(out, collapse = " | ")
  s <- gsub("\t", " ", s, fixed = TRUE)
  if (nchar(s) > 200) s <- paste0(substr(s, 1, 200), "...")
  s
}

.zdb_send_vars <- function(env) {
  nms <- ls(envir = env, all.names = FALSE)
  nms <- nms[!startsWith(nms, ".zdb")]
  if (length(nms) == 0) { zdb_emit("vars", "0"); return(invisible()) }
  for (nm in nms) {
    v <- tryCatch(get(nm, envir = env), error = function(e) structure(list(), class = "error"))
    zdb_emit("var", nm, class(v)[1], .zdb_fmt_val(v))
  }
  zdb_emit("vars", as.character(length(nms)))
}

.zdb_send_stack <- function() {
  calls <- sys.calls()
  n <- length(calls)
  if (n <= 1) { zdb_emit("stack", "0"); return(invisible()) }
  k <- 0L
  for (i in seq_len(n - 1)) {   # skip .zdb_break itself (last frame)
    txt <- tryCatch(paste(deparse(calls[[i]], nlines = 1), collapse = " "),
                    error = function(e) "<call>")
    txt <- gsub("\t", " ", txt, fixed = TRUE)
    if (nchar(txt) > 120) txt <- paste0(substr(txt, 1, 120), "...")
    zdb_emit("frame", as.character(i), txt)
    k <- k + 1L
  }
  zdb_emit("stack", as.character(k))
}

.zdb_cmd_loop <- function(line, env, depth) {
  repeat {
    cmd <- tryCatch(readLines(.zdb$cmd_con, n = 1, warn = FALSE),
                    error = function(e) character(0))
    if (length(cmd) == 0) { .zdb$running <- FALSE; quit(save = "no", status = 0, runLast = FALSE) }
    parts <- strsplit(cmd, "\t", fixed = TRUE)[[1]]
    op <- parts[1]
    if (op == "continue") { .zdb$mode <- "continue"; return(invisible()) }
    if (op == "step")     { .zdb$mode <- "step"; return(invisible()) }
    if (op == "next")     { .zdb$mode <- "next"; .zdb$stop_depth <- depth; return(invisible()) }
    if (op == "out")      { .zdb$mode <- "out"; .zdb$stop_depth <- depth; return(invisible()) }
    if (op == "variables") { .zdb_send_vars(env); next }
    if (op == "stack")    { .zdb_send_stack(); next }
    if (op == "eval") {
      expr_text <- paste(parts[-1], collapse = "\t")
      res <- tryCatch(eval(parse(text = expr_text), envir = env),
                      error = function(e) structure(list(msg = conditionMessage(e)), class = "zdb_error"))
      if (inherits(res, "zdb_error")) zdb_emit("eval", "error", gsub("\t", " ", res$msg, fixed = TRUE))
      else zdb_emit("eval", "ok", .zdb_fmt_val(res))
      next
    }
    if (op == "setbps") {
      # parts after the op come in line,condition pairs; the adapter
      # already stripped tabs/newlines from conditions
      args <- parts[-1]
      # strsplit drops a trailing empty field: an unconditional last breakpoint arrives as an odd count
      if (length(args) %% 2L == 1L) args <- c(args, "")
      nl <- length(args) %/% 2L
      lns <- suppressWarnings(as.integer(args[seq_len(nl) * 2L - 1L]))
      cnds <- args[seq_len(nl) * 2L]
      keep <- !is.na(lns)
      .zdb$bp_lines <- lns[keep]
      .zdb$bp_cond <- cnds[keep]
      zdb_emit("bps", paste(.zdb$bp_lines, collapse = ","))
      next
    }
    if (op == "quit") { .zdb$running <- FALSE; quit(save = "no", status = 0, runLast = FALSE) }
  }
}

.zdb_break <- function(line) {
  if (!.zdb$running) return(invisible())
  depth <- length(sys.calls())
  m <- .zdb$mode
  stop <- FALSE
  if (m == "step") stop <- TRUE
  else if (m == "next" && depth <= .zdb$stop_depth) stop <- TRUE
  else if (m == "out" && depth < .zdb$stop_depth) stop <- TRUE
  env <- parent.frame()
  if (!stop && length(.zdb$bp_lines) > 0) {
    hit <- match(line, .zdb$bp_lines)
    if (!is.na(hit)) {
      cond <- .zdb$bp_cond[hit]
      if (is.na(cond) || cond == "") {
        stop <- TRUE
      } else {
        ok <- tryCatch(.zdb_truthy(eval(parse(text = cond), envir = env)),
                       error = function(e) FALSE)
        if (ok) stop <- TRUE
      }
    }
  }
  if (!stop) return(invisible())
  zdb_emit("stopped", as.character(line), as.character(depth))
  .zdb_cmd_loop(line, env, depth)
  invisible()
}

# Inject .zdb_break(line) before every statement of every `{` block.
zdb_inject <- function(expr) {
  if (is.call(expr)) {
    head <- as.character(expr[[1]])[1]
    if (identical(head, "{")) {
      # srcrefs for a `{` block live in attr(block, "srcref"): a list whose
      # i-th entry matches the i-th element of the block call.
      sr_list <- attr(expr, "srcref")
      have_sr <- is.list(sr_list) && length(sr_list) == length(expr)
      out <- list(expr[[1]])
      for (i in 2:length(expr)) {
        st <- expr[[i]]
        sr <- if (have_sr) sr_list[[i]] else attr(st, "srcref")
        if (!is.null(sr)) {
          line <- sr[[1]]
          out[[length(out) + 1]] <- bquote(.zdb_break(.(line)))
        }
        out[[length(out) + 1]] <- zdb_inject(st)
      }
      return(as.call(out))
    }
    return(as.call(lapply(expr, zdb_inject)))
  }
  expr
}

zdb_main <- function() {
  .zdb_open()
  bps <- suppressWarnings(as.integer(strsplit(Sys.getenv("ZDB_BPS"), ",", fixed = TRUE)[[1]]))
  .zdb$bp_lines <- bps[!is.na(bps)]
  .zdb$bp_cond <- rep("", length(.zdb$bp_lines))
  target <- Sys.getenv("ZDB_TARGET")
  exprs <- parse(target, keep.source = TRUE)
  entry_only <- identical(Sys.getenv("ZDB_ENTRY_ONLY"), "1")
  genv <- globalenv()
  status <- 0L
  # srcrefs for the top-level expression vector live in attr(exprs,"srcref")
  # as a list with one entry per expression.
  top_sr <- attr(exprs, "srcref")
  for (i in seq_along(exprs)) {
    st <- exprs[[i]]
    sr <- if (is.list(top_sr) && length(top_sr) >= i) top_sr[[i]] else attr(st, "srcref")
    err <- tryCatch({
      if (!is.null(sr) && !entry_only) {
        eval(bquote(.zdb_break(.(sr[[1]]))), envir = genv)
      } else if (!is.null(sr) && entry_only && i == 1) {
        eval(bquote(.zdb_break(.(sr[[1]]))), envir = genv)
      }
      if (!.zdb$running) break
      eval(if (entry_only) st else zdb_inject(st), envir = genv)
      NULL
    }, error = function(e) e)
    if (!is.null(err)) {
      msg <- gsub("\t", " ", conditionMessage(err), fixed = TRUE)
      ln <- if (!is.null(sr)) as.character(sr[[1]]) else "?"
      zdb_emit("error", ln, msg)
      status <- 1L
      break
    }
    if (!.zdb$running) break
  }
  zdb_emit("exited", as.character(status))
  quit(save = "no", status = status, runLast = FALSE)
}

zdb_main()
