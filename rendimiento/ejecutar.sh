#!/usr/bin/env bash
# Prueba de carga y de estrés con Apache JMeter contra el ambiente de pruebas.
# Uso: ./rendimiento/ejecutar.sh <carga|estres>
#   carga   20 usuarios durante 3 minutos, con pausa de 0,5 a 1 s entre consultas
#   estres  20, 40 y 60 usuarios sin pausa, 60 s por escalón
# Requiere JMeter en el PATH y el ambiente test iniciado (./scripts/run.sh test).
# Salida: 0 correcto, 2 uso incorrecto, 3 falta JMeter, 7 ambiente no disponible.
set -euo pipefail
# shellcheck source=scripts/comun.sh
source "$(dirname "${BASH_SOURCE[0]}")/../scripts/comun.sh"

tipo=${1:-}
case "$tipo" in carga | estres) ;; *) morir 2 "Uso: ./rendimiento/ejecutar.sh <carga|estres>" ;; esac
command -v jmeter >/dev/null || morir 3 "Falta JMeter. Descárguelo de https://jmeter.apache.org y agregue bin/ al PATH."
exigir_env test
puerto=$(leer_env test PUERTO_WEB)
esperar_salud "http://localhost:$puerto/health" 5 || morir 7 "Inicie el ambiente: ./scripts/run.sh test"
ADMIN_CORREO=$(leer_env test ADMIN_CORREO) ADMIN_CLAVE=$(leer_env test ADMIN_CLAVE)
export ADMIN_CORREO ADMIN_CLAVE

salida=reportes/rendimiento
mkdir -p "$salida"
marca="$salida/.datos_cargados"
if [ ! -f "$marca" ] || [ "$(cat "$marca")" != "$(compose_de test ps -q db)" ]; then
  info "Cargando 1000 incidencias para que la consulta sea representativa"
  python3 scripts/cargar_demo.py --url "http://localhost:$puerto" --cantidad 1000
  compose_de test ps -q db >"$marca"
fi

correr() { # correr <nombre> <usuarios> <rampa> <duración> <pausa>
  info "$1: $2 usuarios, $4 s"
  rm -rf "${salida:?}/$1.jtl" "${salida:?}/$1_html"
  jmeter -n -t rendimiento/incidentflow.jmx -l "$salida/$1.jtl" -j "$salida/$1.log" \
    -Jpuerto="$puerto" -Jcorreo="$ADMIN_CORREO" -Jclave="$ADMIN_CLAVE" \
    -Jusuarios="$2" -Jrampa="$3" -Jduracion="$4" -Jpausa="$5" \
    -Jjmeter.save.saveservice.output_format=csv -Jjmeter.save.saveservice.print_field_names=true \
    -Jjmeter.save.saveservice.thread_counts=true
  # El reporte HTML existe desde JMeter 3; con versiones anteriores basta con analizar.py.
  jmeter -g "$salida/$1.jtl" -o "$salida/$1_html" >/dev/null 2>&1 || true
  if [ -d "$salida/$1_html" ]; then ok "Reporte HTML en $salida/$1_html"; else info "Sin reporte HTML; use analizar.py"; fi
}
if [ "$tipo" = carga ]; then
  correr carga_20 20 10 180 500
else
  for u in 20 40 60; do correr "estres_$u" "$u" 5 60 0; done
fi
python3 rendimiento/analizar.py "$salida"
ok "Resultados en $salida"
