#!/usr/bin/env python3
"""Stage 3: Score job listings against resume using Claude."""

import json
import sys
from pathlib import Path


def score_jobs(resume: dict, jobs: list[dict]) -> list[dict]:
    """Score a list of jobs against resume. Returns jobs sorted by score."""
    import anthropic
    from config import ANTHROPIC_API_KEY, CLAUDE_MODEL

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    resume_summary = {
        "name": resume.get("name"),
        "skills": resume.get("skills", []),
        "years_experience": resume.get("years_experience", 0),
        "top_job_titles": resume.get("top_job_titles", []),
        "experience_summary": [
            f"{e['title']} at {e['company']}" for e in resume.get("experience", [])[:3]
        ]
    }

    jobs_text = json.dumps([
        {"index": i, "title": j.get("title"), "company": j.get("company"),
         "description": j.get("description", j.get("title",""))[:500]}
        for i, j in enumerate(jobs)
    ], indent=2)

    prompt = f"""You are a job matching expert. Score each job listing against this candidate's profile.

CANDIDATE PROFILE:
{json.dumps(resume_summary, indent=2)}

JOB LISTINGS:
{jobs_text}

For each job, return a JSON array with objects:
{{
  "index": <original index>,
  "score": <0-100 integer, 100 = perfect match>,
  "match_reasons": ["reason1", "reason2"],
  "concerns": ["concern if any"],
  "apply": <true if score >= 65>
}}

Scoring criteria:
- Skills overlap (40 pts): how many resume skills match job requirements
- Title/level fit (30 pts): seniority and role type alignment
- Industry/domain fit (20 pts): domain experience relevance
- Growth potential (10 pts): career trajectory alignment

Return ONLY a valid JSON array, no other text."""

    response = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}]
    )

    raw = response.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip().rstrip("```")

    scores = json.loads(raw)

    # Merge scores back into job dicts and sort
    score_map = {s["index"]: s for s in scores}
    for i, job in enumerate(jobs):
        s = score_map.get(i, {})
        job["score"] = s.get("score", 0)
        job["match_reasons"] = s.get("match_reasons", [])
        job["concerns"] = s.get("concerns", [])
        job["should_apply"] = s.get("apply", job.get("score", 0) >= 65)

    return sorted(jobs, key=lambda j: j.get("score", 0), reverse=True)


def print_scored_jobs(jobs: list[dict], top_n: int = 5):
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich import box

    console = Console()
    console.print(f"\n[bold]🤖 AI Match Scores — Top {min(top_n, len(jobs))} Jobs[/bold]\n")

    for i, job in enumerate(jobs[:top_n], 1):
        score = job.get("score", 0)
        color = "green" if score >= 80 else "yellow" if score >= 65 else "red"
        ea = "⚡ Easy Apply" if job.get("easy_apply") else "📝 Apply"

        reasons = "\n".join(f"  ✓ {r}" for r in job.get("match_reasons", [])[:3])
        concerns = "\n".join(f"  ⚠ {c}" for c in job.get("concerns", [])[:2])

        body = f"[{color}]{score}/100[/{color}]  {ea}\n"
        if reasons:
            body += f"\n[green]{reasons}[/green]"
        if concerns:
            body += f"\n[yellow]{concerns}[/yellow]"

        console.print(Panel(
            body,
            title=f"[bold cyan]#{i} {job.get('title','')}[/bold cyan] @ [bold]{job.get('company','')}[/bold]",
            border_style=color,
            padding=(0, 1)
        ))


if __name__ == "__main__":
    # Quick test with dummy data
    sample_resume = {
        "name": "Suhaas Teja Vijjagiri",
        "skills": ["Python", "JavaScript", "React", "Claude API", "FastAPI", "AWS", "Docker"],
        "years_experience": 3,
        "top_job_titles": ["Software Engineer", "AI Engineer"],
        "experience": [
            {"title": "AI Engineer", "company": "ARA"},
            {"title": "Software Engineer", "company": "Freelance"}
        ]
    }

    sample_jobs = [
        {"title": "Senior Python Developer", "company": "Stripe", "description": "Python, FastAPI, AWS, distributed systems", "easy_apply": True},
        {"title": "ML Engineer", "company": "OpenAI", "description": "Python, ML, LLMs, research experience preferred", "easy_apply": False},
        {"title": "Frontend Developer", "company": "Airbnb", "description": "React, TypeScript, CSS, design systems", "easy_apply": True},
    ]

    scored = score_jobs(sample_resume, sample_jobs)
    print_scored_jobs(scored)
