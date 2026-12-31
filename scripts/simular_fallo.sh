#!/usr/bin/env bash
# Fallo controlado: detiene un servicio, muestra cómo se detecta y lo restaura.
# Uso: ./scripts/simular_fallo.sh <db|backend> [dev|test|prod]   (por defecto prod)
# Salida: 0 se recuperó, 1 no se detectó o no se recuperó, 2 uso incorrecto.
set -euo pipefail
# shellcheck source=scripts/comun.sh
source "$(dirname "${BASH_SOURCE[0]}")/comun.sh"

servicio=${1:-} ambiente=${2:-prod}
case "$servicio" in db | backend) ;; *) morir 2 "Uso: ./scripts/simular_fallo.sh <db|backend> [dev|test|prod]" ;; esac
exigir_docker
exigir_env "$ambiente"
url="http://localhost:$(leer_env "$ambiente" PUERTO_WEB)/health"
consultar() { curl -s -m 10 -w ' [HTTP %{http_code}]\n' "$url"; }

info "1. Estado inicial"
consultar
esperar_salud "$url" 5 || morir 1 "El ambiente $ambiente ya estaba caído."

# Pase lo que pase después, el servicio vuelve a quedar iniciado.
trap 'compose_de "$ambiente" start "$servicio" >/dev/null 2>&1 || true' EXIT
desde=$(date -u +%Y-%m-%dT%H:%M:%SZ)
info "2. Se detiene el servicio $servicio"
compose_de "$ambiente" stop "$servicio"
SECONDS=0
while [ "$(curl -s -o /dev/null -m 10 -w '%{http_code}' "$url")" = 200 ]; do
  [ "$SECONDS" -lt 30 ] || morir 1 "El fallo no se detectó en 30 segundos."
  sleep 1
done
info "3. Fallo detectado en $SECONDS s"
consultar
info "4. Lo que dicen los logs"
compose_de "$ambiente" logs --since "$desde" --no-log-prefix backend frontend 2>&1 |
  grep -E '"nivel": "(ERROR|WARNING)"|\[error\]' | tail -4 | cut -c1-400 || true

info "5. Se restaura el servicio $servicio"
SECONDS=0
compose_de "$ambiente" start "$servicio"
esperar_salud "$url" 60 || morir 1 "El servicio no se recuperó en 60 segundos."
ok "6. Servicio recuperado en $SECONDS s"
consultar
compose_de "$ambiente" ps
