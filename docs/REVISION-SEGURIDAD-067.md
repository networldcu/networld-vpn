# Revisión previa a publicación — 0.6.0-beta.7

No publicar hasta pasar los workflows. Esta revisión conserva VERSION porque se supone que el tag aún no existe. Verificarlo; no reutilizar un tag publicado.

## Resultados originales

pip-audit: python-multipart 0.0.20 (12), cryptography 45.0.7 (13), Pillow 11.3.0 (76), starlette 0.46.2 (14); total 115. Trivy: Debian 12.15, 100 HIGH y 2 CRITICAL por imagen; Python del panel, 46 HIGH y 5 CRITICAL; Python del agente sin hallazgos HIGH/CRITICAL. No sumar estos totales como CVE únicos. Cuatro hallazgos Debian tienen parche indicado (PAM); los demás no lo indican. No se han agregado exclusiones.

## Cambios candidatos

- FastAPI 0.136.3 (su metadata admite Starlette >=0.46.0), Starlette 1.3.1, Python Multipart 0.0.31, Cryptography 50.0.0, Pillow 13.0.0. Los cuatro últimos cubren los máximos de versiones corregidas indicadas por pip-audit, no garantizan ausencia de nuevos hallazgos.
- Python 3.12 slim Trixie en ambos Dockerfiles, apt-get upgrade antes de instalar dependencias, build con pull y sin caché para la auditoría. Debian confirma correcciones en Trixie de CVE-2025-7458 y CVE-2023-45853; en Bookworm, el segundo está marcado como ignorado por no compilar MiniZip desde zlib.
- Auditoría reutilizable obligatoria en el workflow de release. pip-audit y Trivy conservan exit-code 1; no ignorar vulnerabilidades sin parche. Se escanean las imágenes nativas construidas por la auditoría; no los digests finales AMD64/ARM64, pendiente de mejorar. No se escanea Caddy en este workflow.

Fuentes: los tres informes del usuario; https://raw.githubusercontent.com/fastapi/fastapi/0.136.3/pyproject.toml ; https://security-tracker.debian.org/tracker/CVE-2025-7458 ; https://security-tracker.debian.org/tracker/CVE-2023-45853 ; https://hub.docker.com/_/python .

## Validación

Ejecutar Tests y Security audit (report) en el mismo commit. Si falla la instalación de dependencias, pruebas funcionales, pip-audit o Trivy, no etiquetar. Revisar nuevos JSON y resolver los hallazgos. No se han instalado las versiones nuevas ni ejecutado Docker/escáneres en el entorno local. Repetir especialmente pruebas de QR, login, TOTP, cifrado, portal y cookies con las nuevas dependencias. Probar instalación, actualización, restauración y rollback en clones. No modificar datos de instalaciones activas para esta revisión.
