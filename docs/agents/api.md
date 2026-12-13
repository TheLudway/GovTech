# Backend API (`backend/src/govtech_api`)

Reference for agents extending the FastAPI service. `backend/README.md` has the run
command and the endpoint list; Swagger UI (`/docs`) has the exact request/response
schema for each one. This file holds what neither confesses: the gotchas that cost a
live-data investigation to find the first time.

## Three state shapes coexist — know which one you're extending

Most of the backend still has no persistence layer, but Actores (#24) introduced the
first real one. Mixing these up breaks tests or silently loses data on restart:

- **Process listing and bidder enrichment** (`classifier.py`, `bidders_enrichment.py`):
  fully stateless. Every request hits the CROMA API directly (`CROMA_API_KEY` in
  `.env.local`); every call re-fetches and re-derives from CROMA, nothing survives
  between requests.
- **Control previo** (`control_previo.py`, `ControlPrevioService`): in-memory, but only
  for the lifetime of the Python process. Validaciones, políticas de tope and the
  Bitácora Auditable live in plain dicts/lists on the service instance, memoized once
  per `create_app()` call. Restarting the server wipes it; each `create_app()` in a
  test gets its own isolated instance (this is why tests can run in parallel without
  fixtures resetting state).
- **Actores y Compromiso Presupuestal** (`actores.py`, `ActorRepository`/`ActorService`):
  real persistence via SQLite, because the ticket explicitly required it ("no en
  memoria del proceso"). `ActorRepository.conectar(path)` opens the connection and
  creates its tables; `create_app(actor_db_path=...)` wires it, defaulting to
  `:memory:` (tests stay isolated the same way Control Previo's tests do, just via an
  ephemeral SQLite connection instead of a fresh dict) while the production
  entrypoint at the bottom of `main.py` passes a real file path
  (`backend/data/actores.db`, gitignored). If a future module needs the same kind of
  real persistence, follow this shape rather than reinventing a fourth one.
- **Rubros y Topes** (`rubros.py`, `RubroRepository`/`RubroService`, #26): same SQLite
  shape as Actores, but its Tope/Cupo Disponible/estado are never persisted — they're
  recomputed on every read from the stored `porcentaje_pb`/`asignado` against the
  *live* Bolsa Total, fetched through an injected `obtener_bolsa_total: Callable[[str],
  int]` that `create_app()` wires to `ActorService.obtener_bolsa_total(...)`. This is
  the first cross-module live read between two SQLite-backed services; if a future
  module needs exactly one value from another service, inject a narrow callable like
  this one rather than reaching into the other service's repository directly.
- **Asignación con cupo** (`asignaciones.py`, `AsignacionService`, #27): an
  **orchestrator**, not a one-value read. It calls several methods on each of three
  collaborators (`ActorService.obtener_saldo_disponible`/`reservar_saldo`/
  `liberar_saldo`, `RubroService.obtener_rubro`/`ajustar_asignado`/
  `sugerir_reasignacion`, `ControlPrevioService.obtener_validacion`/
  `registrar_asignacion_acumulada_emergencia`), so the narrow-callable shape above
  doesn't fit: `create_app()` injects the three `resolve_X_service` callables directly
  (`Callable[[], XService]`) and `AsignacionService` calls whatever it needs on the
  resolved instance. Follow this "orchestrator" shape when a module genuinely needs
  multiple operations across several collaborators; reach for the single narrow
  callable only when it needs exactly one value, like Rubros does.
- **Cuadre Permanente** (`cuadre.py`, `CuadreService`, #29): a **read-only
  orchestrator** — the same `resolve_X_service` injection as Asignación (here across
  Asignación, Rubro and Factura), but it only ever reads from its collaborators, never
  mutates them, and never persists its own result (the Cuadre itself is recomputed
  fresh on every call, like Rubro's Tope/Cupo). Only the exception to an Alerta
  Preventiva is persisted (`ExcepcionCuadreRepository`). Follow this shape for a
  future module that aggregates several already-live services into one read, without
  writing back to any of them. Known tradeoff, accepted for this prototype's scale:
  `evaluar_cuadre_rubro` evaluates every Asignación of a Rubro in a loop, so each one
  re-scans its own collaborators and appends its own Bitácora entry — an O(n) fan-out
  per dashboard read, not a single batched query. Revisit if a Rubro's Asignación
  count ever makes that loop slow.
- A `ValueError` that needs to carry structured data into its HTTP response (not just
  a message) defines `to_detail() -> dict[str, object]` — `api_errors.ejecutar_servicio()`
  detects it via `isinstance(exc, _ErrorConDetalle)` and uses it instead of `str(exc)`.
  `asignaciones.py`'s `CupoInsuficienteError` (carries `sugerencias_reasignacion`) is
  the first example; follow it instead of hand-rolling a second `try/except` in a
  route, which would duplicate `ejecutar_servicio()`'s KeyError/ValueError mapping.

## CROMA only ever gives you one page — and it truncates silently

`search_processes` takes `sort: "recent" | "oldest" | "value_desc" | "value_asc"` and
`per_page`, but there is no working offset/cursor param. CROMA reports a `total` far
larger than what it returns (e.g. `total: 1000`, `len(results): 100`), and the slice
you get is always anchored to one end of that sort.

Concretely: with the default `sort="recent"`, you only ever see the most recent
`per_page` matches. If you need results from near the start of the Emergencia
(`FECHA_SISMO = 2026-08-10`) — including any date-range filter with a `fecha_desde`/
`fecha_hasta` close to that date — querying with `sort="recent"` returns **zero**
results even though CROMA has hundreds that match, because the matching rows were
truncated off the page before your filter ever runs.

The rule any new date-aware filter must follow: when the filter implies you want an
older slice, request CROMA with `sort="oldest"` and anchor `from_date` to the earliest
date the filter cares about. `listar_procesos_emergencia` in `main.py` already does
this (`hay_filtro_fecha` branch) — extend that branch, don't add a second one.

## The emergency-relevance heuristic is for the default sweep, not for explicit search

`evaluar_proceso_emergencia` scores every row against "does this text look like
emergency-related SECOP contracting" and discards anything below threshold
(`nivel="DESCARTADO"`), out of `construir_listado_con_polars` by default. That
heuristic exists to make the zero-query seed sweep (`CONSULTAS_SEMILLA_EMERGENCIA`)
return something plausible without the user asking for anything specific.

It also silently nukes genuine keyword search: querying `busqueda=potabilizadora`
against live CROMA returns ~40 raw matches, and the heuristic alone discards all but
one of them, because most don't happen to mention "sismo" or another anchor term in
the title.

When the user explicitly names what they want (`busqueda` is set), relevance scoring
must stop being a filter and become a label: pass `incluir_no_relevantes=True` to
`construir_listado_con_polars`, which keeps every row and downgrades `DESCARTADO` to
`POR_CONFIRMAR` instead of dropping it. Any new "the user asked for X directly"
parameter should follow the same rule — the heuristic only gets to exclude rows when
nobody asked for them by name.

## Testing convention: red before green, `FakeCromaGateway`, both checks required

Every behavior change starts with a failing test against `FakeCromaGateway`
(`tests/test_emergencia_procesos.py`, `tests/test_proceso_detalle_bidders.py`) before
touching the implementation — confirm RED, then make it GREEN. `FakeCromaGateway`
takes per-source dicts keyed by query/document/NIT, including `Exception` instances to
simulate a source failure per ADR-0004.

A change isn't done until both pass:

```bash
cd backend
uv run pytest tests/ -q
uv run mypy
```

`mypy` runs in `strict` mode (`pyproject.toml`) — untyped `Any` leaks across a public
function signature will fail it even if pytest is green.

## Where the business rules live

The domain pointer in the root `AGENTS.md` (`GLOSSARY.md`, `docs/adr/`) applies here
too. The ADRs with direct code counterparts in this backend:

- **ADR-0004** (verificación externa y falla de fuentes) → the `fallo_fuente` /
  `estado_fuentes` / `verificaciones` handling in `bidders_enrichment.py`.
- **ADR-0007** (reglas operativas de validación de proveedores) → `control_previo.py`
  in full (régimen, trayectoria, Tope Individual).
- **ADR-0002** (bitácora auditable de solo anexado) → `bitacora.py`.

If you change behavior that touches one of these, check the ADR still describes it
accurately — update the ADR in the same change rather than letting it drift.
