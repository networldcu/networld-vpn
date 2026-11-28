# Preparar y publicar 0.7.0-beta.2

Repositorio: https://github.com/networldcu/networld-vpn. No mover tags ni reutilizar un release publicado. Trabajar en un clon limpio de main, nunca en `/opt/networld-vpn` ni en un respaldo. El ZIP fuente no es un release aprobado. **Revisión R1: se mantienen las 53 entradas exactas de Debian para beta.7 y la serie 0.7.0-beta hasta el 11/12/2026 UTC, sin renovar vencimiento ni añadir CVE. Revisar los informes actuales. Pi-hole no admite excepciones.** Cualquier hallazgo bloqueante nuevo, parche disponible o excepción vencida impide publicar. No apta para producción. No crear la etiqueta hasta tener evidencia de preflight satisfactoria.

## Integrar

Subir ZIP y SHA-256 a `/root/github-release-070/`. Reutilizar el clon utilizado para beta.1, sin mover etiquetas. Verificar primero que esté limpio y al día.

```bash
cd /root/github-release-070 && \
sha256sum -c networld-vpn-0.7.0-beta.2-security-r1.zip.sha256 && \
unzip -o networld-vpn-0.7.0-beta.2-security-r1.zip && \
cd nwv-publicacion-070 && \
test "$(git remote get-url origin)" = https://github.com/networldcu/networld-vpn.git && \
test "$(git branch --show-current)" = main && \
test -z "$(git status --porcelain)" && \
git pull --ff-only origin main && \
cp -a ../networld-vpn-0.7.0-beta.2/. . && \
test "$(cat VERSION)" = 0.7.0-beta.2 && \
git add -A && git diff --cached --check && git diff --cached --stat
```

Verificar que no haya archivos sensibles. Revisar todo el diff. Confirmar cambios:

```bash
git commit -m 'NETWORLD VPN 0.7.0-beta.2: patched Pi-hole and scoped beta policy' && git push origin main
```

## Preflight completo sin etiqueta

En GitHub Actions → Tests y Security audit (report), revisar el último commit. Ejecutar también `Pi-hole optional addon audit` desde main. Si ambas auditorías pasan, abrir Publish beta or stable release → Run workflow → main. **Dejar release_tag vacío**; force_caddy desactivado por defecto. Este modo prueba el mismo flujo de compilación, digest, ocho auditorías, SBOM, acceso anónimo y empaquetado sin crear etiquetas oficiales ni un release. Las imágenes temporales candidate pueden ser visibles en GHCR; no son una distribución autorizada. Revisar los artefactos `audit-agent`, `audit-panel`, `audit-caddy`, `audit-pihole` y `release-python-audit`. Si falla un trabajo, descargar solo su informe y revisar los mensajes. No publicar una beta que no supere la política.

Se paralelizan los cuatro trabajos de construcción/auditoría. La caché BuildKit tiene alcance por componente y no se utiliza `no-cache` para el release. Las auditorías se vuelven a realizar por digest; Security audit (report) en main conserva construcción fresca. Caddy puede reutilizar el digest aprobado de beta.7 solo si el contexto `caddy/` del tag anterior y el nuevo es idéntico y la etiqueta del registro resuelve exactamente al digest registrado. De lo contrario se construye nuevamente. `force_caddy` permite reconstruirlo en el preflight. Esta referencia de reutilización corresponde al digest observado por el administrador en la beta.7 instalada; no es una firma independiente.

## Publicación, solo tras aprobación

Si Tests, Security audit y el preflight completo están verdes para el mismo commit, y se han revisado informes, confirmar antes de etiquetar. La etiqueta activa el workflow automático; se vuelven a escanear imágenes y comprobar evidencias, sin reutilizar informes de otro run. Las cuatro imágenes deben ser públicas en GHCR. El nuevo paquete `networld-vpn-pihole` puede crearse privado: cambiar su visibilidad a pública en la configuración del paquete antes de repetir solo el trabajo final. No crear el tag hasta que el preflight completo pase. La beta se publica como pre-release, no como estable. El flujo crea un borrador técnico durante la subida y lo publica automáticamente cuando termina. No hay intervención manual.

```bash
git tag -a v0.7.0-beta.2 -m 'NETWORLD VPN 0.7.0-beta.2' && git push origin v0.7.0-beta.2
```

Si falla únicamente el trabajo final de distribución, usa Re-run failed jobs de esa misma ejecución; los trabajos exitosos no se reconstruyen. No se sobrescribe una etiqueta de imagen con un digest diferente ni se reemplaza un release público. Si se necesita cambiar código tras etiquetar, emitir una versión nueva en lugar de mover el tag. El modo manual con `release_tag` requiere que el tag corresponda al commit exacto de main. No repetir a ciegas ni publicar manualmente un borrador incompleto.

Consultar [ACTUALIZACION.md](ACTUALIZACION.md) tras publicar. Los bootstrap anteriores a RC no entienden el sufijo rc; descargar el nuevo bootstrap directamente desde el release. No se necesita un token GHCR en el servidor de destino.
