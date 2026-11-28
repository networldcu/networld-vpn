FROM python:3.12-slim-trixie
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends wireguard-tools iproute2 iptables tzdata && rm -rf /var/lib/apt/lists/* && mkdir -p /data /run/nwv && chmod 700 /data
RUN python -m pip install --no-cache-dir --upgrade pip==26.3 setuptools==84.2.1
WORKDIR /app
COPY agent.py ledger.py quota.py telemetry.py ./
ENV PYTHONUNBUFFERED=1
CMD ["python", "agent.py"]
