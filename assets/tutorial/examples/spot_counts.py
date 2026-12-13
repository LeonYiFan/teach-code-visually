umi = {"S": (2, 1), "T": (0, 3), "B": (0, 1)}

total = {k: sum(v) for k, v in umi.items()}
detected = {k: sum(x > 0 for x in v) for k, v in umi.items()}
keep = {k: n >= 3 for k, n in total.items()}
