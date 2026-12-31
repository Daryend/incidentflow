#!/usr/bin/env python3
"""Resume los .jtl de JMeter en una tabla y, si hay matplotlib, dibuja los gráficos.

Uso: python3 rendimiento/analizar.py [carpeta]
"""

import csv
import sys
from collections import defaultdict
from pathlib import Path

CONSULTA = "GET listado"


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return [
            (int(r["timeStamp"]), int(r["elapsed"]), r["success"] == "true")
            for r in csv.DictReader(f)
            if r["label"] == CONSULTA
        ]


def percentil(orden, p):
    return orden[min(len(orden) - 1, int(len(orden) * p))]


def resumir(filas):
    tiempos = sorted(t for _, t, _ in filas)
    inicio, fin = min(s for s, _, _ in filas), max(s + t for s, t, _ in filas)
    return {
        "Solicitudes": len(filas),
        "Media (ms)": round(sum(tiempos) / len(tiempos)),
        "p50 (ms)": percentil(tiempos, 0.50),
        "p95 (ms)": percentil(tiempos, 0.95),
        "p99 (ms)": percentil(tiempos, 0.99),
        "Máximo (ms)": tiempos[-1],
        "Solicitudes/s": round(1000 * len(filas) / (fin - inicio), 1),
        "Errores (%)": round(100 * sum(not e for *_, e in filas) / len(filas), 2),
    }


def graficar(carpeta, datos):
    try:
        import matplotlib
    except ImportError:
        print("[INFO]  Sin gráficos: instale matplotlib para generarlos")
        return
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    carga = datos.get("carga_20")
    if carga:
        base, cubos = min(s for s, _, _ in carga), defaultdict(list)
        for s, t, _ in carga:
            cubos[(s - base) // 5000 * 5].append(t)
        x = sorted(cubos)
        fig, ax = plt.subplots(figsize=(9, 4))
        ax.plot(x, [percentil(sorted(cubos[k]), 0.95) for k in x], color="#c77700", label="p95")
        ax.plot(x, [percentil(sorted(cubos[k]), 0.50) for k in x], color="#0a6b5c", label="p50")
        ax.set(xlabel="Segundo de la prueba", ylabel="Tiempo de respuesta (ms)", ylim=(0, None))
        ax.set_title("Carga: 20 usuarios durante 3 minutos", loc="left")
        ax.legend(frameon=False)
        fig.tight_layout()
        fig.savefig(carpeta / "carga_tiempos.png", dpi=150)
    escalones = [(u, resumir(datos[f"estres_{u}"])) for u in (20, 40, 60) if f"estres_{u}" in datos]
    if len(escalones) == 3:
        fig, ejes = plt.subplots(1, 2, figsize=(9, 4))
        etiquetas = [f"{u} usuarios" for u, _ in escalones]
        for ax, clave, color, titulo in (
            (ejes[0], "p95 (ms)", "#c77700", "Tiempo de respuesta p95 (ms)"),
            (ejes[1], "Solicitudes/s", "#0a6b5c", "Throughput (solicitudes/s)"),
        ):
            barras = ax.bar(etiquetas, [r[clave] for _, r in escalones], color=color, width=0.55)
            ax.bar_label(barras, padding=3)
            ax.set_title(titulo, loc="left")
            ax.margins(y=0.15)
        fig.tight_layout()
        fig.savefig(carpeta / "estres_escalones.png", dpi=150)


def main():
    carpeta = Path(sys.argv[1] if len(sys.argv) > 1 else "reportes/rendimiento")
    datos = {r.stem: leer(r) for r in sorted(carpeta.glob("*.jtl"))}
    datos = {k: v for k, v in datos.items() if v}
    if not datos:
        sys.exit(f"[ERROR] No hay archivos .jtl con datos en {carpeta}")
    lineas = []
    for nombre, filas in datos.items():
        r = resumir(filas)
        if not lineas:
            lineas += ["| Prueba | " + " | ".join(r) + " |", "| --- " * (len(r) + 1) + "|"]
        lineas.append(f"| {nombre} | " + " | ".join(str(v) for v in r.values()) + " |")
    tabla = "\n".join(lineas) + "\n"
    (carpeta / "resumen.md").write_text(tabla, encoding="utf-8")
    print(tabla)
    graficar(carpeta, datos)


if __name__ == "__main__":
    main()
