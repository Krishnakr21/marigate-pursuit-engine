FROM python:3.13-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1

# Every dependency has a ready-made wheel for Intel and ARM, so no compiler is needed.
COPY requirements.txt .
RUN pip install --no-cache-dir --root-user-action=ignore -r requirements.txt

COPY . .

# Do not run as root. /app stays writable for the SQLite file used when DATABASE_URL is not set.
RUN useradd --system app && chown app /app
USER app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
