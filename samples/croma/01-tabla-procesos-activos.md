# 1. Muestra Real CROMA — Tabla de Procesos Activos (`/co/secop/processes-search/v1`)

- **Endpoint CROMA:** `POST https://api.croma.run/co/secop/processes-search/v1` (1 crédito · Dataset unificado SECOP I + II)
- **Marca de actualización del dataset (`as_of`):** `2026-12-12T10:08:31.575Z`
- **Llave primaria (PK) para cruzar con Bidders:** `id` (formato `<platform>:<process_id>`, ej. `secop_ii:CO1.REQ.11392754`)
- **Nota clave sobre procesos activos en SECOP II:**
  - **`status: "Publicado"` + `bid_deadline >= hoy`:** Convocatoria abierta recibiendo ofertas. Mientras no vence `bid_deadline`, los sobres están cerrados por ley y aún tienen **0 bidders públicos**.
  - **`status: "Evaluación"` + `awarded: false`:** Proceso activo aún no adjudicado cuyos sobres ya abrieron; aquí ya aparecen **todos los bidders (`1:N`)**.

## Tabla de Procesos Activos (6 registros reales)

| PK `id` | `notice_uid` | `reference` | `entity` (`entity_nit`) | Dpto / Ciudad | `modality` | Objeto (`name`) | `base_price` (COP) | `status` / `opening_status` | `published_date` → `bid_deadline` | `awarded` | `unique_responding_providers` |
|---|---|---|---|---|---|---|---:|---|---|---|---:|
| `secop_ii:CO1.REQ.11392754` | `CO1.NTC.11246039` | SI-136-2026 | ALCALDIA MUNICIPAL DE MOGOTES (`890205632`) | Santander / Mogotes | Solicitud de información a … | COMPRA DE EQUIPO TECNOLÓGICO TIPO DRON PARA LA IMPLEMENTACIÓN DEL S… | $0 | `Evaluación` / `Abierto` | `2026-11-18` → `2026-11-20` | `false` | **4** |
| `secop_ii:CO1.REQ.11312845` | `CO1.NTC.11169268` | LP-004-2026 (Presentación de ofer… | INSTITUTO DE CULTURA Y TURISMO DE M… (`800250029`) | Caldas / Manizales | Licitación pública | PRESTACIÓN DE SERVICIOS DE OPERACIÓN LOGÍSTICA INTEGRAL; MEDIANTE L… | $840.299.215 | `Evaluación` / `Abierto` | `2026-11-04` → `2026-11-13` | `false` | **6** |
| `secop_ii:CO1.REQ.11472357` | `CO1.NTC.11328937` | MC-SADR-124-2026 | MUNICIPIO DE PUERTO GAITAN (`800079035`) | Meta / Puerto Gaitán | Mínima cuantía | ADQUISICIÓN DE EQUIPOS E INSUMOS PARA LA PTAP DE LA PBA | $113.150.000 | `Evaluación` / `Cerrado` | `2026-12-04` → `2026-12-09` | `false` | **3** |
| `secop_ii:CO1.REQ.11476145` | `CO1.NTC.11329836` | Invitación mínima cuantía 006 de … | Personería Municipal de Bugalagrande (`891900353`) | Valle del Cauca / Bugalagrande | Mínima cuantía | Papelería; mobiliario y artículos | $16.750.000 | `Evaluación` / `Cerrado` | `2026-12-04` → `2026-12-09` | `false` | **6** |
| `secop_ii:CO1.REQ.11490150` | `CO1.NTC.11342184` | LIC-SED-003-2026 (Presentación de… | GOBERNACIÓN DE BOLÍVAR// (`890480059`) | Bolívar / Turbaco | Licitación pública | CONTRATAR LA EJECUCION DEL PROGRAMA DE ALIMENTACION ESCOLAR -PAE I … | $107.416.558.080 | `Publicado` / `Abierto` | `2026-12-07` → `2026-12-16` | `false` | **0** |
| `secop_ii:CO1.REQ.11471645` | `CO1.NTC.11331838` | SMFDS-LP-11-2026 (Presentación de… | GOBERNACIÓN DE RISARALDA** (`891480085`) | Risaralda / Pereira | Licitación pública | EJECUCIÓN DE LA MODALIDAD DE COMPLEMENTACIÓN NUTRICIONAL TIPO REFRI… | $1.499.904.240 | `Publicado` / `Abierto` | `2026-12-04` → `2026-12-16` | `false` | **0** |

## Estructura exacta del JSON crudo que entrega CROMA por cada proceso (59 campos)

```json
{
  "id": "secop_ii:CO1.REQ.11392754",
  "platform": "secop_ii",
  "process_id": "CO1.REQ.11392754",
  "reference": "SI-136-2026",
  "notice_uid": "CO1.NTC.11246039",
  "portfolio_id": "CO1.BDOS.11202223",
  "entity": "ALCALDIA MUNICIPAL DE MOGOTES",
  "entity_nit": "890205632",
  "entity_code": "704330380",
  "entity_level": null,
  "entity_order": "Territorial",
  "entity_department": "Santander",
  "entity_city": "Mogotes",
  "procurement_unit": "ALCALDIA MOGOTES",
  "procurement_unit_city": "Mogotes",
  "sub_unit": null,
  "name": "COMPRA DE EQUIPO TECNOLÓGICO TIPO DRON PARA LA IMPLEMENTACIÓN DEL SISTEMA DE INFORMACIÓN GEOGRÁFICA; VIGILANCIA Y EVALUACIÓN DE AMENAZAS EN LA GESTIÓN DEL RIESGO DE DESASTRES Y EMERGENCIAS",
  "description": "COMPRA DE EQUIPO TECNOLÓGICO TIPO DRON PARA LA IMPLEMENTACIÓN DEL SISTEMA DE INFORMACIÓN GEOGRÁFICA, VIGILANCIA Y EVALUACIÓN DE AMENAZAS EN LA GESTIÓN DEL RIESGO DE DESASTRES Y EMERGENCIAS DEL MUNICIPIO DE MOGOTES, SANTANDER",
  "object_type": null,
  "unspsc_code": "V1.45121500",
  "unspsc_additional": "V125131800, V126111700, V141111900, V145121500",
  "unspsc_segment": null,
  "unspsc_family": null,
  "unspsc_class": null,
  "modality": "Solicitud de información a los Proveedores",
  "modality_justification": "No Defenido",
  "modality_cause": null,
  "regime": null,
  "contract_type": "No Especificado",
  "contract_subtype": null,
  "base_price": 0,
  "awarded_value": 0,
  "currency": null,
  "phase": "Presentación de oferta",
  "status": "Evaluación",
  "status_summary": "Presentación de oferta",
  "opening_status": "Abierto",
  "awarded": false,
  "award_count": null,
  "published_date": "2026-11-18",
  "last_published_date": "2026-11-18",
  "bid_deadline": "2026-11-20",
  "award_date": null,
  "year": 2026,
  "invited_providers": 1660,
  "directly_invited_providers": 0,
  "interested_providers": 0,
  "responses": 4,
  "external_responses": 0,
  "offer_responses": 0,
  "unique_responding_providers": 4,
  "lots": 0,
  "views": 3,
  "provider": null,
  "provider_document": null,
  "provider_department": null,
  "provider_city": null,
  "execution_locations": null,
  "duration": "0",
  "duration_unit": "día(s)",
  "url": "https://community.secop.gov.co/Public/Tendering/OpportunityDetail/Index?noticeUID=CO1.NTC.11246039"
}
```
