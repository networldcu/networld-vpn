# Arquitectura

NETWORLD VPN ejecuta un agente WireGuard, un panel administrativo, Caddy opcional y Pi-hole opcional mediante Docker Compose. El agente administra WireGuard y registra estadísticas y cuotas. El panel se comunica por un socket Unix y no monta el socket Docker. Los datos se conservan en volúmenes del proyecto. El acceso web requiere HTTPS; el complemento Pi-hole mantiene administración privada mediante peers autorizados. Consulta [HTTPS](HTTPS.md), [Pi-hole](PIHOLE.md) y [Respaldos](RESPALDOS.md).
