#!/usr/bin/env python3
"""
Import all fichas técnicas recipes from Excel into HeartyFlow SQLite.

Usage:
    python scripts/import_fichas.py
    python scripts/import_fichas.py --file "FICHAS TECNICAS/Fichas Técnicas.xlsx"
    python scripts/import_fichas.py --dry-run
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.fichas_importer import (
    discover_fichas_files,
    format_import_report,
    import_fichas_excel,
)
from utils.config import DEFAULT_FICHAS_FILE


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Import Hearty Meals fichas técnicas into HeartyFlow SQLite."
    )
    parser.add_argument(
        "--file",
        "-f",
        type=Path,
        default=None,
        help=f"Path to Excel workbook (default: {DEFAULT_FICHAS_FILE})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse the file without writing to the database.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List discovered fichas Excel files and exit.",
    )
    args = parser.parse_args()

    if args.list:
        files = discover_fichas_files()
        if not files:
            print("No fichas Excel files found.")
            return 1
        print("Discovered fichas files:")
        for f in files:
            print(f"  - {f}")
        return 0

    try:
        result = import_fichas_excel(args.file, dry_run=args.dry_run)
    except FileNotFoundError as exc:
        print(f"Error: {exc}")
        return 1
    except Exception as exc:
        print(f"Import failed: {exc}")
        return 1

    print(format_import_report(result))
    if args.dry_run:
        print("\n(Dry run — no changes written to database.)")
    return 0 if result.recipes_imported > 0 or args.dry_run else 1


if __name__ == "__main__":
    raise SystemExit(main())