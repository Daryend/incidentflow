#!/usr/bin/env bash
# Inicia, detiene o consulta un ambiente.
# Uso: ./scripts/run.sh <dev|test|prod> [subir|bajar|estado|logs|credenciales]
# Salida: 0 correcto, 2 uso incorrecto, 3-5 entorno sin preparar, 7 los servicios no quedaron sanos.
set -euo pipefail
# shellcheck source=scripts/comun.sh
source "$(dirname "${BASH_SOURCE[0]}")/comun.sh"

ambiente=${1:-} accion=${2:-subir}
case "$ambiente" in
  dev | test | prod) ;;
  -h | --help) sed -n '2,4p' "$0"; exit 0 ;;
  *) morir 2 "Uso: ./scripts/run.sh <dev|test|prod> [subir|bajar|estado|logs|credenciales]" ;;
esac
exigir_docker
exigir_env "$ambiente"
url="http://localhost:$(leer_env "$ambiente" PUERTO_WEB)"

case "$accion" in
  subir)
    info "Iniciando el ambiente $ambiente"
    compose_de "$ambiente" up -d --build || {
      compose_de "$ambiente" logs --tail 30 >&2
      morir 7 "Docker Compose no pudo iniciar los servicios."
    }
    info "Esperando a que $url/health responda 200"
    if ! esperar_salud "$url/health" 60; then
      compose_de "$ambiente" ps >&2
      compose_de "$ambiente" logs --tail 30 >&2
      morir 7 "El ambiente $ambiente no quedó sano en 60 segundos."
    fi
    ok "Ambiente $ambiente disponible en $url"
    ;;
  bajar)
    compose_de "$ambiente" down --remove-orphans
    ok "Ambiente $ambiente detenido. Los datos se conservan."
    ;;
  estado)
    compose_de "$ambiente" ps
    curl -s -m 5 "$url/health" || morir 7 "El ambiente $ambiente no responde."
    ;;
  logs) compose_de "$ambiente" logs --tail 100 ;;
  credenciales)
    printf 'Correo: %s\nContraseña: %s\n' "$(leer_env "$ambiente" ADMIN_CORREO)" "$(leer_env "$ambiente" ADMIN_CLAVE)"
    ;;
  *) morir 2 "Acción desconocida: $accion. Use subir, bajar, estado, logs o credenciales." ;;
esac
