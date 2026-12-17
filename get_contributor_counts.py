import csv
import json
import re
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

INPUT_FILE = "Project/repository_metadata.csv"
OUTPUT_FILE = "Project/contributor_counts.csv"

def get_contributor_count(repository):
    url = (
        f"https://api.github.com/repos/{repository}/contributors"
        "?anon=1&per_page=1"
    )

    request = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "code-comments-linguistics-project",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )

    with urlopen(request, timeout=30) as response:
        contributors = json.load(response)
        link_header = response.headers.get("Link", "")

    # With one result per page, the last page number gives the list size.
    last_page = re.search(r'<([^>]+)>;\s*rel="last"', link_header)

    if last_page:
        page_values = parse_qs(urlparse(last_page.group(1)).query).get("page")
        if page_values:
            return int(page_values[0])

    # If there is no "last" link, the endpoint returned zero or one result.
    return len(contributors)


with open(INPUT_FILE, newline="", encoding="utf-8") as csv_file:
    repositories = [
        row["repository"]
        for row in csv.DictReader(csv_file)
    ]

retrieved_at = datetime.now(timezone.utc).isoformat()
rows = []

for repository in repositories:
    try:
        count = get_contributor_count(repository)
        rows.append({
            "repository": repository,
            "contributor_count": count,
            "retrieved_at_utc": retrieved_at,
        })
        print(f"{repository}: {count:,} contributors")

    except Exception as error:
        print(f"Could not count contributors for {repository}: {error}")

with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as csv_file:
    fields = ["repository", "contributor_count", "retrieved_at_utc"]
    writer = csv.DictWriter(csv_file, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

print(f"\nSaved {len(rows)} records to {OUTPUT_FILE}")