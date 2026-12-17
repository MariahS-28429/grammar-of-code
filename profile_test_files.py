import csv
from collections import defaultdict
from pathlib import Path, PurePosixPath

COMMENTS_FILE = Path("Project/raw_comment_tokens.csv")
FILES_FILE = Path("Project/python_file_counts.csv")

def is_test_path(path):
    parts = [part.lower() for part in PurePosixPath(path).parts]
    filename = parts[-1] if parts else ""

    return (
        any(part in {"test", "tests"} for part in parts)
        or filename.startswith("test_")
        or filename.endswith("_test.py")
        or filename == "conftest.py"
    )

counts = defaultdict(lambda: {
    "test_files": 0,
    "test_code_lines": 0,
    "test_comment_lines": 0,
    "other_files": 0,
    "other_code_lines": 0,
    "other_comment_lines": 0,
})

with FILES_FILE.open(newline="", encoding="utf-8") as csv_file:
    for row in csv.DictReader(csv_file):
        group = "test" if is_test_path(row["path"]) else "other"
        item = counts[row["repository"]]

        item[f"{group}_files"] += 1
        item[f"{group}_code_lines"] += int(row["code_bearing_lines"])

with COMMENTS_FILE.open(newline="", encoding="utf-8") as csv_file:
    for row in csv.DictReader(csv_file):
        group = "test" if is_test_path(row["path"]) else "other"
        counts[row["repository"]][f"{group}_comment_lines"] += 1

for repository, item in sorted(counts.items()):
    print(
        f"{repository}: "
        f"tests = {item['test_files']:,} files, "
        f"{item['test_code_lines']:,} code lines, "
        f"{item['test_comment_lines']:,} comment lines; "
        f"other = {item['other_files']:,} files, "
        f"{item['other_code_lines']:,} code lines, "
        f"{item['other_comment_lines']:,} comment lines"
    )