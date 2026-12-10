# Actualización y rollback

Consulta la versión de destino y su compatibilidad en [Releases](https://github.com/networldcu/networld-vpn/releases) y `upgrade-compatibility.json` del ZIP oficial. No uses `install.sh` para actualizar. La versión 0.7.0-beta.8 admite los orígenes declarados en el [manifiesto de compatibilidad](../upgrade-compatibility.json); no todos los saltos han sido probados en cada plataforma.

## Actualizar a 0.7.0-beta.8

Desde SSH directo, verifica snapshot y respaldo cifrado. Conserva el kit anterior, los certificados y configuración. Desactiva temporalmente el control Pi-hole si está habilitado (`bash /opt/networld-vpn/scripts/pihole.sh control-disable`) y pausa solo los temporizadores NETWORLD que utilizas. Conserva sus ajustes. Si habías habilitado DNS-01 manual en una versión compatible, termina cualquier solicitud y desactiva su control con `bash /opt/networld-vpn/scripts/certificates.sh disable`.

```bash
curl -fL https://github.com/networldcu/networld-vpn/releases/download/v0.7.0-beta.8/networld-vpn-0.7.0-beta.8.bootstrap.sh -o networld-vpn-upgrade.sh &&
sudo bash networld-vpn-upgrade.sh 0.7.0-beta.8 upgrade
```

Confirma `PROCEED` y `UPGRADE` cuando se soliciten. Hay una interrupción temporal. Guarda la ruta de respaldo que imprime el actualizador. Si falla, no repitas a ciegas ni borres volúmenes.

## Revisiones de una misma versión (laboratorio)

La revisión R2 admite R1 de 0.7.0-beta.8 mediante `bash upgrade.sh --revision` desde el ZIP de distribución de R2, que debe incluir su propio manifiesto auditado. No uses el manifiesto de R1. Sigue las mismas precauciones y verificaciones del apartado anterior. Antes del cambio termina cualquier solicitud ACME y deshabilita su socket; tras verificar, vuelve a habilitarlo si estaba activo. El certificado instalado no se elimina al desactivar el controlador. No se fuerza una nueva emisión.

## Verificar

```bash
sudo -i
cd /opt/networld-vpn
cat VERSION REVISION
docker compose ps
bash scripts/verify.sh --strict
bash scripts/maintenance.sh check
```

Si usas Pi-hole, comprueba `bash scripts/pihole.sh status`, DNS y HTTPS privado. Reactiva el control de contraseña (`bash scripts/pihole.sh control-enable`, confirmar `CONTROL`) y solo los temporizadores que estaban activos. Verifica peers, cuotas, portal y acceso real. Para habilitar DNS-01 manual después de verificar una actualización desde beta.7 en modo `local`, usa `bash scripts/certificates.sh enable` y el panel Servidor VPN (o `bash scripts/certificates.sh issue`). No se requiere reinstalación. Si ya estaba habilitado, vuelve a ejecutar `enable` después de actualizar.

## Rollback

Usa el respaldo exacto creado por la actualización. Guarda antes los datos actuales: los cambios posteriores a la copia no quedarán activos. Desactiva control Pi-hole si está habilitado, el control DNS-01 manual (`bash /opt/networld-vpn/scripts/certificates.sh disable`, si está habilitado), y pausa temporizadores del proyecto. Si se revierte a beta.7, se restaura su modo HTTPS anterior y no se reactiva el controlador nuevo. Desde SSH directo y como root, ejecuta:

```bash
cd /opt/networld-vpn
bash scripts/rollback.sh /ruta/real/del/respaldo-de-actualizacion
```

Sustituye la ruta por la impresa por el actualizador; confirma `ROLLBACK`. No fuerces la reversión si la protección contra un digest vulnerable la rechaza. Si la actualización dejó el directorio activo inaccesible, conserva el respaldo y consulta el mensaje de recuperación; `scripts/recover-upgrade.sh` exige la ruta real del respaldo y una revisión del estado. Recurre al snapshot verificado si no puedes recuperar de forma segura. Tras revertir, comprueba servicios, DNS, certificados y credenciales revocadas.
