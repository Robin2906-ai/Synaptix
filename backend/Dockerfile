FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
# Use CPU wheels on x86_64; avoid installing unnecessary CUDA libraries.
RUN if [ "$(uname -m)" = x86_64 ]; then pip install torch --index-url https://download.pytorch.org/whl/cpu; fi \
    && pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home --uid 10001 app && mkdir -p /home/app/.cache && chown -R app:app /home/app/.cache /app
COPY --chown=app:app *.py schema_bootstrap.sql ./
USER app
EXPOSE 8000
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
