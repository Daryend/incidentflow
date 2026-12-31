# Registro de defectos

Los defectos DEF-01 a DEF-06 aparecieron al ejecutar las pruebas sobre la primera versión del código base, y ya están corregidos. DEF-07 y DEF-08 los encontró el grupo al poner en marcha el proyecto.

| Id | Descripción | Severidad | Pasos para reproducir | Resultado esperado | Resultado obtenido | Estado | Acción correctiva |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DEF-01 | La búsqueda trata `%` y `_` como comodines | Media | Crear dos incidencias, una con "100%"; buscar `%` | 1 resultado | 2 resultados | Verificado con CP-I10 | `icontains` con `autoescape` en `repositorios_sql.py` |
| DEF-02 | Un número de página enorme rompe la consulta | Media | `GET /api/incidencias?pagina=99999999999999999999` | HTTP 200 sin elementos | HTTP 500 | Verificado con CP-I13 | Límite `PAGINA_MAXIMA` en `gestor_incidencias.py` |
| DEF-03 | Se aceptan fechas sin guiones | Baja | Registrar con fecha `20261230` | Rechazo | Aceptada | Verificado con CP-N08 | `leer_fecha` exige AAAA-MM-DD exacto |
| DEF-04 | La página principal no envía Content-Security-Policy | Alta | `curl -I http://localhost:8082/` | Cabecera presente | Cabecera ausente | Verificado con CP-S06 | Se quitó un `add_header` interno que anulaba los generales en `default.conf` |
| DEF-05 | Un carácter nulo o un responsable gigante causa un error interno | Media | Crear con título `a\u0000b`; filtrar `responsable=99999999999999999999` | HTTP 400 | HTTP 500 en ambos | Verificado con CP-S07 | Manejo de `DataError` y validación de rango |
| DEF-06 | El error por solicitud muy grande no llega en JSON | Baja | Enviar un título de 70 000 caracteres | HTTP 413 en JSON | HTTP 413 en HTML | Verificado con CP-S08 | `error_page 413` en `default.conf` |
| DEF-07 | El pipeline falla en las pruebas de sistema con `ubuntu-latest` | Alta | Ejecutar el pipeline con `runs-on: ubuntu-latest` | Trabajos 1, 2 y 3 en verde | El trabajo 3 falla: la etiqueta pasó a Ubuntu 26.04 y Playwright 1.56 no la admite | Verificado con la segunda ejecución del pull request del pipeline | Se fijó `ubuntu-24.04` en los cuatro trabajos (commit 53d5a38) |
| DEF-08 | En Monitoreo, el nombre del ambiente aparece cortado | Baja | Entrar como administrador en producción y abrir Monitoreo | Se lee "produccion" completo | La última letra queda cortada en la tarjeta | Abierto | Pendiente: ajustar el tamaño del texto o el ancho de la tarjeta |
