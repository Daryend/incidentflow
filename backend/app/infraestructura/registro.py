"""Logs en formato JSON, una línea por evento, hacia la salida estándar."""

import json
import logging
import sys
from datetime import UTC, datetime

_PROPIOS = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}


class FormatoJSON(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        datos = {
            "hora": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "nivel": record.levelname,
            "evento": record.getMessage(),
        }
        datos.update({k: v for k, v in vars(record).items() if k not in _PROPIOS})
        if record.exc_info:
            datos["traza"] = self.formatException(record.exc_info)
        return json.dumps(datos, ensure_ascii=False, default=str)


def configurar_logs(nivel: str) -> None:
    salida = logging.StreamHandler(sys.stdout)
    salida.setFormatter(FormatoJSON())
    log = logging.getLogger("incidentflow")
    log.handlers = [salida]
    log.setLevel(nivel)
    log.propagate = False
