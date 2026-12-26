"""Compute corpus WER from a CSV with reference and hypothesis columns."""
import argparse
import csv
from pathlib import Path
import re


def tokens(text):
    return re.findall(r"\w+", text.casefold())


def edit_distance(a, b):
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j-1] + (x != y)))
        previous = current
    return previous[-1]


def score(path):
    errors = total = 0
    with path.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            reference, hypothesis = tokens(row["reference"]), tokens(row["hypothesis"])
            if not reference:
                raise ValueError("Each reference must contain at least one word.")
            errors += edit_distance(reference, hypothesis)
            total += len(reference)
    if not total:
        raise ValueError("No reference words found.")
    return {"word_errors": errors, "reference_words": total, "WER": errors / total}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    print(score(parser.parse_args().csv))
