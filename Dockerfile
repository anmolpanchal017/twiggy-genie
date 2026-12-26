FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1
COPY . .
RUN uv sync --locked --no-dev
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000 8501
CMD ["sh","-c","exec uvicorn backend.app.main:app --host 0.0.0.0 --port \"${PORT:-8000}\""]
