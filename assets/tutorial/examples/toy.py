"""Simulated counts. Run with Python 3.8+ from 02_code."""
COLUMNS = {"S": (2, 1), "T": (0, 3), "B": (0, 1)}


def summarize(columns, threshold=3):
    return {key: (sum(values), sum(x > 0 for x in values), sum(values) >= threshold)
            for key, values in columns.items()}


if __name__ == "__main__":
    print("spot  total  detected  keep")
    for key, row in summarize(COLUMNS).items():
        print(key, *row)
