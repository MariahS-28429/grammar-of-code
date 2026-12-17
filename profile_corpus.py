import csv
import re
from collections import defaultdict
from pathlib import Path

COMMENTS_FILE = Path("Project/raw_comment_tokens.csv")
FILES_FILE = Path("Project/python_file_counts.csv")
OUTPUT_FILE = Path("Project/corpus_profile.csv")

profile = defaultdict(lambda: {
    "comment_tokens": 0,
    "inline_tokens": 0,
    "standalone_tokens": 0,
    "comment_words": 0,
    "python_files": 0,
    "code_bearing_lines": 0,
    "physical_lines": 0,
})

word_pattern = re.compile(r"\b\w+(?:['’]\w+)?\b", re.UNICODE)

with COMMENTS_FILE.open(newline="", encoding="utf-8") as csv_file:
    for row in csv.DictReader(csv_file):
        repository = row["repository"]
        item = profile[repository]

        item["comment_tokens"] += 1
        item[f"{row['position']}_tokens"] += 1
        item["comment_words"] += len(
            word_pattern.findall(row["comment_text"])
        )

with FILES_FILE.open(newline="", encoding="utf-8") as csv_file:
    for row in csv.DictReader(csv_file):
        repository = row["repository"]
        item = profile[repository]

        item["python_files"] += 1
        item["code_bearing_lines"] += int(row["code_bearing_lines"])
        item["physical_lines"] += int(row["physical_lines"])

fields = [
    "repository",
    "python_files",
    "physical_lines",
    "code_bearing_lines",
    "comment_tokens",
    "inline_tokens",
    "standalone_tokens",
    "comment_words",
    "comment_tokens_per_1000_code_lines",
]

output_rows = []

for repository, item in sorted(profile.items()):
    code_lines = item["code_bearing_lines"]

    output_rows.append({
        "repository": repository,
        **item,
        "comment_tokens_per_1000_code_lines": (
            round(item["comment_tokens"] / code_lines * 1000, 2)
            if code_lines else ""
        ),
    })

with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as csv_file:
    writer = csv.DictWriter(csv_file, fieldnames=fields)
    writer.writeheader()
    writer.writerows(output_rows)

for row in output_rows:
    print(
        f"{row['repository']}: "
        f"{row['comment_tokens']:,} comment lines; "
        f"{row['code_bearing_lines']:,} code-bearing lines; "
        f"{row['comment_tokens_per_1000_code_lines']} comment lines "
        f"per 1,000 code-bearing lines"
    )

print(f"\nSaved profile to {OUTPUT_FILE}")