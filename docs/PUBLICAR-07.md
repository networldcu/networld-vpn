# NETWORLD VPN 0.7.0-beta.4 R4 — DEV

```bash
cd /root/github-release-073 && \
sha256sum -c networld-vpn-074-R4-SHA256.txt && \
unzip -o networld-vpn-0.7.0-beta.4-r4.zip && \
cd nwv-dev-073 && \
test "$(git remote get-url origin)" = https://github.com/networldcu/networld-vpn-dev.git && \
test "$(git branch --show-current)" = main && \
test -z "$(git status --porcelain)" && \
git pull --ff-only origin main && \
cp -a ../networld-vpn-0.7.0-beta.4-r4/. . && \
test "$(cat VERSION)" = 0.7.0-beta.4 && \
test "$(cat REVISION)" = R4 && \
git add -A && git diff --cached --check && git diff --cached --stat
```

Revisar cambios; `git commit -m "NETWORLD VPN 0.7.0-beta.4 R4: portal and Pi-hole control" && git push origin main`. Verificar Tests, Security audit (report), y `gh workflow run pihole-audit.yml --ref main`. No publicar tag ni release en DEV. Mantener producción en beta.3. No ampliar excepciones temporales. Las pruebas de Compose comprueban la nueva sintaxis de contraseña con caracteres especiales ficticios.

## Histórico R3 y anteriores

# NETWORLD VPN 0.7.0-beta.4 R3 — DEV

Guardar ZIP y TXT en `/root/github-release-073/`. No promover ni crear tag.

```bash
cd /root/github-release-073 && \
sha256sum -c networld-vpn-074-R3-SHA256.txt && \
unzip -o networld-vpn-0.7.0-beta.4-r3.zip && \
cd nwv-dev-073 && \
test "$(git remote get-url origin)" = https://github.com/networldcu/networld-vpn-dev.git && \
test "$(git branch --show-current)" = main && \
test -z "$(git status --porcelain)" && \
git pull --ff-only origin main && \
cp -a ../networld-vpn-0.7.0-beta.4-r3/. . && \
test "$(cat VERSION)" = 0.7.0-beta.4 && \
test "$(cat REVISION)" = R3 && \
git add -A && git diff --cached --check && git diff --cached --stat
```

Revisar archivos, luego `git commit -m "NETWORLD VPN 0.7.0-beta.4 R3: SQLite online snapshot fix" && git push origin main`. Verificar Tests, incluida integración Docker y Chromium, Security audit y `gh workflow run pihole-audit.yml --ref main`. Si falla conservar registro exacto, no desactivar pruebas. No ampliar excepciones ni promover a PROD.

---

## Histórico R2

# NETWORLD VPN 0.7.0-beta.4 R2 — procedimiento DEV vigente

No promover a PROD ni crear tag. Reutilizar clon `/root/github-release-073/nwv-dev-073`. Guardar ZIP y TXT en `/root/github-release-073/`.

```bash
cd /root/github-release-073 && \
sha256sum -c networld-vpn-074-R2-SHA256.txt && \
unzip -o networld-vpn-0.7.0-beta.4-r2.zip && \
cd nwv-dev-073 && \
test "$(git remote get-url origin)" = https://github.com/networldcu/networld-vpn-dev.git && \
test "$(git branch --show-current)" = main && \
test -z "$(git status --porcelain)" && \
git pull --ff-only origin main && \
cp -a ../networld-vpn-0.7.0-beta.4-r2/. . && \
test "$(cat VERSION)" = 0.7.0-beta.4 && \
 test "$(cat REVISION)" = R2 && \
git add -A && git diff --cached --check && git diff --cached --stat
```
Revisar archivos y ausencia de datos reales, luego `git commit -m "NETWORLD VPN 0.7.0-beta.4 R2: online backup and monitoring" && git push origin main`. Verificar Tests (incluye smoke de contenedores solo en runner alojado DEV), Security audit y `gh workflow run pihole-audit.yml --ref main`. Conservar informes, no ampliar excepciones. El release sigue restringido a PROD. Probar los pendientes de REVISION-074-R2.md antes de promover.


R2 incorpora un test de Chromium y un smoke Docker de captura SQLite online del núcleo, exclusivamente en DEV. No equivale a restauración completa del complemento. Conservar R1 validada como referencia.

---

## Histórico beta.3 (no ejecutar sobre beta.4)

# NETWORLD VPN 0.7.0-beta.3 — desarrollo y publicación

**Kit fuente de laboratorio. No crear tag ni publicar release hasta resolver los pendientes de REVISION-073.md.** El repositorio público conserva las versiones y paquetes ya distribuidos. El release workflow únicamente autoriza `networldcu/networld-vpn`. DEV no publica imágenes ni releases oficiales. No copiar credenciales, secretos, volúmenes ni .env.

## 1. Repositorio privado DEV
Crear en GitHub un repositorio privado vacío `networldcu/networld-vpn-dev` (no fork público). No se ha creado desde este kit. Verificar los permisos y el coste/límite de Actions privadas. El clon de producción se mantiene separado. En la máquina de desarrollo, como administrador autorizado:

```bash
mkdir -p /root/github-release-073
cd /root/github-release-073
sha256sum -c networld-vpn-073-SHA256.txt
unzip networld-vpn-0.7.0-beta.3.zip
git clone https://github.com/networldcu/networld-vpn-dev.git nwv-dev-073
cd nwv-dev-073
cp -a ../networld-vpn-0.7.0-beta.3/. .
test "$(cat VERSION)" = 0.7.0-beta.3
git add -A
git diff --cached --check
git commit -m 'NETWORLD VPN 0.7.0-beta.3 development'
git push -u origin HEAD:main
```

Si DEV ya contiene código, clonar su rama main, revisar diferencias y aplicar sobre un estado limpio; no sobrescribir cambios ajenos. Ejecutar Tests, Security audit (report) y Pi-hole optional addon audit (manual) en DEV. No ejecutar release allí: está restringido a PROD. La auditoría independiente no publica imágenes oficiales. Para pruebas Docker del núcleo utilizar VM aislada; para activar Pi-hole se exige manifest del release auditado (en R2 se admite reutilizar el publicado de beta.2 para laboratorio, con auditoría nueva), no inventar digest ni usar tag mutable. Para probar la migración con Pi-hole ya activo, clonar la instalación beta.2 y sus volúmenes y usar el kit fuente revisado, preservando el digest instalado.

## 2. Promoción posterior, solo tras validación y autorización
Cuando todos los pendientes y pruebas de red/rollback estén resueltos, transferir el código revisado a una rama temporal del repositorio público, comparar el diff y promover a main. No transferir secretos ni historial de pruebas privadas automáticamente. Repetir Tests y Security audit del commit exacto en PROD y auditoría Pi-hole. Ejecutar `gh workflow run release.yml --ref main` sin tag para ensayo. Comprobar ocho auditorías, SBOM y acceso público de los cuatro paquetes. Solo entonces, tras autorización, crear tag anotado `v0.7.0-beta.3` en ese commit y subirlo. El tag activa publicación; ensayo en verde no crea release. Conservar tags anteriores. Nunca modificar tag ya publicado. La política de excepciones Debian no se amplía; vence 11/12/2026 UTC. Pi-hole no admite excepciones.

El release incluye SHA256.txt adicional y `.zip.sha256` para el bootstrap. El checksum del kit fuente es distinto del release publicado.

## Revisión R1: actualizar el clon DEV existente

No volver a clonar. Desde `/root/github-release-073`, verificar `sha256sum -c networld-vpn-073-R1-SHA256.txt`, extraer el ZIP R1 a directorio independiente. Entrar en `nwv-dev-073`; confirmar URL remota `https://github.com/networldcu/networld-vpn-dev.git`, rama main y estado limpio, ejecutar `git pull --ff-only origin main`, copiar `cp -a ../networld-vpn-0.7.0-beta.3-r1/. .`, `git add -A && git diff --cached --check && git diff --cached --stat`. Commit `NETWORLD VPN 0.7.0-beta.3 R1: compact UI and private Pi-hole management` y push main. No crear tag. Repetir Tests/Security audit del nuevo commit y Pi-hole audit manual. La política de excepciones sigue vigente únicamente hasta su fecha original. Verificar resultados de laboratorio antes de promover. No copiar ningún .env ni datos reales al repositorio.

## R2 en DEV (procedimiento vigente)

Desde `/root/github-release-073`, verificar `sha256sum -c networld-vpn-073-R2-SHA256.txt`, extraer `networld-vpn-0.7.0-beta.3-r2.zip`. En `nwv-dev-073`, comprobar remoto DEV, rama main y estado limpio, `git pull --ff-only origin main`, copiar `cp -a ../networld-vpn-0.7.0-beta.3-r2/. .`, `git add -A && git diff --cached --check && git diff --cached --stat`. Commit `NETWORLD VPN 0.7.0-beta.3 R2: integrated first-run setup` y push main. No incluir manifest DEV, secretos ni datos reales. Ejecutar Tests, Security audit (report), Pi-hole optional addon audit. No crear tag ni ejecutar release en DEV. Probar R1 → R2 y VM limpia según INSTALACION.md. La reutilización del digest beta.2 para el laboratorio no sustituye las auditorías finales del release beta.3. Mantener PROD en beta.2 hasta autorización.
