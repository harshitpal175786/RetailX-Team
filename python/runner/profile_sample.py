"""Bounded CSV profiling for development diagnostics."""
import argparse
import json


def main():
    import pandas as pd

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    parser.add_argument("--rows", type=int, default=1000)
    args = parser.parse_args()
    if not 1 <= args.rows <= 10000:
        parser.error("--rows must be between 1 and 10000")
    frame = pd.read_csv(args.csv, nrows=args.rows)
    print(json.dumps({"sample_rows": len(frame), "columns": {
        col: {"dtype": str(frame[col].dtype), "nulls": int(frame[col].isna().sum())}
        for col in frame.columns
    }}))


if __name__ == "__main__":
    main()
