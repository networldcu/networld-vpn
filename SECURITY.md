# Política de seguridad / Security policy

NETWORLD VPN 0.7.0-beta.14 es una versión beta candidata. El lanzamiento incluye informes de auditoría por imagen y arquitectura y SBOM. Las auditorías automatizadas no son una auditoría independiente ni garantizan ausencia de vulnerabilidades.

La política de publicación conserva las excepciones temporales exactas declaradas en [security/beta-exceptions.json](security/beta-exceptions.json) únicamente para 0.7.0-beta.13 y 0.7.0-beta.14, revisadas el 11 de diciembre de 2026, con vencimiento excluyente el 10 de enero de 2027 UTC. La aceptación temporal cubre 47 combinaciones exactas de CVE/paquete/versión/estado (11 CVE); no implica que estén corregidas ni garantiza que no sean explotables. No se aplican a Pi-hole, Caddy, hallazgos Python, CRITICAL ni versiones RC/estables. Consulta el informe de seguridad adjunto a cada [release](https://github.com/networldcu/networld-vpn/releases). No se amplía ni oculta la política mediante cambios de documentación.

Utiliza únicamente publicaciones oficiales y sus digests; no instales etiquetas candidatas. Mantén el host actualizado, limita la exposición de puertos, habilita TOTP, valida certificados y conserva respaldos cifrados. Las cuotas son aproximadas y no son una frontera de seguridad. Las copias pueden contener claves y credenciales revocadas.

Reporta vulnerabilidades de forma privada mediante el mecanismo de GitHub si está habilitado o a través del [contacto oficial de NETWORLD](https://networldcu.com). No publiques claves privadas, tokens, contraseñas, QR, direcciones de clientes ni respaldos. Para incidencias ordinarias, comparte solo información anonimizada.

**English:** This is beta software. See each release's security report and SBOMs. The exact temporary beta exceptions and expiry are defined in the linked policy file. Automated audits are not independent security certification. Report vulnerabilities privately; never post secrets or unredacted backups.

Beta.14 exige autenticación de la distribución antes de ejecutar código. Sigue [FIRMAS](docs/FIRMAS.md). Las excepciones de beta.13 no se trasladan automáticamente; una nueva auditoría debe pasar sin excepciones no aprobadas.

El 14 de diciembre de 2026 se autorizó expresamente beta.14 tras comprobar sus informes Trivy contra las 47 excepciones existentes. No se añadieron excepciones ni se extendió su vencimiento original.
