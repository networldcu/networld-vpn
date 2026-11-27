# NETWORLD VPN 0.6.0-beta.2 → 0.6.0-beta.3

Beta para laboratorio. Solo se admite esta ruta de migración directa. Conserva usuario, correo, contraseña, TOTP, sesiones, peers, claves, estadísticas, cuotas, perfiles, SMTP, certificados y configuración existente. No cambia reglas de NAT ni firewall. No se promete continuidad de sesiones ante cualquier circunstancia; tener códigos de recuperación disponibles. Haz un snapshot y prueba en un clon. El ZIP entregado localmente es de fuentes: compila localmente. El ZIP generado en GitHub contiene `release-images.json` con los digests publicados y descarga las imágenes. No hay cambio de versión automático.

## 1. Preparar

```bash
cd /opt/networld-vpn
cat VERSION
docker compose ps
bash scripts/verify.sh
df -h /opt /root /var/lib/docker
timedatectl
```

Esperar `0.6.0-beta.2`. Conservar un snapshot, respaldos y códigos de recuperación 2FA. Registrar totales, claves públicas, perfiles y versión. No compartir secretos. Hay interrupción temporal durante la copia fría y recreación, pero la descarga o construcción se realiza antes de detener contenedores. No ejecutar `install.sh` sobre la instancia.

## 2. Actualizar desde el ZIP local (sin esperar GitHub)

Subir el ZIP y SHA-256 a `/root/` por un medio autorizado. Ejecutar como root:

```bash
cd /root
sha256sum -c networld-vpn-0.6.0-beta.3.zip.sha256
unzip networld-vpn-0.6.0-beta.3.zip
cd networld-vpn-0.6.0-beta.3
less upgrade.sh
```

Si el hash no coincide, detenerse. Salir de less con q. Ejecutar `bash upgrade.sh` y escribir `UPGRADE`. Se guardan etiquetas de las imágenes anteriores, código, .env y volúmenes de panel y agente. Se conservan los volúmenes Caddy y el directorio de exportación de respaldos. Guardar la ruta de respaldo que imprime. Si falla durante la preparación, no ejecutar a ciegas otra vez; verificar el estado y los directorios. Si falta `complete` o el directorio activo, usar snapshot o recuperación manual.

## 3. Alternativa: actualización desde GitHub

Solo después de publicar el release y hacer públicas las dos imágenes, siguiendo [GITHUB.md](GITHUB.md). Descargar el bootstrap de esa versión y revisar antes de ejecutar. Usar el bootstrap de esta nueva versión para evitar el visor obligatorio del bootstrap anterior.

```bash
cd /root
curl -fL --proto '=https' --proto-redir '=https' https://github.com/networldcu/networld-vpn/releases/download/v0.6.0-beta.3/networld-vpn-0.6.0-beta.3.bootstrap.sh -o nwv-bootstrap-06.sh
# Opcional: revisar nwv-bootstrap-06.sh antes de ejecutar
bash nwv-bootstrap-06.sh 0.6.0-beta.3 upgrade
```

Confirmar `PROCEED` directamente (sin visor obligatorio) tras verificar la procedencia del release y `UPGRADE` para iniciar. El bootstrap comprueba el SHA-256 del ZIP y su estructura. El manifiesto fija los digests de ambas imágenes. Si una descarga falla, el actualizador no detiene el stack. No usar credenciales de GitHub en servidores de usuarios. El SHA-256 publicado junto al ZIP no constituye firma independiente. Una vez instalada 0.6, para versiones futuras compatibles el panel muestra el comando `sudo bash /opt/networld-vpn/bootstrap.sh VERSION upgrade`; verificar las notas de la versión objetivo primero.

## 4. Verificar

```bash
cd /opt/networld-vpn
cat VERSION
docker compose ps
bash scripts/verify.sh
docker compose logs --tail=60 agent panel
```

Esperado: `0.6.0-beta.3`, panel y agente healthy, Agent socket OK: True, History OK: True, Quotas OK: True. Iniciar sesión con usuario/correo actual, contraseña y 2FA si activado. Revisar datos y Administración → Actualizaciones. Si se usó GHCR:

```bash
grep -E '^NWV_(AGENT|PANEL)_IMAGE=' .env
docker compose images
```

Deben aparecer referencias `ghcr.io/networldcu/...@sha256:...`. Si se usó el ZIP local no se esperan esas variables. Seleccionar Beta + estable o Solo estable, pulsar Buscar actualizaciones. Si el release todavía no es público, la consulta puede fallar; no equivale a estar actualizado. Las versiones más nuevas no implican compatibilidad de migración. La consulta se limita a los 100 releases más recientes; no descarga ni ejecuta imágenes desde web. Validar 2FA, estadísticas, cuotas y respaldos. La conectividad externa UDP sigue pendiente en el laboratorio.

## 5. Rollback a 0.6.0-beta.2

Usar la ruta real impresa por el actualizador, con marcador `complete` y etiquetas de imagen intactas. No limpiar imágenes ni respaldos mientras se valida. Si está activo el temporizador de respaldo, detenerlo:

```bash
cd /opt/networld-vpn
bash scripts/backup-schedule.sh disable
```

Después, reemplazar el ejemplo por la ruta efectiva:

```bash
bash /opt/networld-vpn/scripts/rollback.sh /root/networld-vpn-upgrade-YYYYMMDDTHHMMSSZ
```

Confirmar `ROLLBACK`. El script detiene el stack, conserva el estado nuevo en un directorio aparte, restaura ambos volúmenes, código e imágenes 0.6.0-beta.2 y vuelve a iniciar. Los cambios posteriores no quedan activos. Comprobar `cat /opt/networld-vpn/VERSION`, `docker compose ps` y `bash scripts/verify.sh`. Revisar posibles credenciales revocadas que se recuperen del backup; reactivar el temporizador si corresponde. El procedimiento de rollback en Docker real sigue pendiente de pruebas; conservar snapshot.

## 6. Operaciones adicionales

[Instalación y desinstalación](INSTALACION.md), [respaldos cifrados](RESPALDOS.md), [administración y recuperación de cuenta](ADMINISTRACION.md) (guía histórica 0.4, usar secciones 4–6 solamente), [cuotas](CUOTAS.md), [publicación](GITHUB.md). No eliminar volúmenes ni ejecutar `docker system prune` durante la validación.

## 7. Validaciones específicas de 0.6.0-beta.3

1. Abrir el dashboard y dejarlo visible; comprobar que la hora de última consulta cambia aproximadamente cada 5 segundos sin recargar la página ni perder la posición.
2. Generar tráfico autorizado de prueba y verificar que el consumo acumulado y las gráficas cambian. La consulta no implica que exista una muestra nueva; el historial sigue dependiendo del agente.
3. Pulsar Pausar, esperar más de 5 s y comprobar que no cambia la última consulta. Reanudar y verificar que vuelve a actualizarse. Ocultar y volver a mostrar la pestaña.
4. Verificar favicon en login y dashboard, ambos idiomas y móvil. En el VPS compartido, comprobar que RouterOS conserva su estado y el panel sigue utilizando HTTPS local en el puerto configurado.
5. En una VM desechable, probar el nuevo bootstrap: tras verificar el ZIP debe mostrar PROCEED directamente, sin abrir un visor. No iniciar una instalación sobre una instancia existente.
