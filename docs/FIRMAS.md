# Verificación independiente avanzada (opcional) — 0.7.0-beta.15

La instalación rápida de [INSTALACION](INSTALACION.md) ya verifica automáticamente la firma y los hashes. Esta modalidad adicional autentica el bootstrap antes de ejecutarlo y no es obligatoria para la instalación rápida.

Este documento debe obtenerse de un canal confiable **independiente de la release que se pretende verificar**. No ejecutes scripts descargados ni confíes en una huella suministrada únicamente por la misma release. La clave Ed25519 de firma (distinta de las claves de recuperación) tiene huella `0A5F53C6F5BF8F6445E862658404EE9360B5EBAA`. Contrástala por un canal NETWORLD previamente confiable (por ejemplo, https://networldcu.com/security/fingerprint.txt, corroborada fuera de GitHub). Si cambia, no continúes hasta confirmar la transición por un canal independiente. No se garantiza la actualidad de una clave guardada sin conexión.

## Verificación e instalación / actualización (Ubuntu)

Usa SSH directo, no una sesión que dependa de la VPN. Para actualizar, toma snapshot y respaldo cifrado, y consulta las precauciones de [ACTUALIZACION.md](ACTUALIZACION.md). Obtén los comandos de esta sección por un canal autenticado. No es un `curl | bash`.

Instala dependencias del sistema si faltan: `sudo apt-get update && sudo apt-get install --no-remove -y curl gnupg coreutils python3`. En una consola de root (`sudo -i`), ejecuta el bloque. Cambia `ACTION=install` a `ACTION=upgrade` para una instalación existente. Comprueba la versión de destino independientemente; estos comandos no prueban que sea la última release.

```bash
(
  set -euo pipefail
  umask 077
  export LC_ALL=C
  VERSION=0.7.0-beta.15
  ACTION=install
  FP=0A5F53C6F5BF8F6445E862658404EE9360B5EBAA
  NAME=networld-vpn-$VERSION
  BASE=https://github.com/networldcu/networld-vpn/releases/download/v$VERSION
  WORK=$(mktemp -d); trap 'rm -rf -- "$WORK"' EXIT
  cd "$WORK"
  fetch() { curl --proto '=https' --proto-redir '=https' -fsSL --connect-timeout 15 --max-time 300 "$1" -o "$2"; }
  fetch https://networldcu.com/security/networld-release.gpg networld-release.gpg
  mkdir -m 700 gpg-home
  G=(gpg --no-options --homedir "$WORK/gpg-home" --batch)
  ACTUAL=$("${G[@]}" --with-colons --show-keys networld-release.gpg | awk -F: '$1=="pub"{p=1;next} $1=="fpr"&&p{print $10;p=0}')
  [[ "$ACTUAL" == "$FP" ]]
  "${G[@]}" --import networld-release.gpg
  for f in "$NAME.signed.sha256" "$NAME.signed.sha256.sig" "$NAME.bootstrap.sh" "$NAME.zip" "$NAME.zip.sha256" "$NAME.security-report.zip"; do
    fetch "$BASE/$f" "$f"
  done
  STATUS=$("${G[@]}" --no-auto-key-retrieve --status-fd 1 --verify "$NAME.signed.sha256.sig" "$NAME.signed.sha256")
  [[ $(awk '$2=="VALIDSIG"{print $3}' <<< "$STATUS") == "$FP" ]]
  if grep -Eq '^\[GNUPG:\] (BADSIG|ERRSIG|EXPSIG|EXPKEYSIG|REVKEYSIG|KEYEXPIRED|SIGEXPIRED|KEYREVOKED|NO_PUBKEY)' <<< "$STATUS"; then exit 1; fi
  python3 - "$NAME" <<'PY'
import pathlib,re,sys
n=sys.argv[1]; expected=[n+'.zip',n+'.zip.sha256',n+'.bootstrap.sh',n+'.security-report.zip']
lines=pathlib.Path(n+'.signed.sha256').read_bytes().splitlines()
if len(lines)!=4 or any(not re.fullmatch(rb'[0-9a-f]{64}  '+re.escape(f.encode()),line) for f,line in zip(expected,lines)): sys.exit('Invalid signed manifest')
PY
  sha256sum -c --strict "$NAME.signed.sha256"
  # Only now is downloaded code executed. Pass the already downloaded bundle.
  bash "$NAME.bootstrap.sh" "$VERSION" "$ACTION" "$WORK"
)
```

El bootstrap vuelve a validar la firma fijada, los cuatro archivos, el checksum del ZIP, su propia copia y el árbol extraído; install/upgrade también vuelven a verificar el árbol contra el ZIP autenticado antes de desplegar. Las imágenes se descargan por los digests del `release-images.json` autenticado. No son firmas OCI/Cosign independientes. Una distribución oficial sin manifiesto o firma no se acepta. El modo fuente local `NWV_SOURCE_BUILD=1` está destinado exclusivamente al código fuente previamente revisado sin `release-images.json`; no autentica una distribución ni debe usarse para eludir errores de firma. `--resume` reanuda el estado local previamente instalado; no descarga otro kit. Un root comprometido puede modificar o saltarse controles locales.

El actualizador exige una ruta compatible y un destino estrictamente posterior (o revisión ascendente autorizada). El rollback local explícito conserva su mecanismo anterior y respaldos; no se permite retroceder mediante una actualización normal. Esto no impide que alguien ejecute deliberadamente un instalador antiguo ni garantiza frescura global en una máquina nueva. Comprueba la versión por un canal independiente.

## Rotación y revocación

La huella es deliberadamente fija. No se acepta una clave distinta mediante una variable ni se confía en una clave empaquetada con la distribución. Si hay sospecha de exposición, suspende publicación, investiga, revoca y publica una nueva huella por canales independientes. Actualiza y autentica el verificador por esos canales antes de firmar con otra clave; no confíes solo en una firma de transición emitida por una clave posiblemente comprometida. La rotación automática y la protección global contra replay/freeze requieren un diseño separado; no se afirman implementadas.

Proceso interno de publicación: [PUBLICACION](desarrollo/PUBLICACION.md).
