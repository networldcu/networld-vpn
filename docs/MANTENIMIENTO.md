# Mantenimiento y diagnóstico

Desde SSH directo y como root:

```bash
cd /opt/networld-vpn
cat VERSION REVISION
docker compose ps
bash scripts/verify.sh --strict
bash scripts/maintenance.sh check
```

El diagnóstico comprueba identidad, red, HTTPS e integridad de los datos locales; no sustituye una prueba externa WireGuard. Si Pi-hole está instalado, ejecuta `bash scripts/pihole.sh status` y comprueba TCP/UDP y acceso privado desde un cliente autorizado. Si activaste control de contraseña, verifica `systemctl is-active networld-vpn-pihole-control.socket`.

Consulta errores locales con `docker compose logs --tail=80 panel agent`; no publiques logs sin anonimizar. No borres tablas SQLite ni claves, ni elimines volúmenes para resolver errores. Consulta [Respaldos](RESPALDOS.md) y [Actualización](ACTUALIZACION.md).

Para informar un problema, indica versión, revisión, sistema operativo y resultado de las comprobaciones, sin datos privados. Las vulnerabilidades deben reportarse por el canal de [seguridad](../SECURITY.md), no como incidencia pública.
