# Plan de pruebas de IncidentFlow

> Complete lo que está entre corchetes con los datos de su grupo.

## 1. Objetivos

Comprobar que el sistema cumple RF01 a RF10, las seis reglas de negocio y los requerimientos no funcionales, y encontrar defectos antes de la entrega.

## 2. Alcance

Se prueban la API, la lógica de negocio, la base de datos, la interfaz web, la comunicación entre contenedores y el rendimiento de la consulta del listado. Quedan fuera las pruebas de penetración, la carga superior a 60 usuarios y los navegadores que el grupo no ejecute.

## 3. Funcionalidades evaluadas

Todas las de la columna "Requerimiento" de `casos_de_prueba.csv`. Reglas de negocio: RN1 título obligatorio, RN2 prioridad válida, RN3 una cerrada no se modifica sin reabrirla, RN4 responsable registrado, RN5 resolución no anterior al registro, RN6 solo un administrador elimina.

## 4. Tipos y niveles

| Nivel | Qué comprueba | Técnica | Casos |
| --- | --- | --- | --- |
| Unitario | Reglas de negocio aisladas | Partición de equivalencia, valores límite, negativas | CP-U, CP-N |
| Orientado a objetos | Métodos, estados, interacciones, excepciones | Transición de estados, mocks | CP-O |
| Integración | API, servicios, autorización y PostgreSQL | Ascendente (bottom-up) | CP-I |
| Sistema | Aplicación desplegada en contenedores | Caja negra, HTTP y navegador | CP-S, CP-W |
| Rendimiento | Tiempo de respuesta, throughput y errores | Carga y estrés | CP-P |

**Estrategia de integración:** ascendente. Primero se prueba el dominio, que no depende de nada. Después se unen servicios, repositorios y base real, y al final la API y el frontend. Así un fallo señala la capa que se acaba de agregar. Los mocks se usan solo en las pruebas orientadas a objetos.

## 5. Herramientas

pytest, pytest-cov, Playwright, Apache JMeter, ruff, bandit, shellcheck, Docker Compose y GitHub Actions.

## 6. Responsables

| Actividad | Responsable |
| --- | --- |
| Plan y casos | [Nombre] |
| Unitarias y orientadas a objetos | [Nombre] |
| Integración y sistema | [Nombre] |
| Rendimiento | [Nombre] |
| Registro de defectos y validación | [Nombre] |

## 7. Criterios

**Entrada:** el código está en una rama con pull request, `setup.sh` termina sin errores y `/health` responde 200.

**Salida:** todos los casos están ejecutados, no hay defectos críticos ni altos abiertos, la cobertura es de 80 % o más y el p95 de la prueba de carga es menor que 2 segundos.

## 8. Riesgos

| Riesgo | Probabilidad | Impacto | Respuesta |
| --- | --- | --- | --- |
| Un cambio rompe una regla ya probada | Media | Alto | El pipeline ejecuta todas las pruebas en cada pull request |
| La base de datos se detiene | Baja | Alto | `/health`, logs y simulación de recuperación |
| Una contraseña llega al repositorio | Baja | Alto | `.env` ignorado por Git y generado por `setup.sh` |
| JMeter y la aplicación compiten por el mismo equipo | Alta | Medio | Documentar el equipo y cerrar otros programas |
| Alguien edita una incidencia ajena | Media | Alto | Casos CP-I05 y CP-S04 |

## 9. Gestión de defectos

Cada defecto se registra en `defectos.md` y como issue de GitHub con la etiqueta `bug`. Severidades: crítica (impide usar el sistema o pierde datos), alta (falla una regla o la seguridad), media (función con resultado incorrecto) y baja (formato o texto). Estados: abierto, en corrección, corregido y verificado. Se verifica cuando pasa el caso que lo detectó.
