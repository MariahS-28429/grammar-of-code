import csv
import io
import tarfile
import tokenize
from pathlib import Path, PurePosixPath

ARCHIVE_MANIFEST = Path("Project/archive_manifest.csv")
COMMENT_OUTPUT = Path("Project/raw_comment_tokens.csv")
FILE_OUTPUT = Path("Project/python_file_counts.csv")

VENDOR_DIRS = {
    "vendor",
    "vendored",
    "third_party",
    "third-party",
    "node_modules",
    "site-packages",
    "build",
    "dist",
    ".tox",
    ".venv",
    "venv",
}


def is_vendor_path(path):
    parts = {part.lower() for part in PurePosixPath(path).parts}
    return bool(parts & VENDOR_DIRS) or path.lower().endswith("_pb2.py")


comment_rows = []
file_rows = []

with ARCHIVE_MANIFEST.open(newline="", encoding="utf-8") as csv_file:
    archives = list(csv.DictReader(csv_file))

for archive_info in archives:
    repository = archive_info["repository"]
    commit_sha = archive_info["commit_sha"]
    archive_path = Path(archive_info["archive_file"])

    files_scanned = 0
    vendor_files_skipped = 0
    files_with_token_errors = 0

    print(f"Reading {repository}...")

    with tarfile.open(archive_path, mode="r:gz") as archive:
        for member in archive.getmembers():
            if not member.isfile() or not member.name.endswith(".py"):
                continue

            # Remove the archive's top-level folder from the file path.
            parts = PurePosixPath(member.name).parts
            relative_path = "/".join(parts[1:])

            if is_vendor_path(relative_path):
                vendor_files_skipped += 1
                continue

            source_file = archive.extractfile(member)
            if source_file is None:
                continue

            source_bytes = source_file.read()

            try:
                encoding, _ = tokenize.detect_encoding(
                    io.BytesIO(source_bytes).readline
                )
                source = source_bytes.decode(encoding)
            except (SyntaxError, UnicodeDecodeError):
                files_with_token_errors += 1
                continue

            lines = source.splitlines()

            try:
                tokens = list(
                    tokenize.generate_tokens(
                        io.StringIO(source).readline
                    )
                )
            except (IndentationError, tokenize.TokenError, SyntaxError):
                files_with_token_errors += 1
                continue

            files_scanned += 1

            comment_tokens = [
                token for token in tokens
                if token.type == tokenize.COMMENT
            ]

            # Use the first comment token on each line to separate code
            # from the comment when counting code-bearing lines.
            comment_column_by_line = {}
            for token in comment_tokens:
                line_number, column = token.start
                comment_column_by_line.setdefault(line_number, column)

            code_bearing_lines = 0
            blank_lines = 0

            for line_number, line in enumerate(lines, start=1):
                if not line.strip():
                    blank_lines += 1
                    continue

                comment_column = comment_column_by_line.get(
                    line_number, len(line)
                )
                code_part = line[:comment_column]

                if code_part.strip():
                    code_bearing_lines += 1

            for token in comment_tokens:
                line_number, column = token.start
                source_line = lines[line_number - 1]

                position = (
                    "inline"
                    if source_line[:column].strip()
                    else "standalone"
                )

                comment_rows.append({
                    "repository": repository,
                    "commit_sha": commit_sha,
                    "path": relative_path,
                    "line_number": line_number,
                    "column": column,
                    "position": position,
                    "comment_raw": token.string,
                    "comment_text": token.string[1:].lstrip(),
                })

            file_rows.append({
                "repository": repository,
                "commit_sha": commit_sha,
                "path": relative_path,
                "physical_lines": len(lines),
                "blank_lines": blank_lines,
                "code_bearing_lines": code_bearing_lines,
                "comment_tokens": len(comment_tokens),
            })

    print(
        f"  Scanned {files_scanned} Python files; "
        f"skipped {vendor_files_skipped} vendor/build files; "
        f"{files_with_token_errors} files had decoding or tokenization problems."
    )

comment_fields = [
    "repository",
    "commit_sha",
    "path",
    "line_number",
    "column",
    "position",
    "comment_raw",
    "comment_text",
]

file_fields = [
    "repository",
    "commit_sha",
    "path",
    "physical_lines",
    "blank_lines",
    "code_bearing_lines",
    "comment_tokens",
]

with COMMENT_OUTPUT.open("w", newline="", encoding="utf-8") as csv_file:
    writer = csv.DictWriter(csv_file, fieldnames=comment_fields)
    writer.writeheader()
    writer.writerows(comment_rows)

with FILE_OUTPUT.open("w", newline="", encoding="utf-8") as csv_file:
    writer = csv.DictWriter(csv_file, fieldnames=file_fields)
    writer.writeheader()
    writer.writerows(file_rows)

print(f"\nExtracted {len(comment_rows):,} comment tokens.")
print(f"Saved comments to {COMMENT_OUTPUT}")
print(f"Saved file counts to {FILE_OUTPUT}")