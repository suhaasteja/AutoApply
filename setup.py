#!/usr/bin/env python3
"""Stage 1: Environment setup and verification."""

import sys
import subprocess
import sqlite3
import os
from pathlib import Path

def check(label, ok, fix=""):
    if ok:
        print(f"  ✅  {label}")
    else:
        print(f"  ❌  {label}")
        if fix:
            print(f"      Fix: {fix}")
    return ok

def main():
    print("\n🤖 AutoApply — Setup Check\n")
    all_ok = True

    # Python version
    v = sys.version_info
    all_ok &= check(f"Python {v.major}.{v.minor}", v.major == 3 and v.minor >= 10,
                    "Need Python 3.10+")

    # Pip install deps
    print("\n📦 Installing dependencies...")
    req_path = Path(__file__).parent / "requirements.txt"
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-q", "-r", str(req_path)],
        capture_output=True, text=True
    )
    dep_ok = result.returncode == 0
    all_ok &= check("Dependencies installed", dep_ok, f"Run: pip install -r requirements.txt\n{result.stderr}")

    # Anthropic SDK + key
    try:
        import anthropic
        key = os.environ.get("ANTHROPIC_API_KEY", "")
        all_ok &= check("Anthropic SDK", True)
        all_ok &= check("ANTHROPIC_API_KEY set", bool(key),
                        "copy .env.example to .env and set ANTHROPIC_API_KEY, or export it")
    except ImportError:
        all_ok &= check("Anthropic SDK", False, "pip install anthropic")

    # pdfplumber
    try:
        import pdfplumber
        all_ok &= check("pdfplumber (PDF parsing)", True)
    except ImportError:
        all_ok &= check("pdfplumber", False, "pip install pdfplumber")

    # rich
    try:
        from rich.console import Console
        all_ok &= check("rich (terminal UI)", True)
    except ImportError:
        all_ok &= check("rich", False, "pip install rich")

    # browser-harness (check PATH and pyenv fallback)
    import shutil
    bh_path = (shutil.which("browser-harness") or
               "/Users/mac/.pyenv/versions/3.11.8/bin/browser-harness")
    bh_exists = os.path.exists(bh_path)
    all_ok &= check(f"browser-harness ({bh_path})", bh_exists,
                    "cd ~/Developer/browser-harness && pip install -e .")

    # Create SQLite DB
    print("\n🗄️  Setting up database...")
    db_path = Path(__file__).parent / "autoapply.db"
    try:
        conn = sqlite3.connect(str(db_path))
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS applications (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                applied_at  TEXT NOT NULL DEFAULT (datetime('now')),
                job_title   TEXT,
                company     TEXT,
                job_url     TEXT,
                ai_score    INTEGER,
                status      TEXT DEFAULT 'applied',
                notes       TEXT
            );

            CREATE TABLE IF NOT EXISTS resume_cache (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                file_hash   TEXT UNIQUE,
                parsed_json TEXT,
                cached_at   TEXT NOT NULL DEFAULT (datetime('now'))
            );
        """)
        conn.commit()
        conn.close()
        all_ok &= check(f"SQLite DB created at {db_path.name}", True)
    except Exception as e:
        all_ok &= check("SQLite DB", False, str(e))

    # Sample resume check
    resume_path = Path(__file__).parent / "resume.pdf"
    sample_path = Path(__file__).parent / "sample_resume.txt"
    if not resume_path.exists():
        # Create a sample text resume for demos
        sample_path.write_text("""Suhaas Teja Vijjagiri
Email: suhaastejav@gmail.com | Phone: (555) 123-4567 | LinkedIn: linkedin.com/in/suhaas

SUMMARY
Software engineer with 3+ years building AI-powered applications, web automation tools, and full-stack systems.

SKILLS
Python, JavaScript, TypeScript, React, Node.js, FastAPI, Django, PostgreSQL, Redis, Docker, AWS, Claude API, OpenAI API, browser automation, computer vision

EXPERIENCE
AI Engineer — ARA (Mediar AI)                                          2024–Present
- Built preventive health agent that monitors user stress via screen activity
- Implemented browser automation pipeline using CDP and computer use APIs
- Developed multi-agent orchestration system for macOS desktop control

Software Engineer — Freelance                                          2022–2024
- Built 10+ production web applications for startups
- Automated data pipelines saving 20+ hours/week per client

EDUCATION
B.S. Computer Science — University of California                       2022
GPA: 3.8 | Relevant: AI/ML, Distributed Systems, HCI
""")
        all_ok &= check("Sample resume created (sample_resume.txt)", True)
        print("      ⚠️  Drop your own resume.pdf in the project folder to use your real resume!")
    else:
        all_ok &= check("resume.pdf found", True)

    print()
    if all_ok:
        print("🚀 All checks passed! Run: python main.py\n")
    else:
        print("⚠️  Fix the issues above, then re-run setup.py\n")

    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
