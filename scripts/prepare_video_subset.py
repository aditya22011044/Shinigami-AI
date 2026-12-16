"""
Prepare a reduced FaceForensics++ video subset for training.

Creates  Data_Video_1/FaceForensics++_C23/  containing
  - 600 videos per folder   (60% of each 1000-video folder)
  - a csv/ folder filtered to only those 600 videos

Selection rule: take the first 600 files (sorted by name) of every folder.
Because original/ uses 000.mp4..999.mp4 and the manipulation folders use
<source_id>_<target_id>.mp4, this keeps the same source identities
(000..599) selected in EVERY folder, so original <-> manipulated pairs stay
aligned.

Run from the project root:
    python scripts/prepare_video_subset.py
"""

import csv
import shutil
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
SRC_ROOT = PROJECT_DIR / "Data_Video" / "FaceForensics++_C23"
DST_ROOT = PROJECT_DIR / "Data_Video_1" / "FaceForensics++_C23"

VIDEO_FOLDERS = [
    "original",
    "DeepFakeDetection",
    "Deepfakes",
    "Face2Face",
    "FaceShifter",
    "FaceSwap",
    "NeuralTextures",
]

PER_FOLDER = 600  # 60% of 1000


def select_videos():
    """Return {folder: [filenames]} and the set of 'folder/name' paths."""
    selected = {}
    selected_paths = set()
    for folder in VIDEO_FOLDERS:
        src_dir = SRC_ROOT / folder
        if not src_dir.is_dir():
            print("  WARNING: missing folder, skipping ->", src_dir)
            continue

        names = []
        for f in src_dir.iterdir():
            if f.is_file() and f.suffix.lower() == ".mp4":
                names.append(f.name)
        names.sort()
        chosen = names[:PER_FOLDER]

        selected[folder] = chosen
        for name in chosen:
            selected_paths.add(folder + "/" + name)

    return selected, selected_paths


def copy_videos(selected):
    for folder in VIDEO_FOLDERS:
        names = selected.get(folder, [])
        src_dir = SRC_ROOT / folder
        dst_dir = DST_ROOT / folder
        dst_dir.mkdir(parents=True, exist_ok=True)

        for name in names:
            shutil.copy2(src_dir / name, dst_dir / name)

        print("  {:<18} {} videos copied".format(folder, len(names)))


def filter_csv_files(selected_paths):
    src_csv = SRC_ROOT / "csv"
    dst_csv = DST_ROOT / "csv"
    dst_csv.mkdir(parents=True, exist_ok=True)

    for src in sorted(src_csv.iterdir()):
        if not src.is_file() or src.suffix.lower() != ".csv":
            continue

        with open(src, "r", newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))

        header = rows[0]

        # CSVs without a per-file "File Path" column (e.g. Mean_Data.csv)
        # are copied unchanged.
        if "File Path" not in header:
            shutil.copy2(src, dst_csv / src.name)
            print("  {:<26} copied unchanged (no File Path column)".format(src.name))
            continue

        path_col = header.index("File Path")

        kept = []
        for row in rows[1:]:
            if len(row) > path_col and row[path_col] in selected_paths:
                kept.append(row)

        # Rewrite with the unnamed first (index) column renumbered 0..N-1.
        with open(dst_csv / src.name, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            for i, row in enumerate(kept):
                row = list(row)
                if row:
                    row[0] = i
                writer.writerow(row)

        print("  {:<26} {} rows kept".format(src.name, len(kept)))


def main():
    if not SRC_ROOT.is_dir():
        raise SystemExit("Source not found: {}".format(SRC_ROOT))

    if DST_ROOT.exists():
        print("Removing existing {}".format(DST_ROOT))
        shutil.rmtree(DST_ROOT)
    DST_ROOT.mkdir(parents=True)

    print("Source : {}".format(SRC_ROOT))
    print("Dest   : {}".format(DST_ROOT))

    selected, selected_paths = select_videos()

    print("\nCopying videos ...")
    copy_videos(selected)

    print("\nFiltering CSV files ...")
    filter_csv_files(selected_paths)

    total = 0
    for names in selected.values():
        total = total + len(names)
    print("\nDone. {} videos and filtered CSVs written to {}".format(total, DST_ROOT))


if __name__ == "__main__":
    main()
