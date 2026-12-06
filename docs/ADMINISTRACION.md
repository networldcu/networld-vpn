# Administración de NETWORLD VPN

## Primer acceso

Entra en la URL HTTPS indicada por el instalador con el usuario `admin` y la contraseña configurada. Desde Mi cuenta puedes cambiar el usuario, correo y contraseña y activar TOTP. Guarda los códigos de recuperación por separado. Mantén el reloj del servidor sincronizado.

## Dispositivos WireGuard

En Peers, crea un dispositivo, elige DNS y configuración de red, descarga su archivo o QR e impórtalo en un cliente WireGuard. No compartas claves privadas ni QR. Puedes editar, suspender, eliminar y establecer vencimiento. Una nueva PSK exige importar la configuración actualizada. Comprueba la conexión desde fuera del servidor. Las rutas AllowedIPs y las ACL de servidor son independientes; no reemplazan el firewall.

## Cuotas y estadísticas

Configura subida, descarga o transferencia combinada y período de renovación. Cero significa ilimitado. Los perfiles vinculados se sincronizan con los peers; una política individual desvincula el perfil. El bloqueo se evalúa aproximadamente cada cinco segundos y puede exceder el límite; no es una garantía exacta por byte. Renovar o restablecer no elimina una suspensión administrativa ni un vencimiento. Los cambios de zona general no modifican la zona de cuotas existentes. Consulta las estadísticas y exportaciones para el consumo registrado; no representan facturación exacta.

## Portal personal

Desde Peers → Portal puedes habilitar, regenerar o revocar la clave de acceso independiente de cada dispositivo. Entrega la clave por canal seguro. El usuario consulta consumo, cuotas, estado, actividad y eventos desde la URL `/portal`; no puede modificar su peer. Regenerar/revocar invalida sesiones anteriores; eliminar el peer revoca su acceso. No uses claves WireGuard como credenciales del portal. [Guía del portal](PORTAL.md).

## Recuperar acceso

Solo desde consola autorizada del host y como root, para cambiar la contraseña administrativa:

```bash
cd /opt/networld-vpn
docker compose run --rm --no-deps panel python app.py create-admin
```

Si perdiste el segundo factor y los códigos de recuperación, el administrador del host puede ejecutar `docker compose run --rm --no-deps panel python app.py reset-2fa`, confirmar `RESET-2FA` y volver a activar TOTP. No compartas códigos, claves ni respaldos.
