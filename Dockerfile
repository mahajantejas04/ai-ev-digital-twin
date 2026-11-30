# Dockerfile for AI-Powered EV Digital Twin Platform
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY backend ./backend
COPY frontend ./frontend
COPY data ./data

# Expose port (default 8000 or Render $PORT)
EXPOSE 8000
ENV PORT=8000
ENV PYTHONPATH=/app/backend

# Start FastAPI server
CMD uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT}
