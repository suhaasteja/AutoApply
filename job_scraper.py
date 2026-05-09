#!/usr/bin/env python3
"""Stage 2: Scrape LinkedIn job listings via browser-harness."""

import sys
import json
import subprocess
import time
from pathlib import Path


def run_browser(script: str) -> str:
    """Execute a browser-harness Python script and return stdout."""
    from config import BROWSER_HARNESS_CMD
    result = subprocess.run(
        [BROWSER_HARNESS_CMD, "-c", script],
        capture_output=True,
        text=True,
        timeout=60
    )
    if result.returncode != 0:
        raise RuntimeError(f"browser-harness error: {result.stderr[:500]}")
    return result.stdout.strip()


def search_linkedin_jobs(query: str, location: str = "United States", count: int = 15) -> list[dict]:
    """Search LinkedIn for jobs and return list of job dicts."""

    encoded_query = query.replace(" ", "%20")
    encoded_location = location.replace(" ", "%20")

    script = f"""
import time, json

# Navigate to LinkedIn Jobs with Easy Apply filter
new_tab("https://www.linkedin.com/jobs/search/?keywords={encoded_query}&location={encoded_location}&f_AL=true&sortBy=R")
wait_for_load()
time.sleep(4)

# Grab job cards from the results panel
jobs_raw = js('''
    const cards = document.querySelectorAll('.job-search-card, .base-card, [data-entity-urn]');
    const results = [];
    for (const card of cards) {{
        const titleEl = card.querySelector('.base-search-card__title, .job-card-list__title, h3');
        const companyEl = card.querySelector('.base-search-card__subtitle, .job-card-container__company-name, h4');
        const locationEl = card.querySelector('.job-search-card__location, .job-card-container__metadata-item');
        const linkEl = card.querySelector('a[href*="/jobs/view/"]');
        const easyApplyBadge = card.querySelector('[aria-label*="Easy Apply"], .job-search-card__easy-apply-label');

        if (titleEl && companyEl && linkEl) {{
            results.push({{
                title: titleEl.textContent.trim(),
                company: companyEl.textContent.trim(),
                location: locationEl ? locationEl.textContent.trim() : "",
                url: linkEl.href.split("?")[0],
                easy_apply: easyApplyBadge !== null
            }});
        }}
        if (results.length >= {count}) break;
    }}
    return JSON.stringify(results);
''')
print(jobs_raw)
"""

    try:
        raw = run_browser(script)
    except Exception:
        return []

    # Find JSON in output
    for line in raw.split("\n"):
        line = line.strip()
        if line.startswith("["):
            try:
                jobs = json.loads(line)
                # Deduplicate by URL
                seen = set()
                unique = []
                for j in jobs:
                    if j.get("url") and j["url"] not in seen:
                        seen.add(j["url"])
                        unique.append(j)
                return unique
            except json.JSONDecodeError:
                continue

    return []


def get_job_details(job_url: str) -> dict:
    """Get full job description from a LinkedIn job URL."""

    script = f"""
import time, json

new_tab("{job_url}")
wait_for_load()
time.sleep(3)

details = js('''
    const title = document.querySelector('h1')?.textContent?.trim() || "";
    const company = document.querySelector('.job-details-jobs-unified-top-card__company-name, .topcard__org-name-link')?.textContent?.trim() || "";
    const desc = document.querySelector('.job-details-about-the-job-module__description, .description__text, .show-more-less-html__markup')?.textContent?.trim() || "";
    const easyApply = !!document.querySelector('[aria-label*="Easy Apply"], .jobs-apply-button--top-card');
    return JSON.stringify({{title, company, description: desc.slice(0, 3000), easy_apply: easyApply}});
''')
print(details)
"""

    raw = run_browser(script)
    for line in raw.split("\n"):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return {}


def print_jobs(jobs: list[dict]):
    from rich.console import Console
    from rich.table import Table
    from rich import box

    console = Console()
    t = Table(title=f"🔍 Found {len(jobs)} Jobs", box=box.ROUNDED, show_lines=False)
    t.add_column("#", style="dim", width=3)
    t.add_column("Title", style="cyan", min_width=25)
    t.add_column("Company", style="bold", min_width=20)
    t.add_column("Location", style="dim", min_width=15)
    t.add_column("Easy Apply", justify="center")

    for i, j in enumerate(jobs, 1):
        ea = "⚡️" if j.get("easy_apply") else "📝"
        t.add_row(str(i), j.get("title",""), j.get("company",""),
                  j.get("location",""), ea)

    console.print(t)


if __name__ == "__main__":
    query = sys.argv[1] if len(sys.argv) > 1 else "Python developer AI"
    print(f"🔍 Searching LinkedIn for: {query}")

    jobs = search_linkedin_jobs(query)
    if jobs:
        print_jobs(jobs)
        print(f"\nTotal: {len(jobs)} jobs found")
    else:
        print("No jobs found. Make sure you're logged into LinkedIn in Chrome.")
