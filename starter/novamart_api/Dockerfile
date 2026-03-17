FROM python:3.10-slim

WORKDIR /app

# Copy requirements first to leverage Docker layer caching.
# If requirements.txt hasn't changed, this layer is reused on re-builds —
# this is the caching strategy referenced in the lesson's troubleshooting table
# and in the pipeline_runs.csv data (docker_cache_active field, Week 7+).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
