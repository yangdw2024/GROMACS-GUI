import argparse
import os
import zipfile
from pathlib import Path


def main():
    repo_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Extract a GROMACS release archive into the gromacs/ directory.")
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

    extract_dir = args.dest
    os.makedirs(extract_dir, exist_ok=True)

    with zipfile.ZipFile(args.zip_path, "r") as z:
        z.extractall(extract_dir)
        print(f"解压完成，共解压 {len(z.namelist())} 个文件 -> {extract_dir}")

    for item in sorted(os.listdir(extract_dir)):
        item_path = os.path.join(extract_dir, item)
        if os.path.isdir(item_path):
            print(f"目录: {item}")


if __name__ == "__main__":
    main()
