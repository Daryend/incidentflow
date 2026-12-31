#!/usr/bin/env bash
# Prepara el entorno: verifica dependencias, crea los .env y construye las imágenes.
# Uso: ./scripts/setup.sh [--sin-construir]
# Salida: 0 correcto, 2 uso incorrecto, 3 falta una dependencia, 4 Docker no responde, 6 falla al construir.
set -euo pipefail
# shellcheck source=scripts/comun.sh
source "$(dirname "${BASH_SOURCE[0]}")/comun.sh"

construir=si
case "${1:-}" in
  "") ;;
  --sin-construir) construir=no ;;
  -h | --help) sed -n '2,4p' "$0"; exit 0 ;;
  *) morir 2 "Opción desconocida: $1. Uso: ./scripts/setup.sh [--sin-construir]" ;;
esac

info "Verificando dependencias"
for programa in git curl; do
  command -v "$programa" >/dev/null || morir 3 "Falta el programa $programa."
  ok "$programa disponible"
done
exigir_docker
ok "$(docker --version)"
ok "Docker Compose $(docker compose version --short)"

aleatorio() { od -An -tx1 -N16 /dev/urandom | tr -d ' \n'; }

for ambiente in dev test prod; do
  destino=$(archivo_env "$ambiente")
  if [ -f "$destino" ]; then
    ok "$destino ya existe, se conserva"
    continue
  fi
  (umask 077
   while IFS= read -r linea || [ -n "$linea" ]; do
     case "$linea" in \#*) continue ;; *=GENERAR) linea="${linea%GENERAR}$(aleatorio)" ;; esac
     printf '%s\n' "$linea"
   done <"$destino.example" >"$destino")
  ok "$destino creado con contraseñas aleatorias"
done
mkdir -p reportes

for ambiente in dev test prod; do
  compose_de "$ambiente" config --quiet || morir 5 "La configuración de $ambiente no es válida."
  ok "Configuración de $ambiente válida"
done

if [ "$construir" = si ]; then
  for ambiente in dev test prod; do
    info "Construyendo las imágenes de $ambiente"
    perfil=(); [ "$ambiente" = test ] && perfil=(--profile pruebas)
    compose_de "$ambiente" "${perfil[@]}" build || morir 6 "No se pudieron construir las imágenes de $ambiente."
  done
fi
ok "Entorno listo. Siguiente paso: ./scripts/run.sh dev"
