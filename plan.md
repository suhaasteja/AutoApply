# AutoApply — AI Job Application Agent
> Powered by ARA (your AI on Mac)

## Pitch
AutoApply uses ARA as the orchestrator to watch your resume, search LinkedIn for matching jobs, score them with AI, and auto-fill applications on your behalf — in real time.

**Demo flow (2 min):**
1. `python main.py --resume resume.pdf` 
2. ARA reads your resume → extracts skills/experience
3. ARA searches LinkedIn → finds matching jobs
4. Claude scores each job 0-100 against your profile
5. You press Enter → watch ARA fill out LinkedIn Easy Apply live
6. Application submitted → logged to tracker

**Why this wins:**
- Live browser automation judges can watch (never gets old)
- Real problem: job hunting is time-consuming and painful
- Clear SaaS model: $29/mo or pay-per-application
- Novel ARA angle: ARA is the orchestrator, not just a chatbot

---

## Tech Stack
- **Python 3.11** — core logic
- **Anthropic SDK** — Claude for resume parsing, job scoring, form understanding
- **browser-harness** — CDP browser automation (already installed)
- **pdfplumber** — PDF text extraction
- **rich** — terminal UI
- **SQLite** — application tracking (zero setup)
- **ARA** — orchestrator, screen capture, notifications

---

## Stages

### Stage 1: Project Setup + Resume Parser
**What:** Environment check, install deps, SQLite schema, PDF → structured JSON via Claude
**Files:** `setup.py`, `resume_parser.py`, `config.py`, `requirements.txt`, `sample_resume.pdf`

**Verify:**
```bash
python setup.py           # prints ✅ for each dependency
python resume_parser.py sample_resume.pdf  # prints JSON: name, skills, experience
```
**Git commit:** `feat: stage 1 - setup and resume parser`

---

### Stage 2: LinkedIn Job Scraper
**What:** Uses browser-harness to search LinkedIn Jobs for roles matching resume skills. Returns job title, company, URL, Easy Apply flag.
**Files:** `job_scraper.py`

**Verify:**
```bash
python job_scraper.py "python developer"  # prints JSON list of 10+ jobs
```
**Git commit:** `feat: stage 2 - LinkedIn job scraper`

---

### Stage 3: AI Job Scorer
**What:** Claude reads resume JSON + job listing details, scores 0-100 for fit. Returns ranked list with reasons.
**Files:** `ai_matcher.py`

**Verify:**
```bash
python ai_matcher.py  # prints ranked jobs with scores like "92/100 - matches 8/10 skills"
```
**Git commit:** `feat: stage 3 - AI job scorer`

---

### Stage 4: Auto-Fill Engine (THE WOW MOMENT)
**What:** Opens LinkedIn Easy Apply for top job. Claude analyzes the form via screenshot. Fills each field (name, email, phone, resume upload, screening questions). Submits.
**Files:** `auto_filler.py`

**Verify:**
```bash
python auto_filler.py --url "<linkedin-job-url>" --dry-run  # fills form but doesn't submit
python auto_filler.py --url "<linkedin-job-url>"            # live submit
```
**Git commit:** `feat: stage 4 - auto-fill LinkedIn Easy Apply`

---

### Stage 5: Application Tracker
**What:** SQLite DB logs every application (job, company, date, score, status). CLI to view history.
**Files:** `tracker.py`

**Verify:**
```bash
python tracker.py list    # shows table of all applications
python tracker.py stats   # shows: total applied, this week, response rate
```
**Git commit:** `feat: stage 5 - application tracker`

---

### Stage 6: Demo Polish
**What:** `main.py` orchestrates full flow with rich terminal UI. Single launch command. Demo mode with pre-seeded resume.
**Files:** `main.py`, `demo.sh`

**Verify:**
```bash
bash demo.sh  # full flow: parse → search → score → apply → track
```
**Git commit:** `feat: stage 6 - demo polish + full orchestration`

---

## Business Model
- **Starter**: $0 — 3 applications/month
- **Pro**: $29/mo — unlimited applications + tracking + follow-up drafts
- **Teams**: $99/mo — team dashboard, recruiter analytics

## Launch
```bash
bash demo.sh
```
