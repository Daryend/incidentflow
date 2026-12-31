"""Base común: fechas fijas, repositorios en memoria y registro de resultados por caso."""

import json
import os
from datetime import date
from pathlib import Path

import pytest

SALIDA = Path(os.environ.get("REPORTE_CASOS", "reportes/casos"))
HOY = date(2026, 12, 30)


@pytest.fixture
def hoy():
    return HOY


@pytest.fixture
def registrar(request):
    """Anota lo que se observó de verdad. Es el 'Resultado obtenido' del caso."""
    request.node.observado = []
    return request.node.observado.append


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    reporte = (yield).get_result()
    marca = item.get_closest_marker("caso")
    if marca is None or not (reporte.when == "call" or reporte.failed):
        return
    observado = list(getattr(item, "observado", []))
    if reporte.failed:
        observado.append("FALLO: " + str(call.excinfo.value).splitlines()[0][:200])
    estado = {"passed": "Aprobado", "failed": "Fallido", "skipped": "Omitido"}[reporte.outcome]
    datos = {"id": marca.args[0], "estado": estado, "obtenido": observado, "prueba": item.nodeid}
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / f"{marca.args[0]}.json").write_text(
        json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8"
    )
