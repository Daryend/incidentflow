# shellcheck shell=bash
# Funciones compartidas. Se carga con "source", no se ejecuta.
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ" || exit 1

info()  { printf '[INFO]  %s\n' "$*"; }
ok()    { printf '[OK]    %s\n' "$*"; }
error() { printf '[ERROR] %s\n' "$*" >&2; }
# morir <código de salida> <mensaje>
morir() { local codigo=$1; shift; error "$*"; exit "$codigo"; }

exigir_docker() {
  command -v docker >/dev/null || morir 3 "Docker no está instalado. Vea https://docs.docker.com/get-docker/"
  docker compose version >/dev/null 2>&1 || morir 3 "Falta el complemento Docker Compose v2."
  docker info >/dev/null 2>&1 || morir 4 "Docker está instalado pero no responde. Inicie Docker Desktop o el servicio."
}

# compose_de <dev|test|prod> <argumentos...>: ejecuta docker compose con la configuración del ambiente.
compose_de() {
  local ambiente=$1; shift
  case "$ambiente" in
    prod) docker compose --env-file .env -f compose.yaml "$@" ;;
    dev)  docker compose --env-file .env.dev -f compose.yaml -f compose.dev.yaml "$@" ;;
    test) docker compose --env-file .env.test -f compose.yaml -f compose.test.yaml "$@" ;;
    *)    morir 2 "Ambiente desconocido: $ambiente. Use dev, test o prod." ;;
  esac
}

archivo_env() {
  case "$1" in prod) echo .env ;; dev | test) echo ".env.$1" ;; *) return 1 ;; esac
}

exigir_env() {
  local archivo
  archivo=$(archivo_env "$1") || morir 2 "Ambiente desconocido: $1. Use dev, test o prod."
  [ -f "$archivo" ] || morir 5 "Falta $archivo. Ejecute primero: ./scripts/setup.sh"
}

leer_env() { # leer_env <ambiente> <variable>
  grep -E "^$2=" "$(archivo_env "$1")" | tail -1 | cut -d= -f2-
}

# esperar_salud <url> <segundos>: 0 si /health responde 200 antes del límite.
esperar_salud() {
  local url=$1 limite=$2 i
  for ((i = 0; i < limite; i++)); do
    [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' "$url")" = 200 ] && return 0
    sleep 1
  done
  return 1
}
