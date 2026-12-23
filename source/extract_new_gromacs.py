# -*- coding: utf-8 -*-
"""Safely extract a GROMACS .zip release archive (Zip Slip protected)."""

import argparse
import os
import zipfile
from pathlib import Path

from core.io_safety import safe_extract_zip


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Extract a GROMACS release archive into the gromacs/ directory."
    )
    parser.add_argument(
        "zip_path",
        nargs="?",
        default=os.environ.get("GMX_ARCHIVE_PATH", ""),
        help="Path to GROMACS .zip archive (or set GMX_ARCHIVE_PATH)",
    )
    parser.add_argument(
        "--dest",
        default=os.environ.get("GMX_ROOT_DIR", str(repo_root / "gromacs")),
        help="Destination directory (default: <repo>/gromacs)",
    )
    args = parser.parse_args()

    if not args.zip_path or not os.path.isfile(args.zip_path):
        raise FileNotFoundError(
            f"Archive not found: {args.zip_path!r}. Pass zip_path or set GMX_ARCHIVE_PATH."
        )

    extract_dir = Path(args.dest).resolve()
    extract_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(args.zip_path, "r") as z:
        extracted = safe_extract_zip(z, extract_dir)
        print(f"解压完成，共解压 {len(extracted)} 个文件 -> {extract_dir}")

    for item in sorted(extract_dir.iterdir()):
        if item.is_dir():
            print(f"目录: {item.name}")


if __name__ == "__main__":
    main()
