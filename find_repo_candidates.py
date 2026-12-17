import csv
import json
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen

RETAINED_REPOSITORIES = {
    "psf/requests",
    "pallets/flask",
    "pallets/click",
    "Textualize/rich",
}

OUTPUT_FILE = "star_ranked_python_candidates.csv"

# Search GitHub for non-fork, non-archived Python repositories.
parameters = {
    "q": "language:Python fork:false archived:false",
    "sort": "stars",
    "order": "desc",
    "per_page": 100,
    "page": 1,
}

url = "https://api.github.com/search/repositories?" + urlencode(parameters)

request = Request(
    url,
    headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "code-comments-linguistics-project",
        "X-GitHub-Api-Version": "2022-11-28",
    },
)

with urlopen(request, timeout=30) as response:
    search_results = json.load(response)

retrieved_at = datetime.now(timezone.utc).isoformat()
candidates = []

for api_rank, repository in enumerate(search_results["items"], start=1):
    full_name = repository["full_name"]

    if full_name in RETAINED_REPOSITORIES:
        continue

    candidates.append({
        "api_rank": api_rank,
        "repository": full_name,
        "stars": repository["stargazers_count"],
        "language": repository["language"],
        "is_fork": repository["fork"],
        "is_archived": repository["archived"],
        "default_branch": repository["default_branch"],
        "url": repository["html_url"],
        "retrieved_at_utc": retrieved_at,
    })

fields = [
    "api_rank",
    "repository",
    "stars",
    "language",
    "is_fork",
    "is_archived",
    "default_branch",
    "url",
    "retrieved_at_utc",
]

with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as csv_file:
    writer = csv.DictWriter(csv_file, fieldnames=fields)
    writer.writeheader()
    writer.writerows(candidates)

print(f"GitHub returned {search_results['total_count']:,} matching repositories.")
print(f"Saved {len(candidates)} candidates to {OUTPUT_FILE}\n")
print("First 25 candidates after excluding your four retained repositories:")

for candidate in candidates[:25]:
    print(
        f"{candidate['api_rank']:>3}. "
        f"{candidate['repository']:<35} "
        f"{candidate['stars']:>9,} stars"
    )