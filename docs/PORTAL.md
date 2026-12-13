# Portal de usuarios

El portal es independiente de WireGuard y de la administración. Cada usuario consulta únicamente sus propios datos y no puede modificar el servicio.

1. Desde Peers → Portal, habilita el acceso o comprueba el acceso ya generado.
2. Entrega la clave independiente y la URL HTTPS del portal por un canal seguro. Si la clave no está disponible, genera otra desde el panel.
3. El usuario abre la URL `/portal`, introduce su clave y consulta estado, cuotas, consumo e historial. Si utiliza una CA privada, verifica e importa la raíz según [HTTPS](HTTPS.md).
4. Desde el panel puedes regenerar o revocar la clave. Ambas operaciones invalidan sesiones previas. Eliminar el peer también revoca el acceso.

La actividad WireGuard se basa en handshakes observados, no duración exacta de sesiones. Un peer suspendido puede conservar acceso de lectura hasta que se revoque. No entregues contraseñas administrativas, PSK ni claves privadas WireGuard para entrar al portal. Mantén la separación de rutas del portal y administración si utilizas proxy externo.

## Restricción de acceso y rotación

En los cuatro modos de Caddy integrado, `PANEL_PORTAL_ALLOWED_CIDRS` controla `/portal` y todas sus subrutas de forma exclusiva, incluso si la IP está en `PANEL_ALLOWED_CIDRS`. El valor predeterminado permite Internet (IPv4 e IPv6), sin omitir la clave individual. En Ajustes → Acceso al portal de clientes puedes seleccionar Público o Restringido por CIDR y guardar con tu contraseña administrativa. El cambio es inmediato y afecta a todas las rutas del portal, incluso sesiones existentes. No altera el acceso administrativo. Las restricciones de `PANEL_PORTAL_ALLOWED_CIDRS` en `.env` son un límite adicional de Caddy; el panel no puede ampliarlas. Si habías fijado loopback expresamente, puedes cambiarlo a `0.0.0.0/0 ::/0` y recrear Caddy (`docker compose up -d --no-build --pull never --force-recreate caddy`). El modo restringido exige una IP de cliente verificada por el proxy; un proxy externo debe estar configurado según AUTENTICACION.md. Para restringir a la red VPN se puede introducir su CIDR solo si existe una ruta privada autorizada que preserve el origen; el aislamiento de beta.10 no crea esa ruta automáticamente. No se abre acceso al host ni a Pi-hole. No uses rangos Docker amplios para confiar en la IP de un cliente. Los recursos estáticos compartidos y `/delivery` conservan acceso por cualquiera de las dos listas; el enlace de entrega sigue siendo de un solo uso. Si usas proxy externo, aplica una regla equivalente antes de la regla general de administración y sigue AUTENTICACION.md.

Al regenerar las claves WireGuard, se revocan las sesiones y el token anterior del portal y se genera otro si el portal estaba habilitado. Se conservan ID, IP, vencimiento, perfiles de cuota y estadísticas por identidad; se reemplaza la clave pública en la autorización Pi-hole cuando existía. Un portal revocado no se reactiva por rotación. La nueva clave del portal se puede copiar desde la pantalla de configuración del peer. El archivo .conf y el QR ya no incluyen la clave del portal por defecto. La opción explícita en Ajustes → Personalización de archivos WireGuard permite incluirla; los ajustes anteriores expresamente guardados se conservan.

La revocación WireGuard requiere sincronización efectiva con el agente. Si el panel muestra aplicación pendiente, no entregues la nueva configuración hasta verificar el estado. Restaurar un respaldo anterior puede recuperar claves revocadas.
