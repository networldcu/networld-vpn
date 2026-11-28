FROM python:3.12-slim-trixie
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends wireguard-tools iproute2 iptables tzdata && rm -rf /var/lib/apt/lists/* && mkdir -p /data /run/nwv && chmod 700 /data
RUN python -m pip install --no-cache-dir --upgrade pip==26.3 setuptools==84.2.1
WORKDIR /app
COPY agent.py ledger.py quota.py telemetry.py ./
# Installation tools are build-only; do not ship pip or its embedded vendor SBOM.
RUN python -m pip check && python -m pip uninstall -y pip \
    && python -c "import importlib.util, importlib.metadata, pathlib, shutil, sysconfig; shutil.rmtree(pathlib.Path(sysconfig.get_path('stdlib')) / 'ensurepip'); assert importlib.util.find_spec('pip') is None; assert importlib.util.find_spec('ensurepip') is None; assert not (pathlib.Path(sysconfig.get_path('purelib')) / 'pip').exists(); assert importlib.metadata.version('setuptools') == '84.2.1'"
RUN python -c "import sqlite3, socket, subprocess, ipaddress, ssl"
ENV PYTHONUNBUFFERED=1
CMD ["python", "agent.py"]
