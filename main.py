from __future__ import annotations

import argparse
import logging
import os
import sys

from api_price_hub.aggregator import collect
from api_price_hub.report import to_json, to_csv, to_markdown, to_html


def setup_logging(verbose: bool):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description="Collect and compare public model prices from API relay sites.")
    parser.add_argument("--output-dir", "-o", default="output", help="Directory to write reports into")
    parser.add_argument("--format", "-f", choices=["all", "json", "csv", "markdown"], default="all",
                        help="Output format")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")
    args = parser.parse_args(argv)

    setup_logging(args.verbose)

    items = collect()
    if not items:
        logging.warning("No items collected. Some sources may be unavailable or blocked. Reports will still be generated.")

    os.makedirs(args.output_dir, exist_ok=True)

    wrote = []
    if args.format in ("all", "json"):
        path = os.path.join(args.output_dir, "prices.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(to_json(items))
        wrote.append(path)
    if args.format in ("all", "csv"):
        path = os.path.join(args.output_dir, "prices.csv")
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(to_csv(items))
        wrote.append(path)
    if args.format in ("all", "markdown"):
        path = os.path.join(args.output_dir, "prices.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(to_markdown(items))
        wrote.append(path)
        # Also emit an HTML page for GitHub Pages
        html_path = os.path.join(args.output_dir, "index.html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(to_html(items))
        wrote.append(html_path)
        # For GitHub Pages
        nojekyll = os.path.join(args.output_dir, ".nojekyll")
        with open(nojekyll, "w", encoding="utf-8") as f:
            f.write("")
        wrote.append(nojekyll)

    for p in wrote:
        print(f"Wrote {p}")
    print(f"Total models: {len(items)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
