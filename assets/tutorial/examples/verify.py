"""Check the simulated example, without executing a user-supplied script."""
from toy import COLUMNS, summarize


def verify():
    expected = {"S": (3, 2, True), "T": (3, 1, True), "B": (1, 1, False)}
    if summarize(COLUMNS) != expected:
        raise ValueError("Counts or threshold mismatch")
    changed = dict(COLUMNS, T=(1, 3))
    if summarize(changed)["T"] != (4, 2, True):
        raise ValueError("Newly detected gene was not counted")
    if any(row[2] for row in summarize(COLUMNS, threshold=4).values()):
        raise ValueError("Threshold boundary mismatch")
    print("3 checks passed")


if __name__ == "__main__":
    verify()
