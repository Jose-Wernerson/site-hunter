FROM python:3.11-slim

WORKDIR /app

# Playwright/chromium precisa dessas libs de sistema
ENV PYTHONUNBUFFERED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && playwright install --with-deps chromium

COPY . .

# Dados persistentes (banco + screenshots) ficam no volume montado em /data
ENV DATA_DIR=/data
RUN mkdir -p /data

EXPOSE 8080

CMD ["sh", "-c", "gunicorn -w 2 -b 0.0.0.0:${PORT:-8080} --timeout 120 app:app"]
