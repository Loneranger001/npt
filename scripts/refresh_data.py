#!/usr/bin/env python3
"""Refresh the local SQLite cache of congressional stock trades.

Usage:
    python scripts/refresh_data.py            # fetch live from House + Senate
    python scripts/refresh_data.py --sample   # load bundled sample data
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running this script directly from the repo root without `pip install -e .`
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(REPO_ROOT / ".env")

from app import ingest  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sample",
        action="store_true",
        help="Load bundled sample data instead of hitting the network",
    )
    args = parser.parse_args()

    summary = ingest.run(sample=args.sample)
    print(json.dumps(summary, indent=2))
    if summary.get("errors"):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
