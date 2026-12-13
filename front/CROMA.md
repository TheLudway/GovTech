# Cómo usar la API de Croma

Referencia local para no tener que consultar la documentación en línea. Resume
<https://docs.usecroma.com> tal como estaba al crear este proyecto. Si algo no cuadra con
lo que responde la API, manda la API: revisa `https://api.croma.run/openapi`.

## Conceptos básicos

| Tema | Detalle |
| - | - |
| URL base | `https://api.croma.run` |
| Método | Todos los endpoints de datos son `POST` (un `GET` devuelve `405`). |
| Cuerpo | JSON, campos en `snake_case`, `Content-Type: application/json`. |
| Autenticación | `Authorization: Bearer croma_live_xxx` |
| Llaves | Se crean en <https://platform.usecroma.com>, dentro de la organización. Solo se muestran una vez. Las llaves personales devuelven `401 personal_api_key_not_allowed`. |
| Respuesta OK | `{ "data": { ... } }` |
| Respuesta error | `{ "error": { "type", "code", "message", "param?", "details?" } }` |
| "Sin resultados" | Nunca es `404`. Es `200` con `found: false` (consulta puntual) o lista vacía (búsqueda). |

> La llave da acceso total a la organización. Nunca debe subirse al
> repositorio. En este front se ingresa en la interfaz (queda en
> `sessionStorage`) o en `front/.env`, que lee el proxy de desarrollo
> (`proxy.conf.mjs`). En producción debe quedarse en un backend.

```bash
curl https://api.croma.run/co/supersociedades/companies-search/v1 \
  -H "Authorization: Bearer $CROMA_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{ "query": "construcciones", "page": 1, "per_page": 20 }'
```

## Tipos de endpoint y costo

| Tipo | Cómo responde | Costo |
| - | - | - |
| **Dataset** | Copia completa de la fuente que Croma mantiene. Responde en milisegundos, sigue funcionando si la fuente está caída. Trae `as_of` (fecha de corte de los datos). | 1 crédito |
| **Live** | Consulta la fuente oficial en el momento. Puede ser lenta o fallar con `502 <fuente>_upstream`. | 10 créditos |
| **Lookup** | Live con caché por clave. Trae `checked_at` y `served_from` (`copy`, `upstream`, `stale`). | Como live |

- El plan gratuito trae 5.000 créditos al mes. Los límites son por organización, no por llave.
- Las respuestas en caché (`X-Cache: HIT`) no gastan créditos.
- Enviar `"cache": false` fuerza una lectura nueva y se cobra.

## Paginación

### Endpoints dataset (Supersociedades, SECOP, etc.)

Request: `page` (empieza en 1) y `per_page` (normalmente 1-100, por defecto 20).

Response:

| Campo | Significado |
| - | - |
| `results[]` | Registros de esta página. |
| `count` | Registros en esta página. |
| `page`, `per_page` | Página y tamaño devueltos. |
| `total` | Total de coincidencias. Puede ser un mínimo si hay tope o el conteo tarda. |
| `total_is_exact` | `false` cuando `total` es un mínimo: seguir paginando aunque se pase de `total_pages`. |
| `total_pages` | Páginas que forma `total`. |

### RUES por nombre (live)

Request: `page` de 1 a 1000, 10 resultados fijos por página, máximo 500
coincidencias (más allá de la página 50 viene vacío).

Response: `entities[]` y un objeto `pagination { total, page_size, total_pages, page }`.
`capped: true` indica que hay más de 500 coincidencias: hay que afinar el nombre.

## Endpoints de empresas en Colombia

### Supersociedades: búsqueda de empresas (el que usa este front)

`POST /co/supersociedades/companies-search/v1`, dataset, 1 crédito.

Empresas que reportan estados financieros a la Superintendencia de Sociedades,
ordenadas de mayor a menor. No incluye bancos ni aseguradoras.

| Campo request | Tipo | Notas |
| - | - | - |
| `query` | string | Palabras contra la razón social. Opcional. |
| `fiscal_year` | int | 2015 en adelante. `0` = último año disponible (defecto). |
| `macrosector` | enum | `agropecuario`, `minero`, `manufactura`, `construccion`, `comercio`, `servicios`, `transporte`, `any` (defecto). |
| `ciiu_code` | string | Sección (`F`), división (`42`) o código completo (`4220`). |
| `department` | string | Ej. `ANTIOQUIA`, `BOGOTA D.C.`. Ignora mayúsculas y tildes. |
| `region` | enum | Región de la Superintendencia. Defecto `any`. |
| `supervision_status` | enum | `inspeccion`, `vigilancia`, `control`, `cancelada`, `exenta`, `nueva`, `camara_de_comercio`, `any`. |
| `min_revenue` | number | Ingresos mínimos en **miles de COP** (`1000000` = mil millones). |
| `include_all_filings` | bool | `false` (defecto): un reporte por empresa y año. |
| `page` / `per_page` | int | Paginación, `per_page` 1-100, defecto 20. |

Campos principales de cada `results[]`:

| Campo | Notas |
| - | - |
| `id`, `filing_id` | Id del reporte y número de radicado. |
| `document_number`, `name` | NIT y razón social. |
| `fiscal_year`, `cutoff_date` | Año y fecha de corte. |
| `statement_type`, `niif_group` | `individual`/`separado`/`consolidado`; `plenas`/`pymes`. |
| `ciiu_code`, `ciiu_section`, `sector`, `macrosector` | Actividad económica. |
| `region`, `department`, `city`, `address`, `latitude`, `longitude` | Domicilio. |
| `supervision_status` | `INSPECCION`, `VIGILANCIA`, `CONTROL`, `CANCELADA`, `EXENTA`. |
| `revenue`, `net_income`, `total_assets`, `total_liabilities`, `total_equity` | **Miles de COP**. Cada uno con su `_previous`. |
| `debt_ratio`, `liquidity`, `roa`, `roe`, `margin` | Fracciones (0.25 = 25 %). |
| `rank_country`, `rank_sector` | Ranking por ingresos. |
| `employees_men`, `employees_women` | Empleados reportados. |
| `insolvency_processes_active` | Procesos de insolvencia activos. |

Otros endpoints de Supersociedades (todos `POST /co/supersociedades/<x>/v1`):

| `<x>` | Tipo | Para qué |
| - | - | - |
| `company` | dataset | Todos los años reportados por una empresa. |
| `shareholders` | live | Accionistas, subsidiarias y directivos por NIT (`document_number`). |
| `ownership-search` | dataset | Empresas donde una cédula/NIT figura como socio o representante (`party_document_number`, `party_role`). |
| `insolvency-processes-search` | dataset | Reorganización o liquidación (`document_number`, `active_only`). |
| `largest-companies-search` | dataset | Las 10.000 más grandes. |
| `supervised-entities-search` | dataset | Todas las supervisadas, hayan o no reportado estados. |

### RUES: registro mercantil

`POST /co/rues/entities-by-name/v1`, live, 10 créditos por página.

| Campo request | Notas |
| - | - |
| `name` | **Obligatorio**, mínimo 3 caracteres. |
| `page` | 1-1000, 10 por página. |
| `cache` | `false` para releer la fuente. |

Cada `entities[]` trae `registry_id`, `nit` (sin dígito de verificación),
`verification_digit`, `name`, `acronym`, `chamber_name`, `registration_number`,
`registration_status` (`ACTIVA`, `CANCELADA`…), `legal_organization`,
`last_renewed_year`, `category` (sociedad, persona natural, establecimiento,
sucursal, agencia) y `detail` (registro completo).

`POST /co/rues/entity-by-nit/v1`, live, 10 créditos. Body:
`{ "document_number": "900654922" }` (NIT sin DV, 4-15 dígitos). Devuelve
`found`, `entity` (incluye `registration_date`, `last_renewal_date`,
`primary_activity`, `secondary_activity`, `ciiu_3`, `ciiu_4`,
`cancellation_date`), `financials[]` (en pesos enteros), `renewals[]`,
`related_parties[]` (representantes legales) y `notices[]` (RUP).

`ACTIVA` solo significa que no está cancelada. Para saber si está al día hay
que mirar `last_renewed_year` (la renovación vence el 31 de marzo).

### Otros útiles para el reto

| Endpoint | Tipo | Body mínimo |
| - | - | - |
| `/co/secop/profile/v1` | dataset | `{ "document": "900195855" }` |
| `/co/secop/contracts-search/v1` | dataset | `{ "query": "kit alimentario", "department": "Chocó" }` |
| `/co/secop/sanctions-search/v1` | dataset | `{ "provider_document": "900195855" }` |
| `/co/procuraduria/disciplinary-records/v1` | live, async | `{ "document_type": "NIT", "document_number": "900195855" }` |
| `/co/contraloria/fiscal-records/v1` | live | `{ "document_type": "CC", "document_number": "1234567890" }` |
| `/co/contaduria/state-delinquent-debtors/v1` | live, async | `{ "document_number": "900195855" }` |
| `/co/funcion-publica-pep/person/v1` | dataset | `{ "document_number": "1234567890" }` |
| `/co/dian/electronic-document/v1` | live, async | `{ "cufe": "...", "document_number": "900123456" }` |

## Errores

Decidir por el código HTTP y por `error.code`, nunca por el texto.

| Status | `code` | Qué hacer |
| - | - | - |
| 400 | `invalid_param` | Revisar `param` y `details.issues`. |
| 400 | `too_many_results` | Afinar filtros. |
| 401 | `invalid_api_key` / `personal_api_key_not_allowed` | Llave ausente, inválida o personal. |
| 402 | `plan_limit_reached` / `member_limit_reached` | Sin créditos este mes. |
| 403 | `source_not_allowed` | El admin no dio acceso a esa fuente. |
| 404 | `endpoint_not_found` / `job_not_found` | Ruta o job inexistente. |
| 405 | `method_not_allowed` | Usar `POST`. |
| 410 | `endpoint_retired` | Ver el header `Link` para el sucesor. |
| 429 | `rate_limited` | Esperar `Retry-After` segundos. |
| 5xx | `<fuente>_upstream` | La fuente oficial falló. Reintentar con backoff. |
| 500 | `internal_error` | Error de Croma. Reportar con `X-Request-Id`. |

Según ADR 0004, si la fuente falla el resultado queda **pendiente**; nunca se
reemplaza en silencio por datos simulados.

## Consultas asíncronas (fuentes lentas)

Algunos endpoints live (Procuraduría, Policía, Contaduría, DIAN, RUNT…) corren
como jobs. Por defecto la petición espera hasta 55 s y responde `200`.

| Modo | Se envía | Se recibe |
| - | - | - |
| Esperar (defecto) | nada, o `Prefer: wait=N` (máx. 55) | `200 { data }` o `202` si no terminó |
| Polling | `Prefer: wait=0` | `202` y luego `GET /jobs/:id` hasta terminar |
| Callback | `callback_url` (HTTPS público) en el body | `202` y Croma hace `POST` a la URL |

El `202` trae `{ job: { id, status, status_url, ... }, data: null, error: null }`.
Estados: `queued`, `running` (seguir), `completed` (leer `data`), `failed`,
`canceled`, `expired`. Respetar `Retry-After` al hacer polling (600/min).

## Headers útiles

| Header | Significado |
| - | - |
| `X-RateLimit-Remaining` | Créditos restantes. No siempre viene. |
| `X-RateLimit-Reset` | Cuándo se reinicia la ventana. |
| `X-Cache` | `HIT` (gratis) o `MISS`. |
| `X-Request-Id` | Id para soporte. |
| `Idempotency-Key` (request) | Opcional, para correlacionar reintentos. Todas las consultas son idempotentes. |

## Fuentes

- Índice: <https://docs.usecroma.com/llms.txt> (añadir `.md` a cualquier página)
- OpenAPI: <https://api.croma.run/openapi>
- Catálogo de endpoints: <https://api.croma.run/catalog>
- MCP: `https://api.croma.run/mcp`
