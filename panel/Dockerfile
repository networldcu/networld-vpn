FROM python:3.12-slim-trixie
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
RUN python -m pip install --no-cache-dir --upgrade pip==26.3 setuptools==84.2.1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && groupadd -g 10001 nwv && useradd -u 10001 -g 10001 -M nwv && install -d -m 0700 -o nwv -g nwv /data
COPY app.py model.py monitor.py account.py notifications.py releases.py portal.py events.py ./
COPY templates/ templates/
COPY static/ static/
USER 10001:10001
ENV PYTHONUNBUFFERED=1
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", "--no-access-log", "--no-proxy-headers"]
