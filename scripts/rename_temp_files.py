#!/usr/bin/env python3
"""
Clean up tmpXXXX.pdf filenames in the FAISS metadata DB.

Old uploads stored the temp-file path as `file_name`, producing ugly names
like `tmpfwg94obb.pdf` in source citations. This script lets you rename them
in bulk via a simple mapping you provide.

Usage:
    # 1. List all temp filenames currently in the index
    python scripts/rename_temp_files.py --list

    # 2. Rename a temp file to a real name
    python scripts/rename_temp_files.py --rename tmpfwg94obb.pdf "IPC_1860.pdf"

    # 3. Rename ALL temp files to a single name (when you only uploaded one doc)
    python scripts/rename_temp_files.py --rename-all "IPC_1860.pdf"
"""

import argparse
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
DB = ROOT / "index" / "metadata.db"


def list_temp_files():
    if not DB.exists():
        sys.exit(f"DB not found at {DB}")
    with sqlite3.connect(DB) as conn:
        rows = conn.execute(
            "SELECT file_name, COUNT(*) FROM chunks "
            "WHERE file_name LIKE 'tmp%' "
            "GROUP BY file_name ORDER BY COUNT(*) DESC"
        ).fetchall()
    if not rows:
        print("No tmpXXXX filenames found — your index is clean.")
        return
    print(f"\nTemp filenames in index ({len(rows)} unique):\n")
    for name, count in rows:
        print(f"  {name}  →  {count} chunks")


def rename_one(old: str, new: str):
    if not DB.exists():
        sys.exit(f"DB not found at {DB}")
    with sqlite3.connect(DB) as conn:
        cur = conn.execute(
            "UPDATE chunks SET file_name = ? WHERE file_name = ?",
            (new, old),
        )
        conn.commit()
        # Also update the chunk_id prefix and metadata JSON's file_name field
        conn.execute(
            "UPDATE chunks SET chunk_id = REPLACE(chunk_id, ?, ?) WHERE chunk_id LIKE ?",
            (old, new, f"{old}%"),
        )
        conn.execute(
            "UPDATE chunks SET metadata = REPLACE(metadata, ?, ?)",
            (f'"file_name": "{old}"', f'"file_name": "{new}"'),
        )
        conn.commit()
    print(f"Renamed {cur.rowcount} chunks: {old} → {new}")


def rename_all(new: str):
    if not DB.exists():
        sys.exit(f"DB not found at {DB}")
    with sqlite3.connect(DB) as conn:
        cur = conn.execute(
            "UPDATE chunks SET file_name = ? WHERE file_name LIKE 'tmp%'",
            (new,),
        )
        conn.commit()
    print(f"Renamed {cur.rowcount} chunks to {new}")
    print("Note: chunk_ids and metadata JSON still contain old temp names "
          "(they're internal, not shown in UI). Use --rename per file for full clean.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true", help="List tmp filenames in index")
    parser.add_argument("--rename", nargs=2, metavar=("OLD", "NEW"), help="Rename a single tmp file")
    parser.add_argument("--rename-all", metavar="NEW", help="Rename ALL tmp files to NEW (use when you uploaded only one doc)")
    args = parser.parse_args()

    if args.list:
        list_temp_files()
    elif args.rename:
        rename_one(args.rename[0], args.rename[1])
    elif args.rename_all:
        rename_all(args.rename_all)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
