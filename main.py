#!/usr/bin/env python3
"""
AutoApply — AI Job Application Agent
Powered by ARA (your AI on Mac)

Usage:
  python main.py                          # interactive mode
  python main.py --resume resume.pdf      # use your PDF resume
  python main.py --query "ML Engineer"    # custom job search
  python main.py --dry-run                # demo without submitting
"""

import sys
import os
import argparse
import time
from pathlib import Path

# Ensure we can import siblings
sys.path.insert(0, str(Path(__file__).parent))

import config  # noqa: F401 — loads .env before ANTHROPIC_API_KEY checks


def banner():
    from rich.console import Console
    from rich.panel import Panel
    from rich.align import Align
    from rich.text import Text

    console = Console()
    console.print()
    console.print(Align.center(Panel(
        "[bold cyan]AutoApply[/bold cyan]\n"
        "[dim]AI Job Application Agent — Powered by ARA[/dim]",
        border_style="cyan",
        padding=(1, 8)
    )))
    console.print()


def check_api_key():
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key:
        from rich.console import Console
        Console().print(
            "[red]❌ ANTHROPIC_API_KEY not set.\n"
            "   Add ANTHROPIC_API_KEY to .env (see .env.example) or export it.[/red]"
        )
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="AutoApply — AI Job Application Agent")
    parser.add_argument("--resume", default=None, help="Path to resume PDF or TXT")
    parser.add_argument("--query", default=None, help="Job search query override")
    parser.add_argument("--location", default="United States", help="Job location filter")
    parser.add_argument("--dry-run", action="store_true", help="Search + score but don't submit")
    parser.add_argument("--max-apply", type=int, default=3, help="Max applications to submit")
    parser.add_argument("--min-score", type=int, default=70, help="Min AI score to apply (0-100)")
    args = parser.parse_args()

    banner()
    check_api_key()

    from rich.console import Console
    from rich.prompt import Confirm, Prompt
    from rich.progress import Progress, SpinnerColumn, TextColumn

    console = Console()

    # ── Step 1: Parse Resume ────────────────────────────────────────────────
    console.print("[bold]Step 1/4  📄 Reading your resume[/bold]")

    resume_path = args.resume
    if not resume_path:
        # Look for resume.pdf then sample_resume.txt
        for candidate in ["resume.pdf", "sample_resume.txt", "resume.txt"]:
            if (Path(__file__).parent / candidate).exists():
                resume_path = str(Path(__file__).parent / candidate)
                break
    if not resume_path:
        console.print("[red]No resume found. Drop resume.pdf in the AutoApply folder.[/red]")
        sys.exit(1)

    console.print(f"   [dim]Using: {Path(resume_path).name}[/dim]")

    from resume_parser import parse_resume, print_resume_summary
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as p:
        task = p.add_task("Parsing resume with Claude...", total=None)
        resume = parse_resume(resume_path)

    print_resume_summary(resume)

    # ── Step 2: Search LinkedIn ─────────────────────────────────────────────
    console.print("\n[bold]Step 2/4  🔍 Searching LinkedIn[/bold]")

    # Build search query from resume if not provided
    search_query = args.query
    if not search_query:
        titles = resume.get("top_job_titles", [])
        skills = resume.get("skills", [])[:3]
        search_query = " ".join(titles[:1] + skills[:2]) if titles else "software engineer"

    console.print(f"   Query: [cyan]\"{search_query}\"[/cyan]  Location: [dim]{args.location}[/dim]")

    from job_scraper import search_linkedin_jobs, print_jobs, get_job_details
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as p:
        task = p.add_task("Searching LinkedIn Jobs...", total=None)
        jobs = search_linkedin_jobs(search_query, location=args.location)

    if not jobs:
        console.print("[red]No jobs found. Make sure Chrome is open and you're logged into LinkedIn.[/red]")
        sys.exit(1)

    print_jobs(jobs)

    # ── Step 3: AI Scoring ──────────────────────────────────────────────────
    console.print(f"\n[bold]Step 3/4  🤖 AI Scoring {len(jobs)} jobs[/bold]")

    from ai_matcher import score_jobs, print_scored_jobs
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as p:
        task = p.add_task("Claude is analyzing matches...", total=None)
        scored_jobs = score_jobs(resume, jobs)

    top_jobs = [j for j in scored_jobs if j.get("score", 0) >= args.min_score][:args.max_apply]
    print_scored_jobs(scored_jobs, top_n=5)

    if not top_jobs:
        console.print(f"[yellow]No jobs scored above {args.min_score}/100. Try a different search query.[/yellow]")
        sys.exit(0)

    # ── Step 4: Apply ───────────────────────────────────────────────────────
    console.print(f"\n[bold]Step 4/4  🚀 Applying to top {len(top_jobs)} job(s)[/bold]")

    if args.dry_run:
        console.print("[yellow]  DRY RUN mode — skipping actual applications[/yellow]")
    else:
        # Filter Easy Apply jobs only (most reliable for automation)
        easy_apply_jobs = [j for j in top_jobs if j.get("easy_apply")]
        non_easy = [j for j in top_jobs if not j.get("easy_apply")]

        if non_easy:
            console.print(f"  [dim]Skipping {len(non_easy)} non-Easy-Apply jobs (would need manual application)[/dim]")

        if not easy_apply_jobs:
            console.print("[yellow]No Easy Apply jobs in top matches. Try --min-score 60 to expand.[/yellow]")
            sys.exit(0)

        top_jobs = easy_apply_jobs

    from auto_filler import fill_easy_apply
    from tracker import log_application, print_stats

    applied_count = 0
    for job in top_jobs:
        console.print(f"\n[bold cyan]→ {job.get('title')} @ {job.get('company')}[/bold cyan]  [dim]Score: {job.get('score')}/100[/dim]")

        if not args.dry_run:
            if not Confirm.ask("   Apply to this job?", default=True):
                console.print("   [dim]Skipped[/dim]")
                continue

        success = fill_easy_apply(job.get("url", ""), resume, dry_run=args.dry_run)

        if success or args.dry_run:
            row_id = log_application(job)
            console.print(f"   [green]✅ Logged to tracker (id={row_id})[/green]")
            applied_count += 1
        else:
            console.print("   [yellow]⚠️  Application incomplete — check your browser[/yellow]")

        time.sleep(1)  # Be polite to LinkedIn

    # ── Summary ─────────────────────────────────────────────────────────────
    console.print(f"\n{'='*50}")
    console.print(f"[bold green]Done! Applied to {applied_count} job(s) today.[/bold green]")
    print_stats()
    console.print()


if __name__ == "__main__":
    main()
