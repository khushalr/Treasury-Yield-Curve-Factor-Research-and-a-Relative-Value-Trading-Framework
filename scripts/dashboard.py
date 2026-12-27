"""Build the portable desk. Optionally refresh now and on weekdays at 18:30 ET."""
import argparse
from datetime import datetime, time
from pathlib import Path
from time import sleep
import sys
import webbrowser

from src.desk.feeds import latest, refresh, NY
from src.desk.report import build


def due(now, done):
    return now.weekday() < 5 and now.time() >= time(18, 30) and now.date() != done


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("market"))
    p.add_argument("--output", type=Path, default=Path("reports/Tenor.html"))
    p.add_argument("--quotes", type=Path, help="Optional dated CSV refreshed by your quote provider")
    p.add_argument("--refresh", action="store_true", help="Fetch all inputs before building")
    p.add_argument("--watch", action="store_true", help="Refresh now and each weekday while running")
    p.add_argument("--open", action="store_true", help="Open the first successful build")
    args = p.parse_args()
    if args.quotes and not (args.refresh or args.watch):
        p.error("--quotes requires --refresh or --watch")
    done, launch = None, args.open
    while True:
        try:
            if args.refresh or args.watch:
                folder = refresh(args.root, args.quotes)
            else:
                folder = latest(args.root)
            build(folder, args.output)
            now = datetime.now(NY)
            if due(now, done):
                done = now.date()
            print(f"{now.isoformat()}  {folder.name}  {args.output}", flush=True)
            if launch:
                webbrowser.open(args.output.resolve().as_uri())
                launch = False
        except Exception as exc:
            if not args.watch:
                raise
            print(f"Refresh failed. Keeping the last report. {exc}", file=sys.stderr, flush=True)
            sleep(1800)
            continue
        if not args.watch:
            break
        while not due(datetime.now(NY), done):
            sleep(30)


if __name__ == "__main__":
    main()
