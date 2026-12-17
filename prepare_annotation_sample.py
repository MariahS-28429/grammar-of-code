import csv
import random
from collections import defaultdict
from pathlib import Path, PurePosixPath

INPUT_FILE = Path("Project/raw_comment_tokens.csv")
UNITS_FILE = Path("Project/comment_units.csv")
SAMPLE_FILE = Path("Project/manual_annotation_sample.csv")

SEED = 485
SAMPLE_PER_GROUP = 10


def is_test_path(path):
    parts = [part.lower() for part in PurePosixPath(path).parts]
    filename = parts[-1] if parts else ""

    return (
        any(part in {"test", "tests"} for part in parts)
        or filename.startswith("test_")
        or filename.endswith("_test.py")
        or filename == "conftest.py"
    )


with INPUT_FILE.open(newline="", encoding="utf-8") as csv_file:
    comment_rows = list(csv.DictReader(csv_file))

comment_rows.sort(
    key=lambda row: (
        row["repository"],
        row["path"],
        int(row["line_number"]),
        int(row["column"]),
    )
)

units = []
standalone_block = []


def save_standalone_block():
    if not standalone_block:
        return

    first = standalone_block[0]
    last = standalone_block[-1]

    units.append({
        "unit_id": (
            f"{first['repository']}|{first['path']}|"
            f"{first['line_number']}|standalone"
        ),
        "repository": first["repository"],
        "commit_sha": first["commit_sha"],
        "path": first["path"],
        "file_role": "test" if is_test_path(first["path"]) else "other",
        "position": "standalone",
        "start_line": first["line_number"],
        "end_line": last["line_number"],
        "comment_token_count": len(standalone_block),
        "comment_raw": "\n".join(
            row["comment_raw"] for row in standalone_block
        ),
        "comment_text": "\n".join(
            row["comment_text"] for row in standalone_block
        ),
    })

    standalone_block.clear()


for row in comment_rows:
    if row["position"] == "standalone":
        if standalone_block:
            previous = standalone_block[-1]
            same_file = (
                row["repository"] == previous["repository"]
                and row["path"] == previous["path"]
            )
            consecutive_line = (
                int(row["line_number"]) == int(previous["line_number"]) + 1
            )

            if not same_file or not consecutive_line:
                save_standalone_block()

        standalone_block.append(row)

    else:
        save_standalone_block()

        units.append({
            "unit_id": (
                f"{row['repository']}|{row['path']}|"
                f"{row['line_number']}|inline"
            ),
            "repository": row["repository"],
            "commit_sha": row["commit_sha"],
            "path": row["path"],
            "file_role": "test" if is_test_path(row["path"]) else "other",
            "position": "inline",
            "start_line": row["line_number"],
            "end_line": row["line_number"],
            "comment_token_count": 1,
            "comment_raw": row["comment_raw"],
            "comment_text": row["comment_text"],
        })

save_standalone_block()

groups = defaultdict(list)

for unit in units:
    groups[(unit["repository"], unit["position"])].append(unit)

rng = random.Random(SEED)
sample = []

for group_key in sorted(groups):
    group_units = groups[group_key]
    chosen = rng.sample(
        group_units,
        k=min(SAMPLE_PER_GROUP, len(group_units)),
    )
    sample.extend(dict(unit) for unit in chosen)

annotation_fields = [
    "include_in_natural_language_analysis",
    "english_status",
    "commented_out_code",
    "tool_directive",
    "sentence_form",
    "communicative_function",
    "person_or_subject",
    "modality_expression",
    "coding_notes",
]

for unit in sample:
    for field in annotation_fields:
        unit[field] = ""

unit_fields = [
    "unit_id",
    "repository",
    "commit_sha",
    "path",
    "file_role",
    "position",
    "start_line",
    "end_line",
    "comment_token_count",
    "comment_raw",
    "comment_text",
]

with UNITS_FILE.open("w", newline="", encoding="utf-8-sig") as csv_file:
    writer = csv.DictWriter(csv_file, fieldnames=unit_fields)
    writer.writeheader()
    writer.writerows(units)

sample_fields = unit_fields + annotation_fields

with SAMPLE_FILE.open("w", newline="", encoding="utf-8-sig") as csv_file:
    writer = csv.DictWriter(csv_file, fieldnames=sample_fields)
    writer.writeheader()
    writer.writerows(sample)

print(f"Created {len(units):,} comment units.")
print(f"Created an annotation sample of {len(sample):,} units.")
print(f"Seed: {SEED}; target per repository-position group: {SAMPLE_PER_GROUP}")

for (repository, position), group_units in sorted(groups.items()):
    print(
        f"{repository}, {position}: "
        f"{len(group_units):,} available; "
        f"sampled {min(SAMPLE_PER_GROUP, len(group_units))}"
    )

print(f"\nAll units: {UNITS_FILE}")
print(f"Manual sample: {SAMPLE_FILE}")