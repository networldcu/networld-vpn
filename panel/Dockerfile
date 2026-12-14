FROM python:3.12-slim-trixie
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
RUN python -m pip install --no-cache-dir --upgrade pip==26.3 setuptools==84.2.1
WORKDIR /app
COPY panel/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && groupadd -g 10001 nwv && useradd -u 10001 -g 10001 -M nwv && install -d -m 0700 -o nwv -g nwv /data
COPY panel/app.py panel/model.py panel/monitor.py panel/account.py panel/rate_limit.py panel/notifications.py panel/releases.py panel/portal.py panel/portal_access.py panel/events.py panel/peer_listing.py ./
COPY VERSION REVISION ./
COPY panel/templates/ templates/
COPY panel/static/ static/
# Installation tools are build-only; do not ship pip or its embedded vendor SBOM.
RUN python -m pip check && python -m pip uninstall -y pip \
    && python -c "import importlib.util, importlib.metadata, pathlib, shutil, sysconfig; shutil.rmtree(pathlib.Path(sysconfig.get_path('stdlib')) / 'ensurepip'); assert importlib.util.find_spec('pip') is None; assert importlib.util.find_spec('ensurepip') is None; assert not (pathlib.Path(sysconfig.get_path('purelib')) / 'pip').exists(); assert importlib.metadata.version('setuptools') == '84.2.1'"
RUN python -c "import fastapi, starlette, uvicorn, jinja2, python_multipart, cryptography, argon2, qrcode, PIL, itsdangerous, sqlite3"
# Normalize application permissions regardless of source umask.
RUN chmod 0755 /app \
    && find /app -type d -exec chmod 0755 {} + \
    && find /app -type f -exec chmod 0644 {} +

USER 10001:10001
RUN python -c "import os,pathlib; paths=[pathlib.Path('/app'), *pathlib.Path('/app').rglob('*')]; assert all(os.access(p, os.R_OK) and not os.access(p, os.W_OK) and (not p.is_dir() or os.access(p, os.X_OK)) for p in paths)"
ENV PYTHONUNBUFFERED=1
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", "--no-access-log", "--no-proxy-headers"]
