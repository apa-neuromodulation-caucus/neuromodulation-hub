"""Monthly public website checks. Do not send credentials to sheet-supplied URLs."""
import ipaddress
import json
import socket
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit

import requests

from parse import LINK_STATUS, links, parse_all, website

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; NeuromodulationHub/1.0; link check)"}


def request(method, url):
    for _ in range(10):
        if not website(url):
            raise ValueError("Unsupported redirect")
        host = urlsplit(url).hostname
        addresses = socket.getaddrinfo(host, None)
        if any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
            raise ValueError("Non-public destination")
        with requests.request(method, url, headers=HEADERS, timeout=20, stream=True,
                              allow_redirects=False) as response:
            if not response.is_redirect:
                return response.status_code
            url = urljoin(url, response.headers["Location"])
    raise ValueError("Too many redirects")


def check(url):
    for method in ("HEAD", "GET"):
        try:
            code = request(method, url)
        except (OSError, ValueError) as exc:
            message = f"Couldn’t check ({type(exc).__name__})"
            continue
        if 200 <= code < 400:
            return None
        label = "Couldn’t check" if code in (403, 429) else "Broken link"
        message = f"{label} (HTTP {code})"
    return message


def main():
    tabs, *_ = parse_all()
    urls = sorted({url for tab in tabs.values() for item in tab["items"] for url in links(item["fields"])})
    with ThreadPoolExecutor(max_workers=6) as pool:
        failures = {url: result for url, result in zip(urls, pool.map(check, urls)) if result}
    LINK_STATUS.parent.mkdir(exist_ok=True)
    LINK_STATUS.write_text(json.dumps(failures, ensure_ascii=False, indent=2) + "\n")
    print(f"Checked {len(urls)} URLs. {len(failures)} need review.")


if __name__ == "__main__":
    main()
