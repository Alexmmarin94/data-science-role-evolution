import argparse
from datetime import date
from pathlib import Path

from .pipeline import run
from .report import publish

if __name__ == "__main__":
    cli = argparse.ArgumentParser(
        description="Extract duty and skill context locally or publish approved counts."
    )
    cli.add_argument("day", type=lambda s: date.fromisoformat(s).isoformat())
    cli.add_argument("--data", type=Path, default=Path("data"))
    cli.add_argument(
        "--publish",
        type=Path,
        metavar="HISTORY",
        help="Publish an already computed result against the matching public report",
    )
    args = cli.parse_args()
    if args.publish:
        publish(args.data, args.day, args.publish)
    else:
        run(args.data, args.day)
