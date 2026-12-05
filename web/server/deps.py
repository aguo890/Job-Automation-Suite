"""Path wiring so the API can import the existing suite modules without Streamlit running.

Imports resolve exactly like the Streamlit pages do (root on sys.path for cv_bridge/ai_tailor,
job-scraping-app on sys.path for utils/, config_utils, main). Streamlit itself is importable
(installed in the same venv) and its st.cache_data / st.error calls degrade to no-ops outside
a Streamlit session.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # repo root
APP_DIR = ROOT / "job-scraping-app"
STATIC_DIR = ROOT / "web" / "static"

# Root must win: job-scraping-app/ contains empty cv_bridge.py / ai_tailor.py stubs that would
# otherwise shadow the real root modules (the Streamlit pages rely on the same ordering).
for p in (str(APP_DIR), str(ROOT)):
    if p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)

# Streamlit prints "missing ScriptRunContext" warnings when its APIs are touched outside a
# session; the bare-mode flag silences them so the API log stays readable.
os.environ.setdefault("STREAMLIT_SERVER_HEADLESS", "true")
os.environ.setdefault("STREAMLIT_LOGGER_LEVEL", "error")
