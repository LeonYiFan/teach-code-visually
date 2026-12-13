# 教学模拟。在 02_code 下运行 Rscript toy.R，或由其他示例脚本加载。
columns <- rbind(G1 = c(2, 0, 0), G2 = c(1, 3, 1))
colnames(columns) <- c("S", "T", "B")

summarize_counts <- function(x, threshold = 3) {
  totals <- colSums(x)
  data.frame(total = totals, detected = colSums(x > 0),
             keep = totals >= threshold, row.names = colnames(x))
}

if (sys.nframe() == 0L) print(summarize_counts(columns))
