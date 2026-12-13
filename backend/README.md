# GovTech Emergency API (FastAPI + uv + Polars + CROMA)

Consume directamente la API de CROMA (`CROMA_API_KEY` en `../.env.local`) sin base de datos para exponer:

1. `GET /api/emergencia/procesos`: listado filtrado, normalizado y clasificado por nivel de relación con la Emergencia con Polars.
2. `GET /api/emergencia/procesos/{proceso_id}`: detalle `1:N` del proceso cruzado con sus `bidders` y enriquecido con control previo en vivo (RUES, SECOP, sanciones y PEP).

## Ejecución

```bash
cd backend
uv run uvicorn govtech_api.main:app --reload --port 8000
```

Documentación interactiva (Swagger UI): `http://127.0.0.1:8000/docs`
