#!/usr/bin/env python3
"""Stage 5: Track job applications in SQLite."""

import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "autoapply.db"


def log_application(job: dict) -> int:
    """Log an application to the DB. Returns new row ID."""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.execute(
        """INSERT INTO applications (job_title, company, job_url, ai_score, status)
           VALUES (?, ?, ?, ?, 'applied')""",
        (job.get("title"), job.get("company"), job.get("url"), job.get("score", 0))
    )
    row_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return row_id


def update_status(row_id: int, status: str, notes: str = ""):
    """Update application status. Status: applied|interview|offer|rejected|ghosted"""
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute(
        "UPDATE applications SET status=?, notes=? WHERE id=?",
        (status, notes, row_id)
    )
    conn.commit()
    conn.close()


def get_all() -> list[dict]:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM applications ORDER BY applied_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_stats() -> dict:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row

    total = conn.execute("SELECT COUNT(*) as n FROM applications").fetchone()["n"]
    this_week = conn.execute(
        "SELECT COUNT(*) as n FROM applications WHERE applied_at >= date('now', '-7 days')"
    ).fetchone()["n"]
    today = conn.execute(
        "SELECT COUNT(*) as n FROM applications WHERE date(applied_at) = date('now')"
    ).fetchone()["n"]
    interviews = conn.execute(
        "SELECT COUNT(*) as n FROM applications WHERE status='interview'"
    ).fetchone()["n"]
    avg_score = conn.execute(
        "SELECT AVG(ai_score) as s FROM applications"
    ).fetchone()["s"] or 0

    conn.close()
    return {
        "total": total,
        "today": today,
        "this_week": this_week,
        "interviews": interviews,
        "response_rate": round(interviews / total * 100, 1) if total > 0 else 0,
        "avg_ai_score": round(avg_score, 1)
    }


def print_list():
    from rich.console import Console
    from rich.table import Table
    from rich import box

    apps = get_all()
    console = Console()

    if not apps:
        console.print("[yellow]No applications yet. Run main.py to start applying![/yellow]")
        return

    t = Table(title=f"📋 Applications ({len(apps)} total)", box=box.ROUNDED)
    t.add_column("Date", style="dim", width=12)
    t.add_column("Job Title", style="cyan", min_width=25)
    t.add_column("Company", style="bold", min_width=18)
    t.add_column("Score", justify="center", width=7)
    t.add_column("Status", justify="center", width=12)

    status_colors = {
        "applied": "blue",
        "interview": "green",
        "offer": "bold green",
        "rejected": "red",
        "ghosted": "dim"
    }

    for a in apps:
        date = a["applied_at"][:10]
        status = a.get("status", "applied")
        color = status_colors.get(status, "white")
        score = str(a.get("ai_score", "?"))
        t.add_row(date, a.get("job_title",""), a.get("company",""),
                  score, f"[{color}]{status}[/{color}]")

    console.print(t)


def print_stats():
    from rich.console import Console
    from rich.panel import Panel

    stats = get_stats()
    console = Console()

    console.print(Panel(
        f"[bold cyan]{stats['total']}[/bold cyan] total applications\n"
        f"[bold green]{stats['today']}[/bold green] today  •  "
        f"[bold]{stats['this_week']}[/bold] this week\n"
        f"[bold yellow]{stats['interviews']}[/bold yellow] interviews  •  "
        f"[bold]{stats['response_rate']}%[/bold] response rate\n"
        f"Avg AI score: [bold]{stats['avg_ai_score']}/100[/bold]",
        title="📊 Application Stats",
        border_style="cyan"
    ))


if __name__ == "__main__":
    import sys

    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"

    if cmd == "list":
        print_list()
    elif cmd == "stats":
        print_stats()
    elif cmd == "seed":
        # Seed some demo data for testing
        demo_jobs = [
            {"title": "Senior Python Engineer", "company": "Stripe", "url": "https://linkedin.com/jobs/1", "score": 92},
            {"title": "ML Engineer", "company": "OpenAI", "url": "https://linkedin.com/jobs/2", "score": 88},
            {"title": "AI Engineer", "company": "Anthropic", "url": "https://linkedin.com/jobs/3", "score": 95},
        ]
        for j in demo_jobs:
            rid = log_application(j)
            print(f"Logged: {j['title']} @ {j['company']} (id={rid})")
        update_status(1, "interview")  # Stripe called!
        print("Seeded 3 demo applications")
        print_stats()
    else:
        print(f"Unknown command: {cmd}. Use: list | stats | seed")
