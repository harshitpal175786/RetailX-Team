"""Create isolated synthetic incident inputs without modifying source data."""
import argparse
import csv
from pathlib import Path
import shutil


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", default="work/wp7_incidents")
    a = p.parse_args()
    dest = Path(a.output)
    dest.mkdir(parents=True, exist_ok=False)
    sample = Path("tests/sample")
    shutil.copytree(sample, dest / "duplicate")
    schema = dest / "schema"
    schema.mkdir()
    source = sample / "sales_2026-10-15.csv"
    with source.open(encoding="utf-8", newline="") as src:
        rows = list(csv.reader(src))
    with (schema / source.name).open("x", encoding="utf-8", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(rows[0] + ["unexpected_column"])
        writer.writerows(row + ["test"] for row in rows[1:])
    print(f"Created synthetic fixtures in {dest}")


if __name__ == "__main__":
    main()
