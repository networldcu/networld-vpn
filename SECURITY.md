# Política de seguridad / Security policy

NETWORLD VPN 0.7.0-beta.6 es una versión beta. El lanzamiento incluye informes de auditoría por imagen y arquitectura y SBOM. Las auditorías automatizadas no son una auditoría independiente ni garantizan ausencia de vulnerabilidades.

La política de publicación conserva las excepciones temporales exactas declaradas en [security/beta-exceptions.json](security/beta-exceptions.json) para las versiones beta admitidas, con vencimiento excluyente el 11 de diciembre de 2026 UTC. No se aplican a Pi-hole, Caddy, hallazgos Python, CRITICAL ni versiones RC/estables. Consulta el informe de seguridad adjunto a cada [release](https://github.com/networldcu/networld-vpn/releases). No se amplía ni oculta la política mediante cambios de documentación.

Utiliza únicamente publicaciones oficiales y sus digests; no instales etiquetas candidatas. Mantén el host actualizado, limita la exposición de puertos, habilita TOTP, valida certificados y conserva respaldos cifrados. Las cuotas son aproximadas y no son una frontera de seguridad. Las copias pueden contener claves y credenciales revocadas.

Reporta vulnerabilidades de forma privada mediante el mecanismo de GitHub si está habilitado o a través del [contacto oficial de NETWORLD](https://networldcu.com). No publiques claves privadas, tokens, contraseñas, QR, direcciones de clientes ni respaldos. Para incidencias ordinarias, comparte solo información anonimizada.

**English:** This is beta software. See each release's security report and SBOMs. The exact temporary beta exceptions and expiry are defined in the linked policy file. Automated audits are not independent security certification. Report vulnerabilities privately; never post secrets or unredacted backups.
