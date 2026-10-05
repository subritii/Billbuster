FROM python:3.11-slim

WORKDIR /app

# Install uv
RUN pip install uv

COPY . .

# Install dependencies
RUN uv pip install --system .

# Install Playwright + Chromium
RUN playwright install-deps chromium && playwright install chromium

EXPOSE 8000

# Hosts like Render inject $PORT; fall back to 8000 locally
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
