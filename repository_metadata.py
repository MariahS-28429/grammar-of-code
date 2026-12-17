import csv
import json
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPOSITORIES = [
    "psf/requests",
    "pallets/flask",
    "pallets/click",
    "Textualize/rich",
    "apache/superset",
    "BerriAI/litellm",
    "pandas-dev/pandas",
    "gradio-app/gradio",
    "odoo/odoo",
    "huggingface/smolagents"
]

OUTPUT_FILE = "Project/repository_metadata.csv"

fields = [
    "repository",
    "description",
    "stars",
    "forks",
    "language",
    "default_branch",
    "is_fork",
    "is_archived",
    "created_at",
    "updated_at",
    "retrieved_at_utc",
    "commit_sha"
]

rows = []

for repository in REPOSITORIES:
    url = f"https://api.github.com/repos/{repository}"

    request = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "code-comments-linguistics-project",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )

    try:
        with urlopen(request, timeout=30) as response:
            data = json.load(response)

            commit_url = (
            f"https://api.github.com/repos/{repository}/commits/"
            f"{data['default_branch']}"
        )

        commit_request = Request(
            commit_url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "code-comments-linguistics-project",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )

        with urlopen(commit_request, timeout=30) as response:
            commit_data = json.load(response)

        row = {
            "repository": data["full_name"],
            "description": data["description"],
            "stars": data["stargazers_count"],
            "forks": data["forks_count"],
            "language": data["language"],
            "default_branch": data["default_branch"],
            "is_fork": data["fork"],
            "is_archived": data["archived"],
            "created_at": data["created_at"],
            "updated_at": data["updated_at"],
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "commit_sha": commit_data["sha"],
        }

        rows.append(row)
        print(
            f"{repository}: {row['stars']:,} stars; "
            f"SHA {row['commit_sha'][:12]}"
        )

    except (HTTPError, URLError, TimeoutError) as error:
        print(f"Could not retrieve {repository}: {error}")

with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as csv_file:
    writer = csv.DictWriter(csv_file, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

print(f"\nSaved {len(rows)} repository records to {OUTPUT_FILE}")

