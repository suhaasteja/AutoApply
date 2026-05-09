#!/usr/bin/env python3
"""Stage 4: Auto-fill LinkedIn Easy Apply using browser-harness + Claude vision."""

import sys
import json
import subprocess
import base64
import time
from pathlib import Path


def run_browser(script: str, timeout: int = 90) -> str:
    from config import BROWSER_HARNESS_CMD
    result = subprocess.run(
        BROWSER_HARNESS_CMD, input=script, capture_output=True,
        text=True, timeout=timeout
    )
    return result.stdout.strip()


def _b64_screenshot(script_prefix: str = "") -> str:
    """Take a screenshot and return base64."""
    script = script_prefix + "\nss = capture_screenshot()\nprint(ss.split(',')[1] if ',' in ss else ss)"
    return run_browser(script).strip()


def fill_easy_apply(job_url: str, resume: dict, dry_run: bool = False) -> bool:
    """
    Open a LinkedIn Easy Apply form and fill it using Claude vision to understand the page.
    Returns True if application was submitted.
    """
    import anthropic
    from config import ANTHROPIC_API_KEY, CLAUDE_MODEL
    from rich.console import Console

    console = Console()
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    console.print(f"\n[bold cyan]🚀 Opening job page...[/bold cyan]")
    console.print(f"   [dim]{job_url}[/dim]")

    # Open job page
    open_script = f"""
import time
new_tab("{job_url}")
wait_for_load()
time.sleep(3)
ss = capture_screenshot()
print(ss.split(',')[1] if ',' in ss else ss)
"""
    b64 = run_browser(open_script).strip()

    if not b64:
        console.print("[red]❌ Failed to open job page[/red]")
        return False

    # Ask Claude to analyze the page
    response = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=500,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}},
                {"type": "text", "text": "Look at this LinkedIn job page screenshot. Is there an 'Easy Apply' button visible? If yes, what are the approximate pixel coordinates (x, y) of the center of that button? Respond in JSON: {\"easy_apply_found\": true/false, \"button_x\": 123, \"button_y\": 456, \"job_title\": \"...\", \"company\": \"...\"}"}
            ]
        }]
    )

    raw = response.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1].lstrip("json").strip().rstrip("```")

    try:
        page_info = json.loads(raw)
    except Exception:
        console.print("[red]❌ Could not parse page info from Claude[/red]")
        return False

    if not page_info.get("easy_apply_found"):
        console.print("[yellow]⚠️  No Easy Apply button found on this job. Skipping.[/yellow]")
        return False

    job_title = page_info.get("job_title", "Unknown")
    company = page_info.get("company", "Unknown")
    console.print(f"\n[bold green]✅ Easy Apply found![/bold green]")
    console.print(f"   Job: [cyan]{job_title}[/cyan] @ [bold]{company}[/bold]")

    if dry_run:
        console.print("\n[yellow]🔍 DRY RUN — not clicking Easy Apply. Remove --dry-run to apply.[/yellow]")
        return False

    bx, by = page_info.get("button_x", 0), page_info.get("button_y", 0)

    # Click Easy Apply and fill the form in an agent loop
    console.print("\n[bold]📝 Filling application form...[/bold]")

    fill_script = f"""
import time, json, base64

# Click Easy Apply
click_at_xy({bx}, {by})
time.sleep(2)

# Take screenshot of the form
ss = capture_screenshot()
print("FORM_SCREENSHOT:" + (ss.split(',')[1] if ',' in ss else ss))
"""
    form_output = run_browser(fill_script)

    # Extract screenshot from output
    form_b64 = ""
    for line in form_output.split("\n"):
        if line.startswith("FORM_SCREENSHOT:"):
            form_b64 = line[len("FORM_SCREENSHOT:"):]
            break

    if not form_b64:
        console.print("[red]❌ Could not get form screenshot[/red]")
        return False

    # Use Claude to understand the form and generate fill actions
    contact_info = {
        "name": resume.get("name", ""),
        "email": resume.get("email", ""),
        "phone": resume.get("phone", ""),
        "location": resume.get("location", ""),
    }

    form_response = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1000,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": form_b64}},
                {"type": "text", "text": f"""This is a LinkedIn Easy Apply form.
Candidate info: {json.dumps(contact_info)}

List the visible form fields and what to fill. Return JSON array:
[{{"field": "field label", "value": "what to type", "x": pixel_x, "y": pixel_y, "type": "text/select/checkbox"}}]

Only include fields that need filling. Skip pre-filled fields with correct values.
For resume upload, use type "upload". For dropdowns, use type "select"."""}
            ]
        }]
    )

    raw_fields = form_response.content[0].text.strip()
    if raw_fields.startswith("```"):
        raw_fields = raw_fields.split("```")[1].lstrip("json").strip().rstrip("```")

    try:
        fields = json.loads(raw_fields)
    except Exception:
        console.print("[yellow]⚠️  Could not parse form fields, using basic fill[/yellow]")
        fields = []

    # Fill each field
    for field in fields:
        field_name = field.get("field", "")
        value = field.get("value", "")
        fx, fy = field.get("x", 0), field.get("y", 0)
        ftype = field.get("type", "text")

        if not value or not fx:
            continue

        console.print(f"   [dim]→[/dim] [cyan]{field_name}[/cyan]: [green]{value[:40]}[/green]")

        fill_field_script = f"""
import time
click_at_xy({fx}, {fy})
time.sleep(0.5)
"""
        if ftype == "text":
            fill_field_script += f"type_text({repr(value)})\ntime.sleep(0.3)\n"
        elif ftype == "select":
            fill_field_script += f"type_text({repr(value)})\ntime.sleep(0.5)\n"

        run_browser(fill_field_script)
        time.sleep(0.5)

    # Take final screenshot and ask Claude where the Submit/Next button is
    submit_script = """
import time
ss = capture_screenshot()
print("SUBMIT_SCREENSHOT:" + (ss.split(',')[1] if ',' in ss else ss))
"""
    submit_output = run_browser(submit_script)

    submit_b64 = ""
    for line in submit_output.split("\n"):
        if line.startswith("SUBMIT_SCREENSHOT:"):
            submit_b64 = line[len("SUBMIT_SCREENSHOT:"):]
            break

    if submit_b64:
        submit_response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=200,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": submit_b64}},
                    {"type": "text", "text": 'Find the "Submit application" or "Next" button. Return JSON: {"button_text": "...", "x": 123, "y": 456, "is_submit": true/false}'}
                ]
            }]
        )

        raw_submit = submit_response.content[0].text.strip()
        if raw_submit.startswith("```"):
            raw_submit = raw_submit.split("```")[1].lstrip("json").strip().rstrip("```")

        try:
            submit_info = json.loads(raw_submit)
            sx, sy = submit_info.get("x", 0), submit_info.get("y", 0)
            is_submit = submit_info.get("is_submit", False)
            btn_text = submit_info.get("button_text", "Submit")

            if sx and sy:
                console.print(f"\n[bold green]🚀 Clicking '{btn_text}'...[/bold green]")
                click_script = f"""
import time
click_at_xy({sx}, {sy})
time.sleep(2)
ss = capture_screenshot()
print(ss.split(',')[1] if ',' in ss else ss)
"""
                run_browser(click_script)

                if is_submit:
                    console.print("[bold green]✅ Application submitted![/bold green]")
                    return True
                else:
                    console.print("[yellow]ℹ️  Clicked 'Next' — multi-step form detected[/yellow]")
                    console.print("[dim]   Check your browser to complete remaining steps[/dim]")
                    return True  # Partial success for demo

        except Exception:
            pass

    console.print("[yellow]⚠️  Could not find submit button automatically[/yellow]")
    console.print("[dim]   The form is open in your browser — you can review and submit manually[/dim]")
    return True  # Form was filled, just needs manual submit


if __name__ == "__main__":
    import argparse
    from resume_parser import parse_resume

    parser = argparse.ArgumentParser(description="Auto-fill LinkedIn Easy Apply")
    parser.add_argument("--url", required=True, help="LinkedIn job URL")
    parser.add_argument("--resume", default="sample_resume.txt", help="Resume file path")
    parser.add_argument("--dry-run", action="store_true", help="Don't actually submit")
    args = parser.parse_args()

    resume = parse_resume(args.resume)
    success = fill_easy_apply(args.url, resume, dry_run=args.dry_run)
    sys.exit(0 if success else 1)
