# Protección IPv6 en clientes

NETWORLD VPN ofrece salida IPv4, no salida IPv6 nativa. Para peers de túnel completo con `0.0.0.0/0`, la exportación añade `::/0` por defecto a AllowedIPs para dirigir el tráfico IPv6 al túnel en clientes compatibles y evitar que use la ruta IPv6 ordinaria. El servidor solo autoriza direcciones de origen IPv4 asignadas por peer; no amplía el firewall ni las ACL a IPv6.

Los peers existentes reciben la opción activada al migrar la base de datos; deben volver a descargar/reimportar el archivo o QR. Los túneles divididos conservan las rutas IPv4 elegidas y no pretenden proteger tráfico IPv6. La opción explícita «Permitir IPv6 fuera de la VPN» desactiva la captura incluso en túnel completo.

No es un kill switch universal: algunos clientes pueden no instalar la ruta, excluir aplicaciones o perder el túnel. Verifica con conectividad IPv6 real antes y después de conectar WireGuard en Windows, Linux y Android. El túnel completo debe conservar IPv4 público y no mostrar la IPv6 pública previa mientras está activo. Si el cliente ignora la ruta, usa su kill switch o desactiva IPv6 hasta validar la configuración. No promete protección al desconectar.
