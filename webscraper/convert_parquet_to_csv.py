"""Convert a Parquet domain list to the scraper's CSV input format."""
import argparse
from pathlib import Path

import pandas as pd


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Parquet file with a root_domain column")
    parser.add_argument(
        "destination",
        type=Path,
        nargs="?",
        default=Path("data/domains.csv"),
        help="CSV output path (default: data/domains.csv)",
    )
    args = parser.parse_args()

    domains = pd.read_parquet(args.source, columns=["root_domain"])
    args.destination.parent.mkdir(parents=True, exist_ok=True)
    domains.to_csv(args.destination, index=False)
    print(f"Converted {len(domains)} domains to {args.destination}")


if __name__ == "__main__":
    main()
