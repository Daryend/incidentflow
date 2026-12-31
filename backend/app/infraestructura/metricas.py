"""Métricas básicas en memoria. Se reinician con el proceso."""

import threading
import time
from collections import Counter, deque


class Metricas:
    def __init__(self, muestras: int = 2000):
        self._inicio = time.time()
        self._candado = threading.Lock()
        self._por_codigo = Counter()
        self._por_ruta = Counter()
        self._tiempos = deque(maxlen=muestras)

    def registrar(self, ruta: str, codigo: int, ms: float) -> None:
        with self._candado:
            self._por_codigo[str(codigo)] += 1
            self._por_ruta[ruta] += 1
            self._tiempos.append(ms)

    def resumen(self) -> dict:
        with self._candado:
            tiempos = sorted(self._tiempos)
            codigos, rutas = dict(self._por_codigo), dict(self._por_ruta.most_common(10))
        total = sum(codigos.values())
        errores = sum(n for c, n in codigos.items() if c.startswith("5"))

        def percentil(p):
            return round(tiempos[min(len(tiempos) - 1, int(len(tiempos) * p))], 1) if tiempos else 0

        return {
            "segundos_activo": int(time.time() - self._inicio),
            "solicitudes": total,
            "errores_5xx": errores,
            "porcentaje_errores": round(100 * errores / total, 2) if total else 0.0,
            "latencia_ms": {"p50": percentil(0.50), "p95": percentil(0.95), "p99": percentil(0.99)},
            "por_codigo": codigos,
            "por_ruta": rutas,
        }
