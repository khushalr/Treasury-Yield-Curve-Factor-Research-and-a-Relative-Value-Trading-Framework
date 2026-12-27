"""Download and validate a complete dated market vintage."""
import argparse
from pathlib import Path
from src.desk.feeds import refresh


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("market"))
    parser.add_argument("--quotes", type=Path, help="Optional same-date clean bid/ask CSV")
    args = parser.parse_args()
    folder = refresh(args.root, args.quotes)
    print(folder)
    print((folder / "manifest.json").read_text())


if __name__ == "__main__":
    main()
