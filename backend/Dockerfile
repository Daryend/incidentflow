# ---- base: dependencias de ejecución, comunes a todos los ambientes ----
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home --uid 10001 incidentflow

# ---- pruebas: agrega pytest y los analizadores ----
FROM base AS pruebas
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
WORKDIR /proyecto

# ---- desarrollo: recarga automática, el código se monta como volumen ----
FROM base AS desarrollo
USER incidentflow
EXPOSE 8000
CMD ["flask", "--app", "wsgi", "run", "--debug", "--host", "0.0.0.0", "--port", "8000"]

# ---- produccion: imagen final, sin herramientas de prueba y sin root ----
FROM base AS produccion
COPY app ./app
COPY wsgi.py .
USER incidentflow
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=4)"]
# Un proceso con hilos: basta para la carga de referencia y mantiene las métricas en un solo lugar.
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "8", "--timeout", "30", "wsgi:app"]
