#!/usr/bin/env python3
"""Select the best resume from the resumes/ folder for each job using Claude."""

import os
import json
from pathlib import Path


RESUMES_DIR = Path(__file__).parent / "resumes"


def load_resumes() -> dict[str, str]:
    """Return {filename: content} for all .txt and .pdf resumes in resumes/."""
    resumes = {}
    for f in sorted(RESUMES_DIR.glob("*.txt")):
        resumes[f.name] = f.read_text().strip()
    for f in sorted(RESUMES_DIR.glob("*.pdf")):
        try:
            from resume_parser import parse_resume
            parsed = parse_resume(str(f))
            resumes[f.name] = f"Name: {parsed.get('name','')}\nSkills: {', '.join(parsed.get('skills',[]))}\nExperience: {parsed.get('experience','')}"
        except Exception:
            resumes[f.name] = f.name  # fallback: just filename
    return resumes


def select_resume_for_job(job: dict, resumes: dict[str, str]) -> dict:
    """Ask Claude which resume best fits the job. Returns {filename, reason}."""
    import anthropic
    from config import ANTHROPIC_API_KEY, CLAUDE_MODEL

    if not resumes:
        return {"filename": None, "reason": "No resumes found in resumes/ folder"}

    if len(resumes) == 1:
        fname = list(resumes.keys())[0]
        return {"filename": fname, "reason": "Only one resume available"}

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    resume_list = "\n\n".join(
        f"--- {name} ---\n{content[:800]}"
        for name, content in resumes.items()
    )

    prompt = f"""You are a resume selection assistant.

Job: {job.get('title', '')} at {job.get('company', '')}
Job description hint: {job.get('description', job.get('title', ''))}

Available resumes:
{resume_list}

Which single resume is the best fit for this job? Reply with ONLY a JSON object:
{{"filename": "<exact filename>", "reason": "<one sentence why>"}}"""

    message = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=200,
        messages=[{"role": "user", "content": prompt}]
    )

    raw = message.content[0].text.strip()
    # Extract JSON from response
    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start != -1 and end > start:
        result = json.loads(raw[start:end])
        if result.get("filename") in resumes:
            return result

    # Fallback: return first resume
    fname = list(resumes.keys())[0]
    return {"filename": fname, "reason": "Auto-selected"}


def select_resumes_for_jobs(jobs: list[dict]) -> list[dict]:
    """For each job, add 'resume_match' key with {filename, reason}."""
    resumes = load_resumes()
    if not resumes:
        for job in jobs:
            job["resume_match"] = {"filename": None, "reason": "No resumes in resumes/ folder"}
        return jobs

    for job in jobs:
        try:
            job["resume_match"] = select_resume_for_job(job, resumes)
        except Exception as e:
            job["resume_match"] = {"filename": list(resumes.keys())[0], "reason": f"Auto-selected ({str(e)[:50]})"}

    return jobs
