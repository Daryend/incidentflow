#!/usr/bin/env python3
"""Carga datos de demostración por la API. Solo usa la biblioteca estándar.

Uso: python3 scripts/cargar_demo.py [--url http://localhost:8080] [--cantidad 60]
Lee ADMIN_CORREO y ADMIN_CLAVE del entorno. Todas las personas son ficticias.
"""

import argparse
import json
import os
import random
import secrets
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta

PERSONAS = ["Ana Vera", "Luis Mora", "Carla Ruiz", "Diego Paz"]
PROBLEMAS = [
    ("La VPN se desconecta cada pocos minutos", "alta"),
    ("El correo rechaza adjuntos de más de 5 MB", "media"),
    ("Sistema de facturación sin respuesta", "critica"),
    ("Impresora del segundo piso sin red", "baja"),
    ("Error 500 al exportar el reporte mensual", "alta"),
    ("Lentitud en el portal de clientes", "media"),
    ("Certificado TLS vencido en el sitio público", "critica"),
    ("Cuenta bloqueada tras el cambio de contraseña", "media"),
    ("Respaldo nocturno incompleto", "alta"),
    ("Pantalla en blanco al abrir el inventario", "media"),
]


def pedir(url, metodo, ruta, cuerpo=None, token=None):
    peticion = urllib.request.Request(
        url + ruta, method=metodo, data=json.dumps(cuerpo or {}).encode() if cuerpo else None
    )
    peticion.add_header("Content-Type", "application/json")
    if token:
        peticion.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(peticion, timeout=15) as r:
        return json.loads(r.read() or "null")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8080")
    ap.add_argument("--cantidad", type=int, default=60)
    op = ap.parse_args()
    correo, clave = os.environ.get("ADMIN_CORREO"), os.environ.get("ADMIN_CLAVE")
    if not (correo and clave):
        sys.exit("[ERROR] Defina ADMIN_CORREO y ADMIN_CLAVE")
    azar = random.Random(7)  # misma semilla, mismos datos
    try:
        token = pedir(op.url, "POST", "/api/sesion", {"correo": correo, "clave": clave})["token"]
        existentes = {
            u["nombre"]: u["id"] for u in pedir(op.url, "GET", "/api/usuarios", token=token)
        }
        for nombre in PERSONAS:
            if nombre not in existentes:
                datos = {
                    "nombre": nombre,
                    "correo": nombre.lower().replace(" ", ".") + "@techsolutions.example",
                    "clave": secrets.token_hex(8),
                }
                existentes[nombre] = pedir(op.url, "POST", "/api/usuarios", datos)["id"]
        ids = [existentes[n] for n in PERSONAS]
        for n in range(op.cantidad):
            titulo, prioridad = PROBLEMAS[n % len(PROBLEMAS)]
            dias = azar.randint(0, 20)
            i = pedir(
                op.url,
                "POST",
                "/api/incidencias",
                {
                    "titulo": f"{titulo} (sede {n // len(PROBLEMAS) + 1})",
                    "descripcion": "Reportado por la mesa de ayuda. Dato de demostración.",
                    "prioridad": prioridad,
                    "fecha_registro": (date.today() - timedelta(days=dias + 1)).isoformat(),
                    "responsable_id": azar.choice([*ids, None]),
                },
                token,
            )
            avance = azar.choice([0, 1, 1, 2, 3, 3])
            for estado in ("en_proceso", "resuelta", "cerrada")[:avance]:
                cuerpo = {"estado": estado}
                if estado == "resuelta":
                    fin = date.today() - timedelta(days=azar.randint(0, dias) + 1)
                    cuerpo["fecha_resolucion"] = max(fin.isoformat(), i["fecha_registro"])
                pedir(op.url, "PUT", f"/api/incidencias/{i['id']}/estado", cuerpo, token)
    except urllib.error.HTTPError as e:
        sys.exit(f"[ERROR] HTTP {e.code}: {e.read().decode()[:200]}")
    except OSError as e:
        sys.exit(f"[ERROR] No se pudo conectar con {op.url}: {e}")
    print(f"[OK]    {op.cantidad} incidencias de demostración cargadas en {op.url}")


if __name__ == "__main__":
    main()
