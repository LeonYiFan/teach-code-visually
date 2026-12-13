# 只检查教学模拟，不执行用户原始脚本。
source("toy.R", encoding = "UTF-8")
out <- summarize_counts(columns)
stopifnot(all(out$total == c(3, 3, 1)),
          all(out$detected == c(2, 1, 1)),
          identical(out$keep, c(TRUE, TRUE, FALSE)))
changed <- columns
changed["G1", "T"] <- 1
out2 <- summarize_counts(changed)
stopifnot(out2["T", "total"] == 4, out2["T", "detected"] == 2)
stopifnot(!any(summarize_counts(columns, threshold = 4)$keep))
message("3 checks passed")
