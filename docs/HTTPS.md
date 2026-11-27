# HTTPS y Docker compartido / Shared Docker hosts

Beta de laboratorio. Tomar snapshot antes de instalar y verificar que los servicios existentes siguen disponibles. No se modifica RouterOS, ni se reasignan puertos, ni se altera el firewall del host. La publicación de puertos Docker sí crea sus reglas habituales; revisar firewall del proveedor y reglas Docker. Un servidor por instalación. Confirmar rutas de las redes remotas no visibles en el host.

| Modo | Puerto host TCP | TLS | Requisitos |
|---|---|---|---|
| caddy | 80 y 443 | ACME público automático | DNS correcto y puertos accesibles |
| local | 8443 u otro >=1024 | CA privada Caddy (`tls internal`) | Compose >=2.24.4, confianza explícita del cliente |
| custom | 8443 u otro >=1024 | PEM propio | Compose >=2.24.4, cadena y clave coincidentes |
| external | 127.0.0.1:18080 u otro | proxy existente | HTTPS externo, Host correcto |

## Instalación en host compartido

Ejecutar desde un kit verificado `sudo bash install.sh`. Los puertos ocupados no se liberan ni se detienen los contenedores que los utilizan. El instalador recomienda `local` si detecta sockets 80/443 ocupados; el chequeo posterior inspecciona además los puertos publicados por Docker, las redes y las rutas. Si hay conflicto aborta; elegir un puerto/red libre y repetir antes de desplegar. El resultado no cubre rutas remotas ni una carrera entre comprobación y publicación. El administrador confirma `INSTALL` tras revisar los parámetros. Docker Compose v2 existente se conserva. Si falta solo Compose, se intenta instalar `docker-compose-v2` (docker.io) o `docker-compose-plugin` (docker-ce) previa autorización y simulación estricta. Si requiere otras modificaciones, se detiene; resolver manualmente. Si falta Docker por completo, la instalación del motor sigue siendo explícita.

Ejemplo de laboratorio: dominio administrativo propio, endpoint WireGuard propio, UDP 51820, red RFC1918 no solapada, idioma es, modo `local`, HTTPS 8443, lista de IPs administrativas autorizadas (opcional). TCP 80/443 queda intacto; no se necesita un proxy adicional. DNS A del dominio debe apuntar al host accesible. No usar nombres ni IPs del ejemplo como configuración fija.

## CA local

Caddy genera una CA de la instalación y renueva los certificados de servidor automáticamente. El certificado público raíz se exporta automáticamente al instalar o manualmente:

```bash
cd /opt/networld-vpn
sudo bash scripts/export-ca.sh
sudo openssl x509 -in tls-trust/root.crt -noout -subject -fingerprint -sha256
sudo bash scripts/verify.sh
```

Copiar únicamente `tls-trust/root.crt` mediante un canal administrativo autorizado; verificar la huella SHA-256 por un canal independiente antes de confiar en la CA. Importar el certificado público raíz en el almacén de confianza de la máquina o navegador de administración conforme a sus políticas. No desactivar la verificación TLS, no aceptar a ciegas avisos del navegador y nunca exportar la clave privada de la CA. Acceder a `https://DOMINIO:8443` (usar el dominio/puerto elegidos). Verificar HTTP 200 y el certificado antes de escribir credenciales. `curl --cacert tls-trust/root.crt` comprueba la cadena sin cambiar la confianza global del host. El panel lee solo la raíz pública, no el volumen privado de Caddy.

## Certificado propio

Elegir `custom`, introducir puerto, rutas absolutas a fullchain PEM y clave PEM sin passphrase, y opcionalmente raíz privada PEM. El instalador comprueba nombre, vencimiento y clave coincidente, copia la clave con permisos 0600 y monta solo en Caddy. Verificar la cadena completa desde el cliente. El propietario gestiona la renovación; sustituir los PEM en `/opt/networld-vpn/tls-private/` con permisos originales y tras un respaldo, validar Caddy y reiniciar solo ese servicio en una ventana de mantenimiento. La modalidad DNS-01 automatizada con plugins de proveedores queda pendiente; un certificado DNS-01 emitido externamente puede utilizarse como PEM propio.

## Acceso administrativo

La lista opcional de IP/CIDR del instalador se aplica a solicitudes del Caddy integrado; vacía permite todas las IPs. En Docker o detrás de NAT puede observarse una IP distinta de la original; validar desde una IP permitida y otra no permitida, antes de depender de la regla. No es un filtro de peers ni reemplaza 2FA, firewall ni proxy. En modo externo el proxy gestiona esa restricción. En modos alternativos no se impone HSTS al dominio (HSTS también afecta otros puertos del mismo nombre). Usar un nombre administrativo exclusivo.

## Actualización, recuperación y retirada

Seguir ACTUALIZACION.md. El actualizador mantiene `.env`, los volúmenes Caddy y los directorios `tls-private`/`tls-trust` si existen. En la ruta 0.6.0-beta.2 → beta.3 no cambia automáticamente el modo HTTPS. No hay migrador de modo en caliente todavía. El respaldo normal solo contiene panel y agente; guardar aparte un snapshot cifrado de los volúmenes Caddy y los PEM privados para preservar la CA/certificados en caso de desastre. No compartir esas copias. `docker compose down` desde `/opt/networld-vpn` conserva los volúmenes y no detiene otros stacks. Consultar INSTALACION.md para retirada y rollback. Si retiras definitivamente la CA local, elimina su confianza de los equipos donde la instalaste.
