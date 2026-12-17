import csv
from collections import defaultdict
from pathlib import Path

FILE_OUTPUT = Path("Project/python_file_counts.csv")

files_by_repository = defaultdict(list)

with FILE_OUTPUT.open(newline="", encoding="utf-8") as csv_file:
    for row in csv.DictReader(csv_file):
        row["code_bearing_lines"] = int(row["code_bearing_lines"])
        row["physical_lines"] = int(row["physical_lines"])
        files_by_repository[row["repository"]].append(row)

for repository, files in sorted(files_by_repository.items()):
    total_code_lines = sum(
        row["code_bearing_lines"] for row in files
    )

    print(
        f"\n{repository}: {len(files):,} Python files; "
        f"{total_code_lines:,} code-bearing lines"
    )
    print("Largest five files by code-bearing lines:")

    largest_files = sorted(
        files,
        key=lambda row: row["code_bearing_lines"],
        reverse=True,
    )[:5]

    for row in largest_files:
        print(
            f"  {row['code_bearing_lines']:>9,} lines  "
            f"{row['path']}"
        )