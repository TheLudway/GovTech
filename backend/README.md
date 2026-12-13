# GovTech Emergency API (FastAPI + uv + Polars + CROMA)

Consume directamente la API de CROMA (`CROMA_API_KEY` en `../.env.local`) sin base de datos para exponer:

1. `GET /api/emergencia/procesos`: listado filtrado, normalizado y clasificado por nivel de relación con la Emergencia con Polars.
2. `GET /api/emergencia/procesos/{proceso_id}`: detalle `1:N` del proceso cruzado con sus `bidders` y enriquecido con control previo en vivo (RUES, SECOP, sanciones y PEP).
3. `POST /api/control-previo/validar` y `GET /api/control-previo/bitacora`: validación de control previo y su bitácora (se mantiene por compatibilidad).
4. `GET /api/bitacora`: bitácora única (Control Previo y plataforma), filtrable por `tipo_evento`, `origen`, `emergencia_id`, `desde`, `hasta`, con `offset`, `limit` y `orden`.
5. `GET /api/bitacora/integridad`: recalcula la cadena SHA-256 y devuelve si está íntegra y la primera entrada alterada.
6. `POST /api/bitacora/eventos`: anexa un evento de la plataforma. El servidor pone `fecha`, `seq` y hash. Los tipos de Control Previo están reservados (422).
7. `POST /api/actores` y `GET /api/actores/{actor_id}`: alta y consulta del perfil institucional de un Actor.
8. `POST /api/actores/{actor_id}/compromisos` y `GET /api/actores/{actor_id}/compromisos`: carga y listado de Compromisos Presupuestales con su documento soporte. En moneda extranjera sin tasa oficial, el compromiso queda `PENDIENTE_TASA` (ADR-0006).
9. `POST /api/actores/compromisos/{compromiso_id}/registrar-tasa`: registra la tasa oficial faltante de un compromiso `PENDIENTE_TASA`.
10. `POST /api/actores/compromisos/{compromiso_id}/aprobar`: verifica el compromiso; requiere un `aprobado_por` distinto de quien lo cargó (ADR-0005), si no, 422.
11. `POST /api/actores/compromisos/{compromiso_id}/rechazar`: rechazo motivado.
12. `GET /api/actores/{actor_id}/saldo`: Saldo Disponible del Actor (compromisos verificados; sin Asignaciones todavía, las reservas activas son 0).
13. `GET /api/actores/bolsa-total?emergencia_id=...`: Bolsa Total vigente de la Emergencia (suma de compromisos verificados).

La bitácora vive en memoria: al reiniciar el backend se pierde. Los Actores y sus Compromisos Presupuestales sí persisten en SQLite (`backend/data/actores.db`, se crea solo al arrancar). Control Previo necesita `CROMA_API_KEY`.

## Ejecución

```bash
cd backend
uv run uvicorn govtech_api.main:app --reload --port 8000
```

Documentación interactiva (Swagger UI): `http://127.0.0.1:8000/docs`
