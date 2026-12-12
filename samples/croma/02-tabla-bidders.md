# 2. Muestra Real CROMA — Tabla de Bidders / Proponentes (`/co/secop/bidders-search/v1`)

- **Endpoint CROMA:** `POST https://api.croma.run/co/secop/bidders-search/v1` (1 crédito · Dataset)
- **Cómo se consulta para un proceso:** enviando `{ "process_id": "<id o notice_uid o reference>", "per_page": 100 }`
- **Llave primaria compuesta (PK):** `id` (`<platform>:<process_id>:<bidder_document>`)
- **Llave foránea (FK `N → 1` hacia Procesos):** `process_id` — coincide **exactamente** con el campo `id` de la tabla de Procesos (`processes.id === bidders.process_id`).
- **Comportamiento real verificado en SECOP II:**
  - `bidder_document` viene limpio (solo dígitos, sin puntos ni dígito de verificación), listo para cruzar directo contra `/co/rues/entity-by-nit/v1`, `/co/supersociedades/ownership-search/v1`, `/co/procuraduria/disciplinary-records/v1`, etc. *(Puede venir `null` si licita un consorcio/unión temporal aún sin NIT propio).*
  - En **SECOP II**, `bidders-search` publica quiénes compitieron, mientras que `score`, `awarded` y `contract_number` vienen en `null` (en SECOP I sí vienen poblados; en SECOP II el ganador una vez adjudicado sale en `/co/secop/awards-search/v1`).

## Tabla de Bidders (19 registros reales correspondientes a los procesos activos)

| # | PK `id` | FK `process_id` | `platform` | `bidder` (Razón social / Proponente) | `bidder_document` (NIT/CC) | `bidder_document_type` | `score` | `awarded` | `contract_number` | `published_date` | `year` |
|---:|---|---|---|---|---|---|---|---|---|---|---:|
| 1 | `secop_ii:CO1.REQ.11392754:901257475` | `secop_ii:CO1.REQ.11392754` | `secop_ii` | INGSERVICIOS S.A.S | `901257475` | `null` | `null` | `null` | `null` | `2026-11-18` | 2026 |
| 2 | `secop_ii:CO1.REQ.11392754:900931389` | `secop_ii:CO1.REQ.11392754` | `secop_ii` | ACRE COLOMBIA SAS | `900931389` | `null` | `null` | `null` | `null` | `2026-11-18` | 2026 |
| 3 | `secop_ii:CO1.REQ.11392754:900393949` | `secop_ii:CO1.REQ.11392754` | `secop_ii` | GALILEO INSTRUMENTS SAS | `900393949` | `null` | `null` | `null` | `null` | `2026-11-18` | 2026 |
| 4 | `secop_ii:CO1.REQ.11392754:900142121` | `secop_ii:CO1.REQ.11392754` | `secop_ii` | SEVENCOM SAS | `900142121` | `null` | `null` | `null` | `null` | `2026-11-18` | 2026 |
| 5 | `secop_ii:CO1.REQ.11312845:810005685` | `secop_ii:CO1.REQ.11312845` | `secop_ii` | Corporación Recreando | `810005685` | `null` | `null` | `null` | `null` | `2026-11-04` | 2026 |
| 6 | `secop_ii:CO1.REQ.11312845:900023618` | `secop_ii:CO1.REQ.11312845` | `secop_ii` | CORPORACIÓN PARA EL DESARROLLO SOCIAL Y LA CALIDAD DE VIDA | `900023618` | `null` | `null` | `null` | `null` | `2026-11-04` | 2026 |
| 7 | `secop_ii:CO1.REQ.11312845:900274020` | `secop_ii:CO1.REQ.11312845` | `secop_ii` | FUNCOPAO | `900274020` | `null` | `null` | `null` | `null` | `2026-11-04` | 2026 |
| 8 | `secop_ii:CO1.REQ.11312845:900554030` | `secop_ii:CO1.REQ.11312845` | `secop_ii` | GPS S.A.S | `900554030` | `null` | `null` | `null` | `null` | `2026-11-04` | 2026 |
| 9 | `secop_ii:CO1.REQ.11312845:900944723` | `secop_ii:CO1.REQ.11312845` | `secop_ii` | FUNDACRECER | `900944723` | `null` | `null` | `null` | `null` | `2026-11-04` | 2026 |
| 10 | `secop_ii:CO1.REQ.11312845:901111918` | `secop_ii:CO1.REQ.11312845` | `secop_ii` | FACOMPAZ | `901111918` | `null` | `null` | `null` | `null` | `2026-11-04` | 2026 |
| 11 | `secop_ii:CO1.REQ.11472357:830107125` | `secop_ii:CO1.REQ.11472357` | `secop_ii` | DE&M ORTIZ S.A.S. | `830107125` | `null` | `null` | `null` | `null` | `2026-12-04` | 2026 |
| 12 | `secop_ii:CO1.REQ.11472357:900696448` | `secop_ii:CO1.REQ.11472357` | `secop_ii` | M&P INGENIERIA Y CONSULTORIA S.A.S. | `900696448` | `null` | `null` | `null` | `null` | `2026-12-04` | 2026 |
| 13 | `secop_ii:CO1.REQ.11472357:901326536` | `secop_ii:CO1.REQ.11472357` | `secop_ii` | D.A.M AUTOMATIC S.A.S. | `901326536` | `null` | `null` | `null` | `null` | `2026-12-04` | 2026 |
| 14 | `secop_ii:CO1.REQ.11476145:1112299537` | `secop_ii:CO1.REQ.11476145` | `secop_ii` | EDUAR LEANDRO AGUIRRE | `1112299537` | `null` | `null` | `null` | `null` | `2026-12-04` | 2026 |
| 15 | `secop_ii:CO1.REQ.11476145:901043708` | `secop_ii:CO1.REQ.11476145` | `secop_ii` | PROYECTOS DSG COLOMBIA S.A.S | `901043708` | `null` | `null` | `null` | `null` | `2026-12-04` | 2026 |
| 16 | `secop_ii:CO1.REQ.11476145:901399011` | `secop_ii:CO1.REQ.11476145` | `secop_ii` | MATERIALES Y EQUIPOS EL CAMPEON | `901399011` | `null` | `null` | `null` | `null` | `2026-12-04` | 2026 |
| 17 | `secop_ii:CO1.REQ.11476145:901406206` | `secop_ii:CO1.REQ.11476145` | `secop_ii` | CRR SOLUCIONES INTEGRALES S.A.S | `901406206` | `null` | `null` | `null` | `null` | `2026-12-04` | 2026 |
| 18 | `secop_ii:CO1.REQ.11476145:902100978` | `secop_ii:CO1.REQ.11476145` | `secop_ii` | MANSIÓN DE REYES SAS | `902100978` | `null` | `null` | `null` | `null` | `2026-12-04` | 2026 |
| 19 | `secop_ii:CO1.REQ.11476145:902123812` | `secop_ii:CO1.REQ.11476145` | `secop_ii` | E&G SOLUCIONES INTEGRALES S.A.S. | `902123812` | `null` | `null` | `null` | `null` | `2026-12-04` | 2026 |

## Estructura exacta del JSON crudo que entrega CROMA por cada bidder (11 campos)

```json
{
  "id": "secop_ii:CO1.REQ.11392754:901257475",
  "platform": "secop_ii",
  "process_id": "secop_ii:CO1.REQ.11392754",
  "bidder": "INGSERVICIOS S.A.S",
  "bidder_document": "901257475",
  "bidder_document_type": null,
  "score": null,
  "awarded": null,
  "contract_number": null,
  "published_date": "2026-11-18",
  "year": 2026
}
```
