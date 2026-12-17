import csv
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

METADATA_FILE = Path("Project/repository_metadata.csv")
ARCHIVE_DIR = Path("Project/source_archives")
MANIFEST_FILE = Path("Project/archive_manifest.csv")

ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

with METADATA_FILE.open(newline="", encoding="utf-8") as csv_file:
    repositories = list(csv.DictReader(csv_file))

manifest_rows = []

for repository in repositories:
    name = repository["repository"]
    commit_sha = repository["commit_sha"]
    filename = name.replace("/", "__") + ".tar.gz"
    archive_path = ARCHIVE_DIR / filename

    url = f"https://codeload.github.com/{name}/tar.gz/{commit_sha}"
    request = Request(
        url,
        headers={"User-Agent": "code-comments-linguistics-project"},
    )

    hasher = hashlib.sha256()
    size_bytes = 0

    print(f"Downloading {name} at {commit_sha[:12]}...")

    with urlopen(request, timeout=120) as response:
        with archive_path.open("wb") as archive_file:
            while chunk := response.read(1024 * 1024):
                archive_file.write(chunk)
                hasher.update(chunk)
                size_bytes += len(chunk)

    manifest_rows.append({
        "repository": name,
        "commit_sha": commit_sha,
        "archive_file": str(archive_path),
        "size_bytes": size_bytes,
        "sha256": hasher.hexdigest(),
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
    })

fields = [
    "repository",
    "commit_sha",
    "archive_file",
    "size_bytes",
    "sha256",
    "downloaded_at_utc",
]

with MANIFEST_FILE.open("w", newline="", encoding="utf-8") as csv_file:
    writer = csv.DictWriter(csv_file, fieldnames=fields)
    writer.writeheader()
    writer.writerows(manifest_rows)

print(f"\nSaved {len(manifest_rows)} archives.")
print(f"Download manifest: {MANIFEST_FILE}")