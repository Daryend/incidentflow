#!/usr/bin/env bash
# Ejecuta las pruebas automatizadas en el ambiente de pruebas (contenedores).
# Uso: ./scripts/test.sh [todo|analisis|codigo|sistema|ui]
#   analisis  estilo y seguridad del código (ruff, bandit)
#   codigo    unitarias, orientadas a objetos e integración, con cobertura mínima de 80 %
#   sistema   pruebas HTTP contra la aplicación desplegada
#   ui        pruebas con navegador (requiere: pip install -r backend/requirements-dev.txt
#             y playwright install chromium)
#   todo      analisis + codigo + sistema (opción por defecto)
# Salida: 0 todo pasó, 1 alguna prueba falló, 2 uso incorrecto, 3-5 entorno sin preparar, 7 ambiente no sano.
set -euo pipefail
# shellcheck source=scripts/comun.sh
source "$(dirname "${BASH_SOURCE[0]}")/comun.sh"

suite=${1:-todo}
case "$suite" in
  todo | analisis | codigo | sistema | ui) ;;
  -h | --help) sed -n '2,10p' "$0"; exit 0 ;;
  *) morir 2 "Suite desconocida: $suite. Use todo, analisis, codigo, sistema o ui." ;;
esac
exigir_docker
exigir_env test
mkdir -p reportes
UID_LOCAL=$(id -u) GID_LOCAL=$(id -g)
export UID_LOCAL GID_LOCAL

en_pruebas() { compose_de test run --rm --build "$@"; }

analisis() {
  info "Análisis estático"
  en_pruebas --no-deps pruebas ruff check --no-cache backend tests
  en_pruebas --no-deps pruebas bandit -q -r backend/app
}
codigo() {
  info "Pruebas unitarias, orientadas a objetos y de integración"
  en_pruebas pruebas pytest -p no:cacheprovider tests/unitarias tests/oo tests/integracion \
    --junitxml=reportes/codigo.xml --cov --cov-report=term-missing \
    --cov-report=xml:reportes/cobertura.xml --cov-report=html:reportes/cobertura_html --cov-fail-under=80
}
sistema() {
  info "Pruebas de sistema por HTTP"
  en_pruebas pruebas pytest -p no:cacheprovider tests/sistema -m "not navegador" --junitxml=reportes/sistema.xml
}
ui() {
  info "Pruebas de sistema con navegador"
  python3 -c "import playwright, pytest" 2>/dev/null ||
    morir 3 "Instale antes: pip install -r backend/requirements-dev.txt && playwright install chromium"
  URL_SISTEMA="http://localhost:$(leer_env test PUERTO_WEB)" \
    ADMIN_CORREO=$(leer_env test ADMIN_CORREO) ADMIN_CLAVE=$(leer_env test ADMIN_CLAVE) \
    python3 -m pytest tests/sistema -m navegador --junitxml=reportes/ui.xml
}

if [ "$suite" != analisis ]; then ./scripts/run.sh test subir; fi
fallo=0
if [ "$suite" = todo ]; then
  for s in analisis codigo sistema; do
    if "$s"; then ok "Suite $s aprobada"; else error "Suite $s con fallos"; fallo=1; fi
  done
elif ! "$suite"; then
  fallo=1
fi
[ "$fallo" -eq 0 ] || morir 1 "Hay pruebas fallidas. Revise los reportes en reportes/."
ok "Todas las pruebas pasaron. Reportes en reportes/"
