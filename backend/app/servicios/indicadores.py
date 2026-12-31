"""CalculadoraIndicadores: estadísticas del panel (RF10)."""

from datetime import date

from ..dominio.enums import Estado, Prioridad


class CalculadoraIndicadores:
    def __init__(self, hoy: date):
        self._hoy = hoy

    def calcular(self, filas: list[dict]) -> dict:
        """filas: estado, prioridad, responsable, fecha_registro y fecha_resolucion."""
        por_estado = {e.value: 0 for e in Estado}
        por_prioridad = {p.value: 0 for p in Prioridad}
        por_responsable: dict[str, int] = {}
        dias, abiertas, criticas, antigua = [], 0, 0, 0
        for f in filas:
            por_estado[f["estado"]] += 1
            por_prioridad[f["prioridad"]] += 1
            if f["estado"] in (Estado.PENDIENTE, Estado.EN_PROCESO):
                abiertas += 1
                criticas += f["prioridad"] == Prioridad.CRITICA
                antigua = max(antigua, (self._hoy - f["fecha_registro"]).days)
                nombre = f["responsable"] or "Sin asignar"
                por_responsable[nombre] = por_responsable.get(nombre, 0) + 1
            elif f["fecha_resolucion"]:
                dias.append((f["fecha_resolucion"] - f["fecha_registro"]).days)
        total = len(filas)
        return {
            "total": total,
            "abiertas": abiertas,
            "criticas_abiertas": criticas,
            "dias_mas_antigua_abierta": antigua,
            "porcentaje_resueltas": round(100 * (total - abiertas) / total, 1) if total else 0.0,
            "promedio_dias_resolucion": round(sum(dias) / len(dias), 1) if dias else None,
            "por_estado": por_estado,
            "por_prioridad": por_prioridad,
            "abiertas_por_responsable": dict(
                sorted(por_responsable.items(), key=lambda par: (-par[1], par[0]))
            ),
        }
