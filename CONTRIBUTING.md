# Contribuir / Contributing

Trabaja con un clon limpio, una rama de desarrollo y datos ficticios. No publiques configuraciones, claves, credenciales, IP de clientes, respaldos ni logs sin anonimizar. Reporta problemas de seguridad por el canal privado descrito en SECURITY.md, no mediante Issues públicas.

Run `python -m pytest -q tests` after installing `panel/requirements.txt`, pytest and httpx in an isolated virtual environment. Check Bash scripts with `bash -n`. CI also validates Compose and Caddy and audits dependencies. Changes to quota accounting, data migrations and authentication require regression tests. Prefer additive schema changes and test rollback in a disposable clone. Document version compatibility and known limitations, and keep ES/EN UI strings paired.

Submit a pull request with reproduction, tests performed and risks. Never move existing release tags, weaken the security gate, or add undocumented exceptions to get a green check. Releases are authorized by maintainers only. Contributions are licensed under GPL-3.0-only.
