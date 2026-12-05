FROM python:3.12-slim

# Set working directory
WORKDIR /app

# -----------------------------------------------------------------------------
# Stage 1: OS Dependencies
# -----------------------------------------------------------------------------
# Install system packages required for PDF generation and compilation
RUN apt-get update && apt-get install -y \
    curl \
    gcc \
    git \
    libgl1 \
    libglib2.0-0 \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# -----------------------------------------------------------------------------
# [AI AGENT CONTEXT]: Dependencies are managed via pip-tools and pyproject.toml.
# This requirements.txt and job-scraping-app/requirements.txt contain 
# cryptographic hashes for supply chain security.
COPY requirements.txt ./
COPY job-scraping-app/requirements.txt ./job-scraping-app/
COPY rendercv/pyproject.toml ./rendercv/

# Install Python dependencies using the exact-version lockfiles
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install --no-cache-dir -r job-scraping-app/requirements.txt
# Note: rendercv deps are installed in Stage 4 via pip install -e

# -----------------------------------------------------------------------------
# Stage 3: Application Code
# -----------------------------------------------------------------------------
# Copy the actual source code
COPY rendercv/ ./rendercv/
COPY job-scraping-app/ ./job-scraping-app/
COPY scripts/ ./scripts/
COPY core/ ./core/
COPY web/ ./web/
COPY cv_bridge.py ai_tailor.py ./

# -----------------------------------------------------------------------------
# Stage 4: Local Package Install
# -----------------------------------------------------------------------------
# Install local packages in editable mode so changes to source are immediate
RUN pip install -e "./rendercv[full]"
RUN pip install -e ./job-scraping-app

# -----------------------------------------------------------------------------
# Stage 5: Entry
# -----------------------------------------------------------------------------
EXPOSE 8501

# Run the web frontend + API (web/). The legacy Streamlit UI can still be started with:
#   streamlit run job-scraping-app/dashboard.py --server.port=8503 --server.address=0.0.0.0
CMD ["python", "-m", "uvicorn", "web.server.main:app", "--host", "0.0.0.0", "--port", "8501"]
