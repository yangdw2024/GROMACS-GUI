# -*- coding: utf-8 -*-
"""Extract a local GROMACS .rar/.zip archive into a configurable destination directory."""

import argparse
import os
from pathlib import Path

import pyunpack


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Extract a GROMACS archive (.rar/.zip) into the destination directory."
    )
    parser.add_argument(
        "archive_path",
        nargs="?",
        default=os.environ.get("GMX_ARCHIVE_PATH", ""),
        help="Path to archive file (or set GMX_ARCHIVE_PATH)",
    )
    parser.add_argument(
        "--dest",
        default=os.environ.get("GMX_ROOT_DIR", str(repo_root)),
        help="Destination directory (default: repository root or GMX_ROOT_DIR)",
    )
    args = parser.parse_args()

    if not args.archive_path or not os.path.isfile(args.archive_path):
        raise FileNotFoundError(
            f"Archive not found: {args.archive_path!r}. Pass archive_path or set GMX_ARCHIVE_PATH."
        )

    dest = Path(args.dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    pyunpack.Archive(str(Path(args.archive_path).resolve())).extractall(str(dest))
    print(f"Extraction completed -> {dest}")


if __name__ == "__main__":
    main()
