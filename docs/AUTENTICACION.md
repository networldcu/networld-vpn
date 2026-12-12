# Límites de autenticación y proxies (beta.11)

El login administrativo admite 10 comprobaciones por IP IPv4 (o prefijo IPv6 /64) cada 300 segundos. La segunda fase TOTP tiene sus propios límites: 10 por origen y 5 por desafío en 300 segundos. Las operaciones sensibles de una sesión administrativa activa comparten un máximo de 5 **fallos** por sesión en 300 segundos (una operación fallida cuenta una vez, aunque requiera contraseña y TOTP). Las operaciones correctas no consumen ese presupuesto. El portal permite 60 comprobaciones por origen cada 60 segundos. Los intentos rechazados no alargan el plazo. Los límites se guardan en SQLite y sobreviven a un reinicio.

Las barreras globales independientes son de 300 comprobaciones/minuto para login, 300 para TOTP y 1200 para portal; no bloquean reautenticaciones. Son límites de sobrecarga, no garantías frente a DDoS distribuido; un ataque desde muchas IP puede agotar temporalmente estos presupuestos. Una IP compartida por NAT también comparte su límite. El servicio sigue usando Argon2, TOTP, sesiones revocables y CSRF.

## Caddy integrado

En los cuatro modos Caddy escribe `X-NWV-Client-IP` con la dirección de la conexión inmediata (sobrescribe el valor que envía el cliente). El panel solo acepta ese campo si el socket HTTP llega de la IP del servicio `caddy` resuelta por el DNS interno de Docker. No se habilita la confianza automática de Uvicorn ni se aceptan cadenas `X-Forwarded-For`. No conectes contenedores no confiables a la red web de NETWORLD. Si la resolución de Caddy falla, se limita por IP de socket (varios clientes pueden compartir límite); comprueba la red Docker. Si hay otro proxy o CDN delante de Caddy, la dirección será la de ese proxy, no la del cliente final.

## Proxy externo

El backend debe seguir publicado solo en loopback. Configura el proxy para sobrescribir `X-NWV-Client-IP` con la IP verificada de su cliente (en Nginx directamente expuesto: `proxy_set_header X-NWV-Client-IP $remote_addr;`). No copies el valor de una cabecera enviada por el cliente. Obtén la IP **inmediata** que observa el contenedor panel para ese proxy (puede ser el gateway Docker debido al NAT); configura únicamente esa IP exacta en `.env`, por ejemplo `NWV_EXTERNAL_PROXY_IPS=172.18.0.1` **solo si corresponde a tu instalación**. Se admiten varias IP exactas separadas por espacios, no CIDR. Recrea `panel` con `docker compose up -d --no-deps --force-recreate panel`. No configures un gateway compartido con clientes no confiables: cualquier origen que llegue por esa IP se considerará proxy autorizado. Sin configuración explícita se ignoran todas las cabeceras, y los clientes del proxy comparten un límite. Verifica con dos orígenes independientes y un intento de suplantación antes de exponer el panel.

## Recuperación SSH

Desde SSH administrativo directo, no a través de la VPN:

```bash
cd /opt/networld-vpn
docker compose exec panel python app.py clear-auth-limits
```

Confirma `CLEAR-AUTH-LIMITS`. No modifica contraseñas, TOTP, sesiones ni datos de peers. El evento se registra en auditoría. No borra los límites del portal. Si hay un ataque activo restringe el acceso al panel en el proxy/firewall antes de limpiar; no desactives 2FA. Los rangos de acceso en Caddy conservan el comportamiento existente; no se han rediseñado los permisos de rutas del portal en esta versión.
