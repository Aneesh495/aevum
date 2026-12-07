"""Verify that the built Aevum wheel contains the exact protocol inputs."""

import argparse
from collections import Counter
from pathlib import Path
from zipfile import ZipFile


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]
    with ZipFile(args.wheel) as wheel:
        counts = Counter(wheel.namelist())
        for name in ("experiment-v1.json", "sources.json", "wpp-cohort.json"):
            member = f"aevum/resources/{name}"
            if counts[member] > 1:
                parser.exit(1, f"Duplicate wheel resource: {member}\n")
            try:
                actual = wheel.read(member)
            except KeyError:
                parser.exit(1, f"Missing wheel resource: {member}\n")
            if actual != (source / member).read_bytes():
                parser.exit(1, f"Wheel resource differs from source: {member}\n")


if __name__ == "__main__":
    main()
