"""Keep one issue per recurring editor alert and close it on recovery."""
import json
import os
import re
import sys

import requests

from fetch_sheet import ROOT

API = "https://api.github.com/repos/" + os.environ["GITHUB_REPOSITORY"] + "/issues"
session = requests.Session()
session.headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]


def sync(prefix, title, body):
    page = API + "?state=all&per_page=100"
    existing = None
    while page and existing is None:
        response = session.get(page, timeout=20)
        response.raise_for_status()
        existing = next((item for item in response.json()
                         if item["user"]["login"] == "github-actions[bot]"
                         and "pull_request" not in item and item["title"].startswith(prefix)), None)
        page = response.links.get("next", {}).get("url")
    if existing and not body:
        if existing["state"] == "open":
            session.patch(existing["url"], json={"state": "closed"}, timeout=20).raise_for_status()
    elif body:
        payload = {"title": title, "body": body[:65000]}
        if existing:
            session.patch(existing["url"], json={**payload, "state": "open"}, timeout=20).raise_for_status()
        else:
            session.post(API, json=payload, timeout=20).raise_for_status()


if sys.argv[1] == "sheet":
    title = "Couldn't read the Google Sheet"
    log = ROOT / "build/error.log"
    body = ""
    if log.exists():
        error = log.read_text().strip().splitlines()
        message = error[-1] if error else "No response from the sheet."
        safe = re.sub(r"[\x00-\x1f@\x60]", "", message)
        body = f"Check sharing and column headings, then rerun the build. The previous site is still live.\n\n    {safe}"
    sync(title, title, body)
else:
    results = json.loads((ROOT / "data/link_status.json").read_text())
    count = sum(value.startswith("Broken link") for value in results.values())
    lines = [f"    {status}  {url}" for url, status in results.items()]
    body = "Review these links in the sheet. Blocked checks are listed separately from the count.\n\n"
    sync("Broken links:", f"Broken links: {count}", body + "\n".join(lines) if results else "")
