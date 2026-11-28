# Pi-hole opcional — NETWORLD VPN 0.7.0-beta.2

Estado: implementación fuente de laboratorio; falta prueba Docker real, auditoría y publicación. No instalar en producción. El núcleo VPN no depende del complemento. Imagen derivada `ghcr.io/networldcu/networld-vpn-pihole`, construida desde la oficial Pi-hole Docker 2026.11.0 fijada en `security/pihole-image.txt` y `pihole/Dockerfile`; requiere libxml2 >= 2.13.9-r5 desde Alpine 3.24. La imagen de ejecución se obtiene exclusivamente de `release-images.json` del release correspondiente y se guarda por digest en `.env` (https://github.com/pi-hole/docker-pi-hole/pkgs/container/pihole). Documentación: https://docs.pi-hole.net/docker/configuration/ y https://docs.pi-hole.net/ftldns/configfile/.

## Instalar / activar

1. Validar NETWORLD VPN beta.2 sin Pi-hole en un clon o laboratorio. Tener respaldo cifrado y acceso de consola independiente de la VPN. Docker Engine >=28 y Compose >=2.33.1 son requisitos adicionales SOLO para Pi-hole; no actualizamos automáticamente Docker. No alterar RouterOS, NAT ni firewall del host. Instalar Trivy desde https://trivy.dev/latest/getting-started/installation/ de manera independiente, verificar su procedencia.
2. En GitHub Actions, el flujo manual `Pi-hole optional addon audit` construye y escanea ambas arquitecturas sin excepciones, y genera dos informes y dos SBOM. No publica imágenes. El flujo principal repite construcción y auditoría por digest de Pi-hole y bloquea la publicación si falla; el núcleo ya instalado funciona sin el complemento. Para habilitarlo se requiere un release público que contenga el cuarto digest auditado; el kit fuente no permite habilitar Pi-hole. El instalador vuelve a escanear ambos manifiestos con Trivy local; conservar informes root-only. Si falla un análisis o hay un HIGH/CRITICAL bloqueante, no activar.
3. En el servidor:

```bash
cd /opt/networld-vpn
bash scripts/pihole.sh enable
```

Elegir subred privada /24 a /29 que no se solape con VPN, rutas del host o redes Docker. `172.31.254.0/29` es solo ejemplo. Confirmar que tampoco coincide con redes privadas remotas (no detectables localmente). Seleccionar un puerto TCP local libre, por defecto 18081. Seleccionar IPv4 upstream; por defecto 1.1.1.1 y 1.0.0.1. La contraseña se genera aleatoriamente y se muestra una vez en consola root. Guardarla en un gestor de contraseñas. Permitir una interrupción breve de la VPN. No ejecutar la activación desde una sesión que depende de esta VPN. El script guarda `.env` anterior, verifica rutas y puerto, audita, despliega y comprueba DNS TCP/UDP. Si falla, intenta restaurar el entorno anterior conservando el volumen y el respaldo. Comprobar el estado antes de reintentar.

En instalación nueva, el asistente pregunta al final; por defecto no lo instala. Los requisitos y auditorías son iguales. No se publica puerto 53 ni 80/443 en interfaces públicas. El puerto de administración está vinculado a 127.0.0.1. No habilitar direct-routing de Docker ni cambiar a modo host para este servicio.

## Administración

Desde un equipo autorizado, con una cuenta SSH válida y conexión independiente de la VPN:

```bash
ssh -N -L 18081:127.0.0.1:18081 usuario@servidor
```

Abrir `http://127.0.0.1:18081/admin/` en ese equipo. Sustituir los dos puertos si se eligió otro; mantener acceso SSH autenticado. El panel tiene Administración → Pi-hole, muestra selección por peer y estado de resolución desde el agente, no prueba desde el cliente. El enlace local funciona cuando el túnel SSH está abierto. Gestionar listas, dominios, privacidad y Teleporter desde Pi-hole. DNS upstream, escucha, contraseña y desactivación DHCP/NTP son variables del despliegue; las opciones fijadas por entorno no pueden modificarse por la interfaz. Para cambiar una de ellas, revisar .env root-only y recrear solo Pi-hole en ventana de mantenimiento. No pegar .env en chats ni reportes.

## Peers y DNS

- Predeterminado: usa `VPN_DNS` de la configuración del panel al exportar. Personalizado: conserva el campo IPv4 individual. Pi-hole: usa la primera IP utilizable de la red VPN; el agente redirige TCP/UDP 53 en esa dirección a la IP privada de Pi-hole. Si el túnel es dividido, se añade /32 al archivo exportado únicamente cuando ninguna ruta ya cubre el DNS; no se modifica el resto de rutas almacenadas. No se añade un DNS alternativo silencioso. Los archivos y QR descargados anteriormente no cambian automáticamente: reimportar en el cliente. Los peers existentes se migran como personalizados, sin modificar su DNS.
- La selección no fuerza el uso de Pi-hole: el cliente puede usar su propio DNS, IPv6 o DoH. No se gestiona IPv6. Por NAT, las consultas pueden figurar bajo la IP del agente y no se ofrece atribución individual. El complemento no intercepta consultas a DNS ajenos; bloquea otros accesos del peer a la red DNS dedicada, incluida la web de Pi-hole. No publicar la administración en Internet.
- Portal: nuevas claves aleatorias automáticas, hash para autenticar y copia cifrada para recuperar desde configuración del peer. Los tokens históricos solo tienen hash: siguen vigentes, pero rotar manualmente si se desea incluirlos en los archivos. Rotación/revocación invalida sesiones sin cambiar WireGuard. El acceso externo al portal sigue sujeto a las ACL del proxy y a HTTPS. En Configuración → Archivos WireGuard, personalizar comentarios y controlar inclusión en QR. Ambos son confidenciales. Algunos clientes descartan comentarios; entregar datos de acceso de forma separada si hace falta.

## Verificar (laboratorio)

```bash
cd /opt/networld-vpn
bash scripts/pihole.sh status
bash scripts/verify.sh
bash scripts/maintenance.sh check
```

Esperar UDP y TCP `True` y core sano. Verificar desde un peer autorizado que usa Pi-hole: resolución normal TCP y UDP hacia la IP DNS del túnel, bloqueo de un dominio de prueba añadido a una lista, túnel dividido, acceso normal a Internet; y desde un peer con DNS normal, comportamiento sin cambios. Confirmar que no se accede a web de Pi-hole ni otros puertos desde el túnel. Desde una red externa autorizada, comprobar que 53 TCP/UDP y el puerto de administración no están disponibles en la IP pública, y que RouterOS y HTTPS original siguen funcionando. Comprobar cuotas, revocación y reimportación del QR. No asumir que el estado del agente prueba la ruta completa. Detener Pi-hole brevemente en laboratorio: solo los peers que dependen de él deben perder resolución; restaurar inmediatamente. Validar AMD64 y ARM64 reales por separado.

## Respaldos, restauración y desactivación

El volumen persistente `networld-vpn_pihole-data` es independiente del respaldo del núcleo. Esta beta **no integra** el historial DNS ni la base de Pi-hole en los archivos de respaldo del núcleo; usar Teleporter de Pi-hole (Settings → Teleporter) para exportar configuración/listas y restaurarlas mediante la interfaz. Cifrar y guardar fuera del servidor junto con respaldo del núcleo. Revisar la configuración de privacidad y no exportar historial de consultas sin necesidad. Para respaldo frío íntegro del volumen, utilizar una instantánea de almacenamiento administrada por el operador con Pi-hole detenido; conservar también `.env` cifrado y el digest. No restaurar archivos de origen desconocido. La actualización y el rollback del núcleo requieren desactivar primero el complemento y reimportar todos los clientes afectados.

Para desactivar: cambiar **todos** los peers Pi-hole a predeterminado o personalizado, incluidos deshabilitados; reimportar en sus dispositivos y comprobar DNS; exportar Teleporter; luego:

```bash
cd /opt/networld-vpn
bash scripts/pihole.sh disable
```

El script rechaza desactivación si queda algún peer seleccionado y conserva el volumen. No borra Docker, no toca los servicios del host. Antes de desinstalar el núcleo, seguir la guía INSTALACION.md y este procedimiento. La eliminación permanente del volumen es manual y solo tras comprobar copia recuperable. Al reactivar se vuelve a auditar la imagen y se genera una nueva contraseña administrativa. La actualización del addon a otro digest requiere revisión del código y auditoría nueva; no hay actualización automática de Pi-hole en esta beta.

## English quick guide

Install the core first. For the addon, require Docker Engine >=28, Compose >=2.33.1 and official Trivy. Run `bash scripts/pihole.sh enable` in `/opt/networld-vpn` from independent console access; choose a non-overlapping private subnet and a free localhost admin port. Both architecture audits must pass. Select Pi-hole, default or custom DNS in the peer editor; reimport client configurations after changing DNS. Split-tunnel exports add the required gateway /32 only if necessary. Access Pi-hole administration through authenticated SSH port forwarding to the local admin port; no public DNS or web port. Check `bash scripts/pihole.sh status`, then test TCP/UDP DNS and blocking from actual clients, plus public exposure and existing services. NAT can aggregate query identities. Back up settings with Teleporter separately from core backups; full DNS history is not included. Before `bash scripts/pihole.sh disable`, switch every affected peer off Pi-hole, reimport clients and export Teleporter. Data volume is retained. Disable addon before core upgrade or rollback. A published release manifest containing the audited Pi-hole digest is required; no upstream or mutable-tag fallback. No live Docker verification has been performed in the development environment.
