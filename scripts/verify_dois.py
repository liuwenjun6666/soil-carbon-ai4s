#!/usr/bin/env python3
"""Verify that the 22 library DOIs resolve and match stored bibliographic metadata."""

from __future__ import annotations

import argparse
import difflib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "data" / "papers.json"
USER_AGENT = "SoilCarbonAI4S/1.0 (https://github.com/liuwenjun6666/soil-carbon-ai4s; mailto:noreply@example.org)"


def normalize_title(value: str) -> str:
    value = re.sub(r"<[^>]+>", "", value or "")
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


def title_similarity(stored: str, remote: str) -> float:
    return difflib.SequenceMatcher(None, normalize_title(stored), normalize_title(remote)).ratio()


def remote_years(message: dict) -> set[int]:
    years: set[int] = set()
    for key in ("issued", "published", "published-print", "published-online", "created"):
        parts = message.get(key, {}).get("date-parts", [])
        if parts and parts[0] and isinstance(parts[0][0], int):
            years.add(parts[0][0])
    return years


def fetch_crossref(doi: str, timeout: float, retries: int) -> dict:
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="")
    request = urllib.request.Request(
        url + "?mailto=soil-carbon-ai4s@example.org",
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.load(response)
            return payload["message"]
        except urllib.error.HTTPError as error:
            last_error = error
            if error.code not in {429, 500, 502, 503, 504} or attempt == retries - 1:
                raise
        except (urllib.error.URLError, TimeoutError) as error:
            last_error = error
            if attempt == retries - 1:
                raise
        time.sleep(1.5 * (2**attempt))
    raise RuntimeError(str(last_error))


def verify(source: Path, timeout: float, retries: int, delay: float) -> dict:
    data = json.loads(source.read_text(encoding="utf-8"))
    try:
        source_label = source.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        source_label = str(source)
    results = []
    for paper in data["papers"]:
        row = {
            "id": paper["id"],
            "doi": paper["doi"],
            "doi_url": f"https://doi.org/{paper['doi']}",
        }
        try:
            remote = fetch_crossref(paper["doi"], timeout, retries)
            remote_title = (remote.get("title") or [""])[0]
            similarity = round(title_similarity(paper["title"], remote_title), 4)
            years = sorted(remote_years(remote))
            row.update(
                {
                    "status": "resolved",
                    "remote_title": remote_title,
                    "title_similarity": similarity,
                    "title_matches": similarity >= 0.90,
                    "remote_years": years,
                    "year_matches": paper["year"] in years,
                    "crossref_url": "https://api.crossref.org/works/"
                    + urllib.parse.quote(paper["doi"], safe=""),
                }
            )
        except Exception as error:  # Report every record; a single network failure should not hide the rest.
            row.update({"status": "error", "error": f"{type(error).__name__}: {error}"})
        results.append(row)
        print(f"{row['id']} {paper['doi']}: {row['status']}")
        if delay:
            time.sleep(delay)

    failures = [
        row
        for row in results
        if row["status"] != "resolved"
        or not row.get("title_matches")
        or not row.get("year_matches")
    ]
    return {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": source_label,
        "service": "Crossref REST API",
        "total": len(results),
        "resolved": sum(row["status"] == "resolved" for row in results),
        "title_matches": sum(bool(row.get("title_matches")) for row in results),
        "year_matches": sum(bool(row.get("year_matches")) for row in results),
        "failures": failures,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, help="optional JSON report path")
    parser.add_argument("--timeout", type=float, default=25.0)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--delay", type=float, default=0.35)
    args = parser.parse_args()

    report = verify(args.source, args.timeout, args.retries, args.delay)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "checked_at_utc": report["checked_at_utc"],
                "total": report["total"],
                "resolved": report["resolved"],
                "title_matches": report["title_matches"],
                "year_matches": report["year_matches"],
                "failure_ids": [row["id"] for row in report["failures"]],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 1 if report["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
