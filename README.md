# IncidentFlow

Plataforma web para registrar, asignar y dar seguimiento a incidencias tecnológicas.

## Requisitos

Git, curl, Docker con Compose 2.24 o superior y Bash (Linux, macOS o WSL2 en Windows).

## Puesta en marcha

```bash
./scripts/setup.sh               # verifica dependencias, crea los .env y construye las imágenes
./scripts/run.sh prod            # inicia la versión final en http://localhost:8080
./scripts/run.sh prod credenciales   # muestra el usuario administrador
```

| Ambiente | Comando | Dirección | Base de datos |
| --- | --- | --- | --- |
| Desarrollo | `./scripts/run.sh dev` | http://localhost:8081 | Volumen propio, puerto local 5433 |
| Pruebas | `./scripts/run.sh test` | http://localhost:8082 | En memoria, se descarta |
| Producción o demostración | `./scripts/run.sh prod` | http://localhost:8080 | Volumen propio, sin puerto expuesto |

Otras acciones: `bajar`, `estado`, `logs`. Las contraseñas se generan en `.env*`, que Git ignora.

## Pruebas

```bash
./scripts/test.sh                 # análisis, código con cobertura y sistema por HTTP
./scripts/test.sh ui              # pruebas con navegador
./rendimiento/ejecutar.sh carga   # 20 usuarios, 3 minutos
./rendimiento/ejecutar.sh estres  # 20, 40 y 60 usuarios
```

## Monitoreo y recuperación

`/health` responde 200 si la API y la base funcionan, y 503 si la base no responde. Los logs salen en
JSON con `./scripts/run.sh prod logs`. `./scripts/simular_fallo.sh db prod` detiene la base, muestra
la detección y la restaura.

## Organización

| Carpeta | Contenido |
| --- | --- |
| `backend/app/dominio` | `Incidencia`, `Usuario` y reglas de negocio |
| `backend/app/servicios` | `GestorIncidencias`, `GestorUsuarios`, `CalculadoraIndicadores` |
| `backend/app/infraestructura` | PostgreSQL, logs y métricas |
| `backend/app/api` | Rutas REST |
| `frontend` | Interfaz web servida por nginx |
| `tests`, `rendimiento` | Pruebas automatizadas y plan de JMeter |
| `docs` | Plan de pruebas, casos y registro de defectos |
