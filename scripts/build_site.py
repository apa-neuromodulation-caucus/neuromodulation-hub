"""Render the public directory, calendar, and editor report from fresh exports."""
import hashlib
import json
import re
import shutil
from datetime import UTC, date, datetime, timedelta
from html import escape

from fetch_sheet import CONFIG, ROOT, SHEET, fetch
from parse import parse_all

DIST = ROOT / "dist"
SITE = ROOT / "site"


def ics_escape(value):
    return value.replace("\\", "\\\\").replace(";", r"\;").replace(",", r"\,").replace("\n", r"\n")


def fold(line):
    # RFC 5545 limits physical lines to 75 octets, including continuation spaces.
    parts = [""]
    for char in line:
        if len((parts[-1] + char).encode()) > 75:
            parts.append(" ")
        parts[-1] += char
    return "\r\n".join(parts)


def build_ics(items):
    now = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Neuromodulation Resource Hub//EN",
             "CALSCALE:GREGORIAN", "X-WR-CALNAME:" + ics_escape(CONFIG["name"]), "X-PUBLISHED-TTL:PT12H"]
    emitted = set()
    for item in items:
        for kind in ("deadline", "meeting"):
            event = item[kind]
            if not event:
                continue
            start = date.fromisoformat(event["start"])
            end = date.fromisoformat(event["end"]) + timedelta(days=1)
            identity = (item["name"], kind, event["start"])
            if identity in emitted:
                continue
            emitted.add(identity)
            uid = hashlib.sha256(json.dumps(identity).encode()).hexdigest()[:24]
            title = ("Abstract deadline: " if kind == "deadline" else "") + item["name"]
            description = item["fields"][kind] + "\n" + item["url"]
            lines.extend(["BEGIN:VEVENT", f"UID:{uid}@neuromodulation-hub", f"DTSTAMP:{now}",
                          f"DTSTART;VALUE=DATE:{start:%Y%m%d}", f"DTEND;VALUE=DATE:{end:%Y%m%d}",
                          "SUMMARY:" + ics_escape(title), "DESCRIPTION:" + ics_escape(description)])
            if kind == "meeting" and item["fields"].get("location"):
                lines.append("LOCATION:" + ics_escape(item["fields"]["location"]))
            if item["url"]:
                lines.append("URL:" + item["url"])
            lines.append("END:VEVENT")
    return "\r\n".join(map(fold, [*lines, "END:VCALENDAR"])) + "\r\n"


def report(issues):
    output = [f'<h1>Sheet check</h1><p>{len(issues)} {"thing" if len(issues)==1 else "things"} to fix</p>']
    labels = ["Tab", "Row", "Item", "Problem", "What to do"]
    for tab in [CONFIG["intro"], *CONFIG["tabs"].values()]:
        problems = [issue for issue in issues if issue[0] == tab["sheet"]]
        if not problems:
            continue
        output.append(f'<h2>{escape(tab["sheet"])}</h2><table><thead><tr>')
        output.extend(f'<th scope="col">{label}</th>' for label in labels)
        output.append("</tr></thead><tbody>")
        for issue in problems:
            link = f'{SHEET}/edit#gid={tab["gid"]}&range={issue[1]}:{issue[1]}'
            output.append("<tr>")
            for label, value in zip(labels, issue):
                content = escape(str(value))
                if label == "Row":
                    content = f'<a href="{escape(link)}">{content}</a>'
                output.append(f'<td data-label="{label}">{content}</td>')
            output.append("</tr>")
        output.append("</tbody></table>")
    return "".join(output)


def build():
    tabs, issues, disclaimer, updated = parse_all()
    print({key: len(tab["items"]) for key, tab in tabs.items()}, len(issues), "issues")
    (DIST / "sheet-check").mkdir(parents=True, exist_ok=True)
    (DIST / "calendar.ics").write_bytes(build_ics(tabs["conferences"]["items"]).encode())
    for asset in ("favicon.svg", "AlbertSans.ttf", "OFL.txt"):
        shutil.copyfile(SITE / asset, DIST / asset)
    template = (SITE / "index.html").read_text()
    values = {k: escape(CONFIG[k]) for k in ("name", "tagline", "repository", "related")}
    values.update(sheet=SHEET + "/edit", disclaimer=escape(disclaimer), updated=f"Sheet last updated: {updated}" if updated else "",
                  hide_update="" if updated else "hidden",
                  styles=(SITE / "style.css").read_text(), suggest="")
    if CONFIG["suggest_url"]:
        values["suggest"] = f'<a class="btn" href="{escape(CONFIG["suggest_url"])}">Suggest a resource</a>'
    for check in (False, True):
        values.update(hide_hero="hidden" if check else "", base="../" if check else "./", prefix="Sheet check · " if check else "",
                      body=report(issues) if check else (SITE / "directory.html").read_text())
        if not check:
            values["body"] += '<script type="application/json" id="data">' + json.dumps(tabs).replace(
                "<", r"\u003c") + '</script><script>' + (SITE / "directory.js").read_text() + '</script>'
        page = re.sub(r"{{(\w+)}}", lambda m: values[m[1]], template)
        path = DIST / ("sheet-check/index.html" if check else "index.html")
        path.write_text(page)


if __name__ == "__main__":
    fetch()
    build()
