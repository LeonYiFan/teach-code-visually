umi <- rbind(G1 = c(2, 0, 0), G2 = c(1, 3, 1))
colnames(umi) <- c("S", "T", "B")

total <- colSums(umi)
detected <- colSums(umi > 0)
keep <- total >= 3
