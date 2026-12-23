"""Compare a local copy of the original challenge package with the team reference."""
import hashlib
import json
from pathlib import Path
import argparse

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Path to original data/raw directory")
    folder = parser.parse_args().folder
    if not folder.is_dir():
        parser.error("Supply the data/raw folder from your original package.")
    expected = json.loads(Path(__file__).with_name("source_files.json").read_text())
    actual = {p.name: p for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")}
    problems = []
    for name, reference in expected.items():
        if name not in actual:
            problems.append("missing " + name)
        elif digest(actual[name]) != reference["sha256"]:
            problems.append("changed " + name)
    problems += ["extra " + n for n in sorted(actual.keys() - expected.keys())]
    if problems:
        print(*problems, sep="\n")
        return 1
    print(f"PASS - {len(expected)} original files match the team reference")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
