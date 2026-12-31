#!/usr/bin/env python3
"""Pasa los resultados reales de su última ejecución a docs/casos_de_prueba.csv.

Uso: python3 scripts/completar_casos.py   (después de ./scripts/test.sh y ./scripts/test.sh ui)
CP-P01 y CP-P02 se llenan a mano con los datos de JMeter.
"""

import csv
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TABLA = RAIZ / "docs/casos_de_prueba.csv"

with TABLA.open(encoding="utf-8-sig", newline="") as f:
    filas = list(csv.DictReader(f))
llenos = 0
for fila in filas:
    archivo = RAIZ / f"reportes/casos/{fila['Identificador']}.json"
    if archivo.exists():
        datos = json.loads(archivo.read_text(encoding="utf-8"))
        fila["Resultado obtenido"] = "; ".join(datos["obtenido"]) or "Sin observaciones"
        fila["Estado"] = datos["estado"]
        llenos += 1
with TABLA.open("w", encoding="utf-8-sig", newline="") as f:
    escritor = csv.DictWriter(f, fieldnames=filas[0].keys())
    escritor.writeheader()
    escritor.writerows(filas)
print(f"[OK]    {llenos} de {len(filas)} casos con resultado. Revise los demás.")
