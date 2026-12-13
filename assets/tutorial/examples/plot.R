# 教学模拟。使用基础 R，运行位置为 02_code。
source("toy.R", encoding = "UTF-8")
rows <- summarize_counts(columns)
shapes <- c('<svg xmlns="http://www.w3.org/2000/svg" width="700" height="278">',
            '<rect width="700" height="278" fill="white"/>',
            '<g font-family="sans-serif" font-size="20" fill="#142f47">',
            '<text x="24" y="28">Simulated data</text>',
            '<text x="230" y="28" fill="#226498">UMI count</text>',
            '<text x="450" y="28" fill="#00766b">Genes detected</text>')
for (i in seq_len(nrow(rows))) {
  y <- 48 + 76 * (i - 1)
  shapes <- c(shapes, sprintf('<text x="26" y="%d">%s</text>', y+32, rownames(rows)[i]))
  for (j in 1:2) {
    color <- c("#226498", "#00766b")[j]
    h <- y + 28 * (j - 1)
    w <- rows[i, j] * 175
    shapes <- c(shapes,
      sprintf('<rect x="76" y="%d" width="%d" height="22" fill="%s"/>', h, w, color),
      sprintf('<text x="%d" y="%d">%d</text>', 90+w, h+18, rows[i, j]))
  }
}
dir.create("../03_figures", showWarnings = FALSE)
writeLines(c(shapes, "</g></svg>"), "../03_figures/fig-01.svg")
