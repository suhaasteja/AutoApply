#!/usr/bin/env python3
"""Stage 1: Parse a PDF or text resume into structured JSON using Claude."""

import sys
import json
import hashlib
import sqlite3
from pathlib import Path

def _extract_text(path: Path) -> str:
    """Extract text from PDF or .txt resume."""
    if path.suffix.lower() == ".pdf":
        import pdfplumber
        with pdfplumber.open(str(path)) as pdf:
            return "\n".join(p.extract_text() or "" for p in pdf.pages)
    else:
        return path.read_text(encoding="utf-8")


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _check_cache(file_hash: str) -> dict | None:
    db_path = Path(__file__).parent / "autoapply.db"
    if not db_path.exists():
        return None
    try:
        conn = sqlite3.connect(str(db_path))
        row = conn.execute(
            "SELECT parsed_json FROM resume_cache WHERE file_hash = ?", (file_hash,)
        ).fetchone()
        conn.close()
        return json.loads(row[0]) if row else None
    except Exception:
        return None


def _save_cache(file_hash: str, data: dict):
    db_path = Path(__file__).parent / "autoapply.db"
    try:
        conn = sqlite3.connect(str(db_path))
        conn.execute(
            "INSERT OR REPLACE INTO resume_cache (file_hash, parsed_json) VALUES (?, ?)",
            (file_hash, json.dumps(data))
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def parse_resume(path: str | Path) -> dict:
    """Parse resume file → structured JSON dict."""
    import anthropic
    from config import ANTHROPIC_API_KEY, CLAUDE_MODEL

    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Resume not found: {path}")

    # Check cache first
    fhash = _file_hash(path)
    cached = _check_cache(fhash)
    if cached:
        return cached

    text = _extract_text(path)
    if not text.strip():
        raise ValueError("Could not extract text from resume")

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    prompt = f"""Extract structured information from this resume as valid JSON.
Return ONLY a JSON object with these exact keys:
{{
  "name": "Full Name",
  "email": "email@example.com",
  "phone": "555-123-4567",
  "location": "City, State",
  "summary": "1-2 sentence professional summary",
  "skills": ["skill1", "skill2", ...],
  "top_job_titles": ["Software Engineer", "ML Engineer"],
  "years_experience": 3,
  "experience": [
    {{"title": "Job Title", "company": "Company", "duration": "2022-2024", "bullets": ["achievement"]}}
  ],
  "education": [
    {{"degree": "B.S. Computer Science", "school": "University Name", "year": "2022"}}
  ]
}}

Resume text:
{text}"""

    response = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}]
    )

    raw = response.content[0].text.strip()

    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip().rstrip("```")

    data = json.loads(raw)

    # Cache it
    _save_cache(fhash, data)

    return data


def print_resume_summary(data: dict):
    """Pretty print resume summary."""
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich import box

    console = Console()

    console.print(Panel.fit(
        f"[bold cyan]{data.get('name', 'Unknown')}[/bold cyan]\n"
        f"[dim]{data.get('email', '')} | {data.get('phone', '')} | {data.get('location', '')}[/dim]\n\n"
        f"[italic]{data.get('summary', '')}[/italic]",
        title="📄 Resume Parsed",
        border_style="cyan"
    ))

    skills = data.get("skills", [])
    if skills:
        console.print(f"\n[bold]Skills ({len(skills)}):[/bold] {', '.join(skills[:15])}")
        if len(skills) > 15:
            console.print(f"  [dim]...and {len(skills)-15} more[/dim]")

    exp = data.get("experience", [])
    if exp:
        t = Table(box=box.SIMPLE, show_header=True, header_style="bold magenta")
        t.add_column("Title", style="cyan")
        t.add_column("Company")
        t.add_column("Duration", style="dim")
        for e in exp[:4]:
            t.add_row(e.get("title",""), e.get("company",""), e.get("duration",""))
        console.print("\n", t)


if __name__ == "__main__":
    resume_path = sys.argv[1] if len(sys.argv) > 1 else "sample_resume.txt"
    print(f"Parsing: {resume_path}")

    data = parse_resume(resume_path)
    print_resume_summary(data)

    print("\nFull JSON:")
    print(json.dumps(data, indent=2))
