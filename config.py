import os
import pathlib

from dotenv import load_dotenv

BASE_DIR = pathlib.Path(__file__).parent
load_dotenv(BASE_DIR / ".env", override=True)

# Paths
DB_PATH = BASE_DIR / "autoapply.db"
RESUME_PATH = BASE_DIR / "resume.pdf"

# Claude
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL = "claude-opus-4-6"

# Job search
DEFAULT_LOCATION = "United States"
JOBS_PER_SEARCH = 15
MIN_SCORE_TO_APPLY = 70  # 0-100

# browser-harness (use full pyenv path since it may not be on $PATH in subprocesses)
import shutil as _shutil
BROWSER_HARNESS_CMD = (
    _shutil.which("browser-harness") or
    "/Users/mac/.pyenv/versions/3.11.8/bin/browser-harness"
)
HEADLESS = False  # Watch the magic happen!
