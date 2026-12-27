"""Prepare only public inputs for Tenor. Reject private quotes and date regressions."""
import argparse
import json
from pathlib import Path

from src.desk.feeds import latest
from src.desk.report import dataset


def public_data(folder, previous=None):
    if (folder / "quotes.csv").exists():
        raise ValueError("Refusing to publish a quote file.")
    data = dataset(folder)
    if data["quotes"] or data["meta"].get("quotes"):
        raise ValueError("Refusing to publish quote-derived rows.")
    if previous:
        old = previous["meta"]["dates"]
        if any(d < old[k] for k, d in data["meta"]["dates"].items()):
            raise ValueError("Refusing to regress a source date.")
    for row in data["cmt"]:
        row["log"] = [round(v, 13) for v in row["log"]]
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prior = json.loads(args.output.read_text()) if args.output.exists() else None
    data = public_data(latest(args.root), prior)
    args.output.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")) + "\n")
    print(data["meta"]["dates"])


if __name__ == "__main__":
    main()
