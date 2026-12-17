"""Convert the sheet to resources and row-specific feedback for editors."""
import calendar
import csv
import json
import re
from datetime import date
from urllib.parse import urlsplit

from fetch_sheet import CONFIG, RAW, ROOT

LINK_STATUS = ROOT / "data/link_status.json"
MONTHS = {name.lower(): i for names in (calendar.month_name, calendar.month_abbr)
          for i, name in enumerate(names) if i}
MONTHS["sept"] = 9
DATE = re.compile(
    r"([a-z]+)\.?\s+(\d{1,2})(?:\s*[-–—]\s*(?:([a-z]+)\.?\s+)?(\d{1,2}))?"
    r"\s*,?\s+(\d{4})(?:,?\s+(?:at\s+)?"
    r"((?:[01]?\d|2[0-3]):[0-5]\d(?:\s*[ap]\.?m\.?)?(?:\s+[a-z]{2,5})?))?", re.I)
WEB = re.compile(r'https?://[^\s<>"|]+', re.I)


def clean(value):
    return " ".join(value.split())


def normalize(value):
    return clean(value).casefold().removesuffix("?").strip()


def parse_date(value, deadline=False):
    match = DATE.fullmatch(clean(value))
    if not match:
        return None
    month, day, last_month, last_day, year, time = match.groups()
    if deadline and last_day:
        return None
    try:
        start = date(int(year), MONTHS[month.lower()], int(day))
        end = date(int(year), MONTHS[(last_month or month).lower()], int(last_day or day))
    except (ValueError, KeyError):
        return None
    if end < start:
        return None
    return {"start": start.isoformat(), "end": end.isoformat(), "time": time or ""}


def website(value):
    if not value or re.search(r'[\s\\<>"|]', value):
        return ""
    url = value if "://" in value else "https://" + value
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or parts.username is not None:
            return ""
        if parts.port not in (None, 80, 443):
            return ""
        if re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", parts.hostname or ""):
            return url
    except ValueError:
        pass
    return ""


def links(fields):
    urls = {website(fields.get("url", ""))}
    for value in fields.values():
        for match in WEB.findall(value):
            urls.add(website(match.rstrip(".,;")))
    return urls - {""}


def read_rows(folder, key):
    with (folder / f"{key}.csv").open(encoding="utf-8-sig", newline="") as source:
        return list(csv.reader(source))


def header_index(rows, columns):
    expected = {normalize(v) for v in columns.values()}
    scores = [len(expected.intersection(map(normalize, row))) for row in rows]
    if max(scores, default=0) < 2:
        raise ValueError("No recognizable resource header")
    return scores.index(max(scores))


def corrections():
    # Match the cited fragment in the live row, even when editors have moved it.
    fixes = {}
    for line in (ROOT / "SHEET_FIXES.md").read_text().splitlines():
        if line.startswith("| ") and line.count("|") == 5:
            tab, number, old, new = (cell.strip() for cell in line.strip("|").split("|"))
            if number.isdigit():
                fixes.setdefault(tab, set()).add((old.replace("↵", "\n"), new))
    return fixes


def parse_conference(fields, report):
    meeting = parse_date(fields.get("meeting", ""))
    deadline = parse_date(fields.get("deadline", ""), deadline=True)
    for key, parsed in (("meeting", meeting), ("deadline", deadline)):
        if not parsed:
            value = fields.get(key) or "empty"
            report(f'{key.capitalize()} “{value}” can’t be read as a date',
                   "When known, enter a date such as January 15, 2027. Use one deadline per cell.")
    if meeting and deadline and deadline["start"] > meeting["start"]:
        report("Deadline after meeting start", "Check the day, month and year of both dates.")
    return {"meeting": meeting, "deadline": deadline}


def parse_tab(tab, rows, issues, status, fixes):
    columns = tab["columns"]
    expected = {normalize(v): k for k, v in columns.items()}
    header = header_index(rows, columns)
    name = tab["sheet"]

    def issue(number, item, problem, action):
        issues.append((name, number, item, problem, action))

    indices = {}
    for i, label in enumerate(rows[header]):
        label_key = normalize(label)
        if label_key in ("test tag", "category key"):
            break
        if label_key in expected and expected[label_key] not in indices:
            indices[expected[label_key]] = i
        elif label_key:
            issue(header + 1, label, "Column not used by the website", "Check the heading or ask the site maintainer.")
    for key, label in columns.items():
        if key not in indices:
            issue(header + 1, label, "Expected column not found", f"Restore the heading “{label}”.")

    items, seen, group = [], {}, ""
    for number, row in enumerate(rows[header + 1:], header + 2):
        raw = {k: row[i] if i < len(row) else "" for k, i in indices.items()}
        fields = {k: clean(v) for k, v in raw.items()}
        filled = {k for k, v in fields.items() if v}
        if not filled or (filled <= {"us", "cme"} and all(fields[k] == "FALSE" for k in filled)):
            continue
        if normalize(fields.get("name", "")) == "category key":
            break
        if tab.get("groups") and filled == {"name"}:
            group = fields["name"]
            continue
        title = fields.get("name", "").rstrip(" .,;")
        item_name = title or next(v for v in fields.values() if v)[:75]

        def report(problem, action):
            issue(number, item_name, problem, action)

        if not title and "name" in indices:
            report("Empty name", "Add the resource name.")
        signature = tuple(v.casefold() for v in fields.values())
        if signature in seen:
            report(f"Duplicate of row {seen[signature]}", "Review both rows and remove any duplicate.")
        seen.setdefault(signature, number)
        url = website(fields.get("url", ""))
        if not url and "url" in indices:
            report("Link is empty" if not fields["url"] else f'Check link “{fields["url"]}”',
                   "Enter one complete official website address.")
        for link in sorted(links(fields)):
            if link in status:
                report(f"{status[link]} · {link}", "Open the link in a browser and update it if needed.")
        for old, new in sorted(fixes.get(name, ())):
            pattern = r"(?<!\w)" + re.escape(old) + r"(?!\w)"
            if any(re.search(pattern, v) for v in raw.values()):
                report(f"Possible typo “{old.strip()}”", f"Consider “{new}”.")
        for key in ("us", "cme"):
            if key in fields:
                fields[key] = {"TRUE": "Yes", "FALSE": "No"}.get(fields[key], fields[key])
        item = {"name": title or "Unnamed resource", "url": url, "fields": fields, "group": group}
        if "meeting" in columns:
            item.update(parse_conference(fields, report))
        items.append(item)
    return items


def parse_all(folder=RAW):
    status = json.loads(LINK_STATUS.read_text()) if LINK_STATUS.exists() else {}
    fixes = corrections()
    issues, tabs = [], {}
    intro = [(n, clean(v)) for n, row in enumerate(read_rows(folder, "intro"), 1) for v in row if v.strip()]
    if not intro:
        raise ValueError("Missing sheet disclaimer")
    disclaimer = " ".join(v for _, v in intro)
    update = re.search(r"Last Update:\s*(0?[1-9]|1[0-2])/(\d{4})\b", disclaimer, re.I)
    updated = ""
    if update:
        updated = f"{calendar.month_abbr[int(update[1])]} {update[2]}"
        disclaimer = disclaimer.replace(update[0], "").strip()
    else:
        issues.append((CONFIG["intro"]["sheet"], intro[0][0], "Last update", "Date missing or unclear",
                       "Add Last Update: MM/YYYY to the disclaimer."))
    for key, tab in CONFIG["tabs"].items():
        try:
            items = parse_tab(tab, read_rows(folder, key), issues, status, fixes)
        except ValueError as exc:
            raise ValueError(f"{tab['sheet']}: {exc}") from exc
        if not items:
            raise ValueError(f"{tab['sheet']} has no readable resources. Check the export.")
        tabs[key] = {"title": tab.get("title", tab["sheet"]), "columns": tab["columns"],
                     "filters": tab.get("filters", {}), "items": items}
    return tabs, issues, disclaimer, updated
