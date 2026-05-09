#!/usr/bin/env python3
"""AutoApply Web UI — Flask server"""

import sys, os, json, time, threading, queue, sqlite3
from pathlib import Path
from flask import Flask, render_template, jsonify, request, Response, stream_with_context

sys.path.insert(0, str(Path(__file__).parent))

import config  # noqa: F401 — loads .env before pipeline reads ANTHROPIC_API_KEY

app = Flask(__name__)
DB_PATH = Path(__file__).parent / "autoapply.db"

# Global pipeline event queue (one run at a time for demo)
_pipeline_queue: queue.Queue = queue.Queue()
_pipeline_running = False


# ── DB helpers ──────────────────────────────────────────────────────────────

def db():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def get_stats():
    c = db()
    total = c.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
    today = c.execute("SELECT COUNT(*) FROM applications WHERE date(applied_at)=date('now')").fetchone()[0]
    interviews = c.execute("SELECT COUNT(*) FROM applications WHERE status='interview'").fetchone()[0]
    offers = c.execute("SELECT COUNT(*) FROM applications WHERE status='offer'").fetchone()[0]
    avg = c.execute("SELECT AVG(ai_score) FROM applications").fetchone()[0] or 0
    c.close()
    return {"total": total, "today": today, "interviews": interviews,
            "offers": offers, "avg_score": round(avg, 1),
            "response_rate": round(interviews / total * 100, 1) if total else 0}


def get_applications(limit=50):
    c = db()
    rows = c.execute(
        "SELECT * FROM applications ORDER BY applied_at DESC LIMIT ?", (limit,)
    ).fetchall()
    c.close()
    return [dict(r) for r in rows]


# ── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/stats")
def api_stats():
    return jsonify(get_stats())


@app.route("/api/applications")
def api_applications():
    return jsonify(get_applications())


@app.route("/api/update-status", methods=["POST"])
def api_update_status():
    data = request.json
    c = db()
    c.execute("UPDATE applications SET status=? WHERE id=?",
              (data["status"], data["id"]))
    c.commit()
    c.close()
    return jsonify({"ok": True})


@app.route("/api/seed-demo", methods=["POST"])
def api_seed_demo():
    """Seed demo data for hackathon showcase."""
    demo_jobs = [
        ("Senior AI Engineer", "Anthropic", "https://linkedin.com/jobs/1", 97, "interview"),
        ("ML Engineer", "OpenAI", "https://linkedin.com/jobs/2", 91, "applied"),
        ("Python Developer", "Stripe", "https://linkedin.com/jobs/3", 88, "applied"),
        ("Backend Engineer", "Figma", "https://linkedin.com/jobs/4", 82, "applied"),
        ("AI Research Engineer", "Google DeepMind", "https://linkedin.com/jobs/5", 95, "offer"),
        ("Software Engineer", "Airbnb", "https://linkedin.com/jobs/6", 75, "applied"),
        ("Full Stack Developer", "Vercel", "https://linkedin.com/jobs/7", 79, "applied"),
    ]
    c = db()
    c.execute("DELETE FROM applications")
    for title, company, url, score, status in demo_jobs:
        c.execute(
            "INSERT INTO applications (job_title, company, job_url, ai_score, status) VALUES (?,?,?,?,?)",
            (title, company, url, score, status)
        )
    c.commit()
    c.close()
    return jsonify({"ok": True, "count": len(demo_jobs)})


@app.route("/api/run", methods=["POST"])
def api_run():
    """Trigger the AutoApply pipeline. Returns SSE stream of progress events."""
    global _pipeline_running

    data = request.json or {}
    query = data.get("query", "AI engineer Python")
    dry_run = data.get("dry_run", True)

    def generate():
        global _pipeline_running
        if _pipeline_running:
            yield f"data: {json.dumps({'type':'error','msg':'Pipeline already running'})}\n\n"
            return

        _pipeline_running = True

        def emit(event_type, msg, payload=None):
            obj = {"type": event_type, "msg": msg}
            if payload:
                obj.update(payload)
            yield f"data: {json.dumps(obj)}\n\n"

        try:
            api_key = os.environ.get("ANTHROPIC_API_KEY", "")
            if not api_key:
                yield f"data: {json.dumps({'type':'error','msg':'ANTHROPIC_API_KEY not set. Add it to .env (see .env.example) or export it in your shell.'})}\n\n"
                return

            # Step 1: Parse resume
            yield f"data: {json.dumps({'type':'step','step':1,'msg':'📄 Parsing resume...'})}\n\n"
            time.sleep(0.5)

            resume_path = Path(__file__).parent / "resume.pdf"
            if not resume_path.exists():
                resume_path = Path(__file__).parent / "sample_resume.txt"

            from resume_parser import parse_resume
            resume = parse_resume(str(resume_path))

            rname = resume.get('name', '?')
            resume_evt = json.dumps({'type':'resume','msg':f'✅ Resume parsed: {rname}','skills':resume.get('skills',[])[:8],'name':resume.get('name',''),'email':resume.get('email','')})
            yield f"data: {resume_evt}\n\n"
            time.sleep(0.3)

            # Step 2: Scrape jobs
            yield f"data: {json.dumps({'type':'step','step':2,'msg':f'🔍 Searching LinkedIn for: {query}'})}\n\n"

            from job_scraper import search_linkedin_jobs
            jobs = search_linkedin_jobs(query, count=10)

            if not jobs:
                # Use mock jobs for demo if LinkedIn not available
                jobs = [
                    {"title": "Senior AI Engineer", "company": "Anthropic", "url": "https://linkedin.com/jobs/1", "easy_apply": True, "location": "San Francisco"},
                    {"title": "ML Engineer", "company": "OpenAI", "url": "https://linkedin.com/jobs/2", "easy_apply": True, "location": "Remote"},
                    {"title": "Python Developer", "company": "Stripe", "url": "https://linkedin.com/jobs/3", "easy_apply": True, "location": "New York"},
                    {"title": "Backend Engineer", "company": "Figma", "url": "https://linkedin.com/jobs/4", "easy_apply": False, "location": "Remote"},
                    {"title": "AI Research Engineer", "company": "Google DeepMind", "url": "https://linkedin.com/jobs/5", "easy_apply": True, "location": "London"},
                ]
                yield f"data: {json.dumps({'type':'warning','msg':'⚠️ LinkedIn not reachable — using demo data'})}\n\n"

            yield f"data: {json.dumps({'type':'jobs_found','msg':f'✅ Found {len(jobs)} jobs','count':len(jobs),'jobs':jobs})}\n\n"
            time.sleep(0.5)

            # Step 3: Score jobs
            yield f"data: {json.dumps({'type':'step','step':3,'msg':'🤖 Claude is scoring each job...'})}\n\n"

            from ai_matcher import score_jobs
            scored = score_jobs(resume, jobs)

            yield f"data: {json.dumps({'type':'scored','msg':f'✅ Scoring complete','jobs':[{'title':j.get('title'),'company':j.get('company'),'score':j.get('score',0),'easy_apply':j.get('easy_apply',False),'match_reasons':j.get('match_reasons',[])[:2],'url':j.get('url','')} for j in scored]})}\n\n"
            time.sleep(0.3)

            # Step 3.5: Resume matching — pick best resume per job
            yield f"data: {json.dumps({'type':'step','step':3,'msg':'📂 Matching resumes to jobs...'})}\n\n"

            from resume_selector import select_resumes_for_jobs, load_resumes
            available_resumes = list(load_resumes().keys())
            scored = select_resumes_for_jobs(scored)

            resume_matches = [
                {
                    'title': j.get('title'),
                    'company': j.get('company'),
                    'resume': j.get('resume_match', {}).get('filename', '—'),
                    'reason': j.get('resume_match', {}).get('reason', '')
                }
                for j in scored
            ]
            yield f"data: {json.dumps({'type':'resume_matched','msg':f'✅ Resumes matched ({len(available_resumes)} available)','matches': resume_matches, 'available': available_resumes})}\n\n"
            time.sleep(0.3)

            # Step 4: Apply to top Easy Apply jobs
            top = [j for j in scored if j.get("score", 0) >= 70 and j.get("easy_apply")][:3]

            if dry_run:
                yield f"data: {json.dumps({'type':'step','step':4,'msg':f'🔍 DRY RUN: Would apply to {len(top)} jobs'})}\n\n"
                for job in top:
                    dry_evt = json.dumps({'type':'applying','msg':f'[DRY RUN] {job.get("title")} @ {job.get("company")}','job':job})
                    yield f"data: {dry_evt}\n\n"
                    time.sleep(1)

                    # Log it anyway for demo
                    c = db()
                    c.execute("INSERT INTO applications (job_title,company,job_url,ai_score,status) VALUES (?,?,?,?,?)",
                              (job.get("title"), job.get("company"), job.get("url"), job.get("score",0), "applied"))
                    c.commit()
                    c.close()

                    logged_evt = json.dumps({'type':'applied','msg':f'✅ Logged: {job.get("title")} @ {job.get("company")}','job':job})
                    yield f"data: {logged_evt}\n\n"
                    time.sleep(0.5)
            else:
                yield f"data: {json.dumps({'type':'step','step':4,'msg':f'🚀 Applying to {len(top)} top jobs...'})}\n\n"
                from auto_filler import fill_easy_apply
                for job in top:
                    fill_evt = json.dumps({'type':'applying','msg':f'Filling: {job.get("title")} @ {job.get("company")}','job':job})
                    yield f"data: {fill_evt}\n\n"
                    success = fill_easy_apply(job.get("url",""), resume)
                    if success:
                        c = db()
                        c.execute("INSERT INTO applications (job_title,company,job_url,ai_score,status) VALUES (?,?,?,?,?)",
                                  (job.get("title"), job.get("company"), job.get("url"), job.get("score",0), "applied"))
                        c.commit()
                        c.close()
                        applied_evt = json.dumps({'type':'applied','msg':f'✅ Applied: {job.get("title")} @ {job.get("company")}','job':job})
                        yield f"data: {applied_evt}\n\n"
                    time.sleep(1)

            yield f"data: {json.dumps({'type':'done','msg':'🎉 Pipeline complete!'})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type':'error','msg':f'Error: {str(e)}'})}\n\n"
        finally:
            _pipeline_running = False

    return Response(stream_with_context(generate()), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print(f"\n🚀 AutoApply UI → http://localhost:{port}\n")
    app.run(debug=False, port=port, threaded=True)
