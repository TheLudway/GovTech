# 3. Muestra Real CROMA — Información Cruzada `1:N` (1 Proceso Activo → Muchos Bidders)

## Regla de cruce entre Backend y Frontend (`1 a muchos`)

```mermaid
erDiagram
    PROCESO_ACTIVO ||--o{ BIDDER : "id = process_id (1 a 0..N)"
    PROCESO_ACTIVO {
        string id PK "Ej: secop_ii:CO1.REQ.11392754"
        string notice_uid "Ej: CO1.NTC.11246039"
        string reference "Ej: SI-136-2026"
        string entity "Entidad compradora"
        string entity_nit "NIT entidad"
        string status "Publicado | Evaluación"
        number base_price "Presupuesto estimado COP"
        string bid_deadline "Fecha cierre ofertas"
        number unique_responding_providers "Conteo reportado"
    }
    BIDDER {
        string id PK "Ej: secop_ii:CO1.REQ.11392754:901257475"
        string process_id FK "Apunta a PROCESO_ACTIVO.id"
        string bidder "Razón social del proponente"
        string bidder_document "NIT/CC limpio para validar en RUES/SIRI/SIBOR/PEP"
        string published_date "yyyy-mm-dd"
    }
```

- **Cardinalidad real:** `1 Proceso Activo → 0..N Bidders` (es un `LEFT JOIN`, no `INNER JOIN`, porque los procesos en `Publicado` cuyo `bid_deadline` aún no vence tienen **0 bidders públicos** hasta la apertura de sobres).
- **Condición exacta de cruce:** `proceso.id === bidder.process_id`.

---

## A. Resumen Maestro `1:N` (Agrupado por Proceso para tarjetas / acordeón en Frontend)

| PK Proceso (`proceso.id`) | Entidad y Referencia | Estado / Cierre | Valor Base | Relación `1:N` | Lista de Bidders asociados (`bidder` · `bidder_document`) |
|---|---|---|---:|---:|---|
| `secop_ii:CO1.REQ.11392754`<br/>(`CO1.NTC.11246039`) | **ALCALDIA MUNICIPAL DE MOGOTES** (`890205632`)<br/>Ref: SI-136-2026 | `Evaluación`<br/>Cierre: `2026-11-20` | $0 | **1 → 4** | 1. **SEVENCOM SAS** (`900142121`)<br/>2. **GALILEO INSTRUMENTS SAS** (`900393949`)<br/>3. **ACRE COLOMBIA SAS** (`900931389`)<br/>4. **INGSERVICIOS S.A.S** (`901257475`) |
| `secop_ii:CO1.REQ.11312845`<br/>(`CO1.NTC.11169268`) | **INSTITUTO DE CULTURA Y TURISMO DE…** (`800250029`)<br/>Ref: LP-004-2026 (Presentación de of… | `Evaluación`<br/>Cierre: `2026-11-13` | $840.299.215 | **1 → 6** | 1. **Corporación Recreando** (`810005685`)<br/>2. **CORPORACIÓN PARA EL DESARROLLO SOCIAL Y LA CALIDAD DE VIDA** (`900023618`)<br/>3. **FUNCOPAO** (`900274020`)<br/>4. **GPS S.A.S** (`900554030`)<br/>5. **FUNDACRECER** (`900944723`)<br/>6. **FACOMPAZ** (`901111918`) |
| `secop_ii:CO1.REQ.11472357`<br/>(`CO1.NTC.11328937`) | **MUNICIPIO DE PUERTO GAITAN** (`800079035`)<br/>Ref: MC-SADR-124-2026 | `Evaluación`<br/>Cierre: `2026-12-09` | $113.150.000 | **1 → 3** | 1. **DE&M ORTIZ S.A.S.** (`830107125`)<br/>2. **M&P INGENIERIA Y CONSULTORIA S.A.S.** (`900696448`)<br/>3. **D.A.M AUTOMATIC S.A.S.** (`901326536`) |
| `secop_ii:CO1.REQ.11476145`<br/>(`CO1.NTC.11329836`) | **Personería Municipal de Bugalagra…** (`891900353`)<br/>Ref: Invitación mínima cuantía 006 d… | `Evaluación`<br/>Cierre: `2026-12-09` | $16.750.000 | **1 → 6** | 1. **EDUAR LEANDRO AGUIRRE** (`1112299537`)<br/>2. **PROYECTOS DSG COLOMBIA S.A.S** (`901043708`)<br/>3. **MATERIALES Y EQUIPOS EL CAMPEON** (`901399011`)<br/>4. **CRR SOLUCIONES INTEGRALES S.A.S** (`901406206`)<br/>5. **MANSIÓN DE REYES SAS** (`902100978`)<br/>6. **E&G SOLUCIONES INTEGRALES S.A.S.** (`902123812`) |
| `secop_ii:CO1.REQ.11490150`<br/>(`CO1.NTC.11342184`) | **GOBERNACIÓN DE BOLÍVAR//** (`890480059`)<br/>Ref: LIC-SED-003-2026 (Presentación … | `Publicado`<br/>Cierre: `2026-12-16` | $107.416.558.080 | **1 → 0** | _0 bidders publicados aún (convocatoria abierta; sobres sellados hasta `2026-12-16`)_ |
| `secop_ii:CO1.REQ.11471645`<br/>(`CO1.NTC.11331838`) | **GOBERNACIÓN DE RISARALDA**** (`891480085`)<br/>Ref: SMFDS-LP-11-2026 (Presentación … | `Publicado`<br/>Cierre: `2026-12-16` | $1.499.904.240 | **1 → 0** | _0 bidders publicados aún (convocatoria abierta; sobres sellados hasta `2026-12-16`)_ |

---

## B. Tabla Relacional Aplanada (`LEFT JOIN`: 1 fila por cada par `Proceso × Bidder`)

Así se ve el resultado plano en SQL / CSV / DataGrid (el mismo `proceso.id` se repite `N` veces, una por cada proponente; y aparece 1 fila con `NULL` cuando tiene 0 bidders):

| FK/PK Proceso (`proceso.id`) | `entity` | `status` | `base_price` | `bid_deadline` | # Bidder en proceso | PK Bidder (`bidder.id`) | `bidder` (Proponente) | `bidder_document` (NIT para RUES/PEP) |
|---|---|---|---:|---|---:|---|---|---|
| `secop_ii:CO1.REQ.11392754` | ALCALDIA MUNICIPAL DE MOGOTES | `Evaluación` | $0 | `2026-11-20` | 1 / 4 | `secop_ii:CO1.REQ.11392754:900142121` | SEVENCOM SAS | `900142121` |
| `secop_ii:CO1.REQ.11392754` | ALCALDIA MUNICIPAL DE MOGOTES | `Evaluación` | $0 | `2026-11-20` | 2 / 4 | `secop_ii:CO1.REQ.11392754:900393949` | GALILEO INSTRUMENTS SAS | `900393949` |
| `secop_ii:CO1.REQ.11392754` | ALCALDIA MUNICIPAL DE MOGOTES | `Evaluación` | $0 | `2026-11-20` | 3 / 4 | `secop_ii:CO1.REQ.11392754:900931389` | ACRE COLOMBIA SAS | `900931389` |
| `secop_ii:CO1.REQ.11392754` | ALCALDIA MUNICIPAL DE MOGOTES | `Evaluación` | $0 | `2026-11-20` | 4 / 4 | `secop_ii:CO1.REQ.11392754:901257475` | INGSERVICIOS S.A.S | `901257475` |
| `secop_ii:CO1.REQ.11312845` | INSTITUTO DE CULTURA Y TURISMO … | `Evaluación` | $840.299.215 | `2026-11-13` | 1 / 6 | `secop_ii:CO1.REQ.11312845:810005685` | Corporación Recreando | `810005685` |
| `secop_ii:CO1.REQ.11312845` | INSTITUTO DE CULTURA Y TURISMO … | `Evaluación` | $840.299.215 | `2026-11-13` | 2 / 6 | `secop_ii:CO1.REQ.11312845:900023618` | CORPORACIÓN PARA EL DESARROLLO SOCIAL Y LA CALIDAD DE VIDA | `900023618` |
| `secop_ii:CO1.REQ.11312845` | INSTITUTO DE CULTURA Y TURISMO … | `Evaluación` | $840.299.215 | `2026-11-13` | 3 / 6 | `secop_ii:CO1.REQ.11312845:900274020` | FUNCOPAO | `900274020` |
| `secop_ii:CO1.REQ.11312845` | INSTITUTO DE CULTURA Y TURISMO … | `Evaluación` | $840.299.215 | `2026-11-13` | 4 / 6 | `secop_ii:CO1.REQ.11312845:900554030` | GPS S.A.S | `900554030` |
| `secop_ii:CO1.REQ.11312845` | INSTITUTO DE CULTURA Y TURISMO … | `Evaluación` | $840.299.215 | `2026-11-13` | 5 / 6 | `secop_ii:CO1.REQ.11312845:900944723` | FUNDACRECER | `900944723` |
| `secop_ii:CO1.REQ.11312845` | INSTITUTO DE CULTURA Y TURISMO … | `Evaluación` | $840.299.215 | `2026-11-13` | 6 / 6 | `secop_ii:CO1.REQ.11312845:901111918` | FACOMPAZ | `901111918` |
| `secop_ii:CO1.REQ.11472357` | MUNICIPIO DE PUERTO GAITAN | `Evaluación` | $113.150.000 | `2026-12-09` | 1 / 3 | `secop_ii:CO1.REQ.11472357:830107125` | DE&M ORTIZ S.A.S. | `830107125` |
| `secop_ii:CO1.REQ.11472357` | MUNICIPIO DE PUERTO GAITAN | `Evaluación` | $113.150.000 | `2026-12-09` | 2 / 3 | `secop_ii:CO1.REQ.11472357:900696448` | M&P INGENIERIA Y CONSULTORIA S.A.S. | `900696448` |
| `secop_ii:CO1.REQ.11472357` | MUNICIPIO DE PUERTO GAITAN | `Evaluación` | $113.150.000 | `2026-12-09` | 3 / 3 | `secop_ii:CO1.REQ.11472357:901326536` | D.A.M AUTOMATIC S.A.S. | `901326536` |
| `secop_ii:CO1.REQ.11476145` | Personería Municipal de Bugalag… | `Evaluación` | $16.750.000 | `2026-12-09` | 1 / 6 | `secop_ii:CO1.REQ.11476145:1112299537` | EDUAR LEANDRO AGUIRRE | `1112299537` |
| `secop_ii:CO1.REQ.11476145` | Personería Municipal de Bugalag… | `Evaluación` | $16.750.000 | `2026-12-09` | 2 / 6 | `secop_ii:CO1.REQ.11476145:901043708` | PROYECTOS DSG COLOMBIA S.A.S | `901043708` |
| `secop_ii:CO1.REQ.11476145` | Personería Municipal de Bugalag… | `Evaluación` | $16.750.000 | `2026-12-09` | 3 / 6 | `secop_ii:CO1.REQ.11476145:901399011` | MATERIALES Y EQUIPOS EL CAMPEON | `901399011` |
| `secop_ii:CO1.REQ.11476145` | Personería Municipal de Bugalag… | `Evaluación` | $16.750.000 | `2026-12-09` | 4 / 6 | `secop_ii:CO1.REQ.11476145:901406206` | CRR SOLUCIONES INTEGRALES S.A.S | `901406206` |
| `secop_ii:CO1.REQ.11476145` | Personería Municipal de Bugalag… | `Evaluación` | $16.750.000 | `2026-12-09` | 5 / 6 | `secop_ii:CO1.REQ.11476145:902100978` | MANSIÓN DE REYES SAS | `902100978` |
| `secop_ii:CO1.REQ.11476145` | Personería Municipal de Bugalag… | `Evaluación` | $16.750.000 | `2026-12-09` | 6 / 6 | `secop_ii:CO1.REQ.11476145:902123812` | E&G SOLUCIONES INTEGRALES S.A.S. | `902123812` |
| `secop_ii:CO1.REQ.11490150` | GOBERNACIÓN DE BOLÍVAR// | `Publicado` | $107.416.558.080 | `2026-12-16` | 0 / 0 | `NULL` | _Sin ofertas públicas aún (sobres sellados)_ | `NULL` |
| `secop_ii:CO1.REQ.11471645` | GOBERNACIÓN DE RISARALDA** | `Publicado` | $1.499.904.240 | `2026-12-16` | 0 / 0 | `NULL` | _Sin ofertas públicas aún (sobres sellados)_ | `NULL` |

---

## C. Contrato JSON Anidado `1:N` sugerido (Backend → Frontend)

```json
[
  {
    "process_pk": "secop_ii:CO1.REQ.11392754",
    "notice_uid": "CO1.NTC.11246039",
    "reference": "SI-136-2026",
    "entity": "ALCALDIA MUNICIPAL DE MOGOTES",
    "entity_nit": "890205632",
    "department": "Santander",
    "city": "Mogotes",
    "modality": "Solicitud de información a los Proveedores",
    "status": "Evaluación",
    "opening_status": "Abierto",
    "base_price": 0,
    "published_date": "2026-11-18",
    "bid_deadline": "2026-11-20",
    "awarded": false,
    "bidders_count": 4,
    "bidders_state": "OFERTAS_ABIERTAS_EN_EVALUACION",
    "bidders": [
      {
        "bidder_pk": "secop_ii:CO1.REQ.11392754:900142121",
        "bidder_name": "SEVENCOM SAS",
        "bidder_document": "900142121"
      },
      {
        "bidder_pk": "secop_ii:CO1.REQ.11392754:900393949",
        "bidder_name": "GALILEO INSTRUMENTS SAS",
        "bidder_document": "900393949"
      },
      {
        "bidder_pk": "secop_ii:CO1.REQ.11392754:900931389",
        "bidder_name": "ACRE COLOMBIA SAS",
        "bidder_document": "900931389"
      },
      {
        "bidder_pk": "secop_ii:CO1.REQ.11392754:901257475",
        "bidder_name": "INGSERVICIOS S.A.S",
        "bidder_document": "901257475"
      }
    ]
  },
  {
    "process_pk": "secop_ii:CO1.REQ.11312845",
    "notice_uid": "CO1.NTC.11169268",
    "reference": "LP-004-2026 (Presentación de oferta)",
    "entity": "INSTITUTO DE CULTURA Y TURISMO DE MANIZALES",
    "entity_nit": "800250029",
    "department": "Caldas",
    "city": "Manizales",
    "modality": "Licitación pública",
    "status": "Evaluación",
    "opening_status": "Abierto",
    "base_price": 840299215,
    "published_date": "2026-11-04",
    "bid_deadline": "2026-11-13",
    "awarded": false,
    "bidders_count": 6,
    "bidders_state": "OFERTAS_ABIERTAS_EN_EVALUACION",
    "bidders": [
      {
        "bidder_pk": "secop_ii:CO1.REQ.11312845:810005685",
        "bidder_name": "Corporación Recreando",
        "bidder_document": "810005685"
      },
      {
        "bidder_pk": "secop_ii:CO1.REQ.11312845:900023618",
        "bidder_name": "CORPORACIÓN PARA EL DESARROLLO SOCIAL Y LA CALIDAD DE VIDA",
        "bidder_document": "900023618"
      },
      {
        "bidder_pk": "secop_ii:CO1.REQ.11312845:900274020",
        "bidder_name": "FUNCOPAO",
        "bidder_document": "900274020"
      },
      {
        "bidder_pk": "secop_ii:CO1.REQ.11312845:900554030",
        "bidder_name": "GPS S.A.S",
        "bidder_document": "900554030"
      },
      {
        "bidder_pk": "secop_ii:CO1.REQ.11312845:900944723",
        "bidder_name": "FUNDACRECER",
        "bidder_document": "900944723"
      },
      {
        "bidder_pk": "secop_ii:CO1.REQ.11312845:901111918",
        "bidder_name": "FACOMPAZ",
        "bidder_document": "901111918"
      }
    ]
  },
  {
    "process_pk": "secop_ii:CO1.REQ.11490150",
    "notice_uid": "CO1.NTC.11342184",
    "reference": "LIC-SED-003-2026 (Presentación de oferta)",
    "entity": "GOBERNACIÓN DE BOLÍVAR//",
    "entity_nit": "890480059",
    "department": "Bolívar",
    "city": "Turbaco",
    "modality": "Licitación pública",
    "status": "Publicado",
    "opening_status": "Abierto",
    "base_price": 107416558080,
    "published_date": "2026-12-07",
    "bid_deadline": "2026-12-16",
    "awarded": false,
    "bidders_count": 0,
    "bidders_state": "SOBRES_SELLADOS_CONVOCATORIA_ABIERTA",
    "bidders": []
  }
]
```
