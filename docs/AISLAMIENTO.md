# Aislamiento IPv4 de peers

La política del agente permite Internet público únicamente; una ACL solo restringe el tráfico, incluso si contiene `0.0.0.0/0` o un CIDR privado. No hay modo LAN en esta versión. Se bloquean redes privadas RFC1918, CGNAT, loopback, link-local (incluido el destino habitual de metadatos cloud), rangos especiales, Azure 168.63.129.16, la puerta de enlace del agente, su red de egreso y las direcciones IPv4 del host, redes Docker y resultados A del dominio del panel/endpoint conocidos al instalar/actualizar. No se modifica el firewall del host. El DNS y HTTPS privado de Pi-hole usan las excepciones previas por destino/interfaz/puerto/conntrack y permiso de peer. Las cuotas y la separación entre peers siguen aplicándose.

**Límites:** el inventario es una fotografía del momento del despliegue. Si se asignan nuevas IP públicas, aliases NAT, rutas o redes Docker después, actualiza el inventario antes de entregar acceso. Un NAT externo que publique una IP desconocida para el host puede eludir el bloqueo de esa IP; configura también restricciones de acceso en el firewall del proveedor y evita exponer administración del host. No uses CIDR Docker amplios como única protección del panel. El firewall del servidor sigue siendo IPv4. Beta.12 añade ::/0 a las exportaciones de túnel completo por defecto; verifica el comportamiento del cliente según [Protección IPv6](IPV6.md).

## Actualizar el inventario desde SSH

Conserva un respaldo y una conexión SSH independiente. No hagas esto durante una instalación, cambio ACME o mantenimiento. El agente se recreará si cambia la configuración, por lo que puede haber un corte breve. Los peers y sus claves permanecen en sus volúmenes.

```bash
sudo -i
cd /opt/networld-vpn
(
set -euo pipefail
exec 9>/run/lock/networld-vpn-install.lock
flock -n 9
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8
! systemctl is-active --quiet networld-vpn-certificate.service
python3 scripts/host-network-guard.py .env 8>&- 9>&-
docker compose up -d --no-deps --no-build --wait agent 8>&- 9>&-
bash scripts/verify.sh --strict 8>&- 9>&-
)
```

Verifica navegación y DNS desde un peer de prueba y que no puede conectarse a servicios privados de prueba ni a la administración privada Pi-hole sin autorización. No consultes metadatos reales ni credenciales del proveedor como prueba. Usa un destino sintético y revisa contadores de DROP en el agente (`docker compose exec -T agent iptables -vnL FORWARD`).

Beta.13 muestra una alerta crítica en el dashboard cuando falla el ciclo de contabilidad. Se mantiene el comportamiento fail-closed; si tampoco se logra aplicar el bloqueo, se indica explícitamente que no pudo confirmarse. No sustituye el monitoreo externo: si el agente no responde, el panel solo puede indicar indisponibilidad. La alerta se limpia cuando vuelve a completarse el ciclo con éxito.
