# Revisión técnica original — 0.7.0-beta.2

Informe histórico previo a R1. Para el estado actual ver [REVISION-072-R1.md](REVISION-072-R1.md).

Base: ZIP de 0.7.0-beta.1 cuyo SHA-256 fue verificado; parche de estadísticas aplicado mediante `git apply --check` y `git apply`. Se conserva el motor de cuotas, ledger, dependencias y el flujo paralelo de publicación. Se modifica el agente solo en la configuración de red/diagnóstico para Pi-hole, y el panel en DNS, portal, personalización y refresco de estadísticas. Migraciones aditivas: `peers.dns_mode` por defecto `custom` para datos históricos, `portal_keys.encrypted` nullable. No se regeneran claves de WireGuard o del portal automáticamente en peers existentes.

## Validación realizada localmente

- `python -m pytest -q tests`: 108 pruebas pasaron (100 previas, dos del parche Estadísticas, seis nuevas de beta.2).
- `bash -n` en todos los shell scripts, `node --check` en todos los JavaScript del panel y lectura sintáctica YAML con PyYAML para workflows y Compose.
- Pruebas de endpoints con cliente de prueba FastAPI, DNS por modo, rutas /32 solo cuando necesarias, exportación con clave cifrada y QR cuyo payload coincide con el archivo, revocación, hash histórico, personalización y prevención de inyección por comentarios, reglas iptables simuladas, detección de solapamientos y rechazo estricto del addon.
- Imagen oficial Pi-hole 2026.11.0 fijada por digest OCI según la ficha pública del paquete. No se ha descargado ni escaneado en este entorno.
- Informes reales anteriores `trivy-agent(5).zip` y `trivy-panel(5).zip`, evaluados con la política intacta a 27/11/2026: para beta.1 0 bloqueos / 53 excepciones temporales por imagen; para beta.2 53 bloqueos / 0 excepciones por imagen. No son informes de imágenes nuevas.

## Bloqueos y límites

No hay Docker operativo en el entorno de desarrollo. No se ejecutó Compose, WireGuard, Pi-hole, Trivy, pip-audit ni GitHub Actions para esta beta. Se requiere validar el complemento en un clon con Docker Engine >=28 y Compose >=2.33.1, ejecutar pruebas reales de tráfico y comprobar exposición exterior. No se ha validado físicamente ARM64 o Ubuntu 26.04. La auditoría separada del complemento requiere ambos manifiestos sin excepciones. El núcleo conserva sus tres imágenes y política existente; beta.2 no está autorizada en el JSON histórico. No publicar ni crear tag hasta resolver los hallazgos o recibir autorización expresa y limitada para el riesgo previamente evaluado. La fecha de expiración original no cambia.

Decisiones: administración por SSH y loopback (no subdominio automático), red privada dedicada y DNAT desde IP de túnel, upstream configurable, privacidad de logs en Pi-hole; selección DNS no es una ACL para obligar al cliente a usarlo. Pi-hole puede agrupar clientes bajo IP del agente por NAT. Las copias de Pi-hole son independientes mediante Teleporter; falta integración automática en el backup cifrado del núcleo e historial de consultas. No hay actualización automática de la imagen Pi-hole. Para los tokens anteriores solo existía hash, de modo que se conservan pero no se pueden incluir sin rotarlos explícitamente. Algunos importadores QR eliminan comentarios. El panel muestra un enlace local y permite copiar credenciales; no se amplían ACL del portal.
