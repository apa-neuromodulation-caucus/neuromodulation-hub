"""Fetch an intact set of CSVs. A failed export stops the build before deployment."""
import csv
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
import yaml
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text())
SHEET = "https://docs.google.com/spreadsheets/d/" + CONFIG["sheet_id"]
RAW = ROOT / "build/raw"


def download(entry):
    key, tab = entry
    with requests.Session() as session:
        retries = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
        session.mount("https://", HTTPAdapter(max_retries=retries))
        try:
            response = session.get(f"{SHEET}/export?format=csv&gid={tab['gid']}", timeout=40)
            response.raise_for_status()
            if "text/csv" not in response.headers.get("Content-Type", ""):
                raise ValueError("Expected a public CSV. Check the sharing settings.")
            rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig")), strict=True))
            if not any(any(cell.strip() for cell in row) for row in rows):
                raise ValueError("Empty export")
        except (requests.RequestException, ValueError, csv.Error) as error:
            raise RuntimeError(f"{tab['sheet']} export failed: {str(error).split('https://')[0]}") from None
    return key, response.content


def fetch():
    tabs = {"intro": CONFIG["intro"], **CONFIG["tabs"]}
    with ThreadPoolExecutor(max_workers=4) as pool:
        exports = dict(pool.map(download, tabs.items()))
    RAW.mkdir(parents=True, exist_ok=True)
    for key, content in exports.items():
        (RAW / f"{key}.csv").write_bytes(content)
        print(f"Fetched {tabs[key]['sheet']} ({len(content)} bytes)")


if __name__ == "__main__":
    fetch()
