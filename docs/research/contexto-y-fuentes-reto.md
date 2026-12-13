# Investigación de Fuentes Primarias: Reto «Gasto de la emergencia con control previo»

> **Propósito:** Consolidar en un solo documento verificable las reglas del hackathon, el contexto real y jurídico de la emergencia de agosto de 2026 en Colombia, el catálogo exacto de endpoints de **CROMA** (`api.croma.run`) y **Datos Abiertos (`datos.gov.co`)**, y las especificaciones técnicas oficiales (DIAN, RUES, RUB, SECOP, OCHA 3W/4W) necesarias para diseñar e implementar el prototipo.

---

## 1. Reglas, tiempos y herramientas oficiales del Hackathon

**Fuentes primarias:**
- Portal oficial del evento: <https://hack.usecroma.com/>
- Especificación oficial del reto: <https://hack.usecroma.com/retos/gasto-de-la-emergencia> (`/md`)

### Datos clave de entrega y evaluación
- **Cierre de entregas:** Domingo **13 de diciembre de 2026 a las 9:50 a. m.** (hora de Bogotá, COT). Se permite una entrega por equipo (hasta 4 integrantes), actualizable hasta la hora de cierre.
- **Track 03 — Reconstrucción:** Propuesto por **PNUD · SIGOB**, patrocinado junto con **ClickHouse**.
- **Jurado del reto:** Tomás Orozco (PNUD · SIGOB) y Juan Esteban Uribe Vásquez (Head of GovTech, ETB).
- **Entregables requeridos:**
  1. **Video (obligatorio):** Enlace con pitch + demo funcional (idealmente **1 a 1,5 minutos**) mostrando el ciclo completo: proveedor validado → rubro con tope (%) → asignación con cupo dinámico → factura y recibido → alerta cuando algo no cuadra.
  2. **Publicación pública (obligatoria):** Post en LinkedIn o X etiquetando a **Croma** y **Colombia Tech**.
  3. **Repositorio en GitHub (opcional pero recomendado):** `https://github.com/TheLudway/GovTech`.
  4. **Documentos de apoyo (opcional):** Arquitectura, presentación o capturas.

### Perks / Herramientas patrocinadas útiles para este reto
| Herramienta | Beneficio en el hackathon | Uso estratégico en nuestro prototipo | Fuente |
|---|---|---|---|
| **CROMA** | Plan **Croma Hobby** activo para participantes (entrando con el correo de registro en `platform.usecroma.com`). | **Capa principal de datos públicos en vivo:** validación real de empresas en **RUES**, facturas electrónicas en **DIAN (por CUFE)**, contratos/precios/sanciones en **SECOP I y II**, accionistas en **Supersociedades**, antecedentes en **Contraloría/Procuraduría/Policía** y **PEP**. | <https://hack.usecroma.com/> · <https://docs.usecroma.com/> |
| **TypeSafe AI** | Créditos con código promocional del evento (`console.typesafe.ai`). | Clasificación / decisiones tipadas con confianza calibrada (p. ej. evaluar coherencia entre CIIU del proveedor y objeto de la factura/asignación). | <https://hack.usecroma.com/> |
| **ClickHouse / MotherDuck** | USD 400 en ClickHouse Cloud (sponsor directo del Track Reconstrucción) / MotherDuck gratis. | Analítica en tiempo real para el tablero de cuadre permanente y benchmarks históricos de precios SECOP. | <https://hack.usecroma.com/> |
| **Claude / LLMs** | Créditos de Claude Community. | Extracción estructurada (OCR/LLM → JSON) de documentos soporte (CDP, cartas de donación, RUT, certificados, facturas PDF/XML y actas de recibido). | <https://hack.usecroma.com/> |

---

## 2. Contexto real de Colombia (2026) detrás del reto

El reto no es un caso ficticio: está basado en la emergencia real del **sismo del 10 de agosto de 2026** y en hallazgos publicados días antes del hackathon.

### Cronología normativa y fáctica verificada
1. **Sismo del 10 de agosto de 2026:** Terremoto de magnitud 7,4 con epicentro en San José del Palmar (Chocó).
2. **Decretos 1261 (19 ago 2026) y 1348 (31 ago 2026):** Declaratoria y alcance territorial del **Estado de Emergencia Económica, Social y Ecológica** cubriendo **16 departamentos**.
   - *Fuente primaria:* Presidencia de la República — Normativa (<https://dapre.presidencia.gov.co/normativa/normativa/DECRETO%20No.%201379%20DEL%209%20DE%20SEPTIEMBRE%20DE%202026.pdf>).
3. **Decreto Legislativo 1379 del 9 de septiembre de 2026 y Manual de Contratación en Fiducoldex:** Crea el **Fondo Milagro**, un patrimonio autónomo constituido por el Ministerio de Hacienda y administrado por **Fiducoldex (NIT `800.178.148-8`)** bajo régimen de derecho privado para financiar asistencia humanitaria, rehabilitación, reconstrucción y reactivación económica, sujeto a vigilancia fiscal de la Contraloría General de la República sobre sus recursos públicos. Su primer desembolso/adición al PGN se hizo mediante el **Decreto 1488 del 6 de octubre de 2026** por **$624.656 millones COP** (y posteriormente se aprobaron **$2,7 billones** públicos concentrados 77 % en vivienda, salud, educación e infraestructura y 23 % en sector productivo).
   - *Fuentes primarias:*
     - Secretaría del Senado (<http://www.secretariasenado.gov.co/senado/basedoc/decreto_1379_2026.html>)
     - Presidencia (<https://www.presidencia.gov.co/prensa/Paginas/Gobierno-crea-el-Fondo-Milagro-para-atender-y-reconstruir-territorios-260910.aspx>)
     - **Manual Oficial de Contratación del Fondo Milagro — Fiducoldex (PDF):** <https://fiducoldex.com.co/sites/default/files/pdf/3.%20Manual%20de%20contratacio%CC%81n.pdf>
     - Distribución sectorial de recursos del Fondo Milagro y separación respecto de donaciones privadas: <https://www.portafolio.co/economia/infraestructura/yo-no-voy-a-usar-la-plata-para-las-donaciones-gerente-del-fondo-milagro-explica-en-que-usara-los-2-7-billones-507079> y <https://www.larepublica.co/economia/minhacienda-contrato-a-fiducoldex-para-administrar-recursos-de-la-reconstruccion-4498322>
4. **Plan de Acción Específico (PAE) aprobado en octubre de 2026 y separación real de donaciones privadas/ONG:** Estima necesidades totales de financiación por **$58,29 billones COP**. Además, el propio Gobierno y la gerencia del Fondo Milagro confirmaron que **más de $1 billón COP en aportes del sector privado, fundaciones y organizaciones** **no ingresan al Fondo Milagro**, sino que los administran y ejecutan directamente los privados por fuera de los sistemas estatales.
   - *Fuentes primarias:*
     - **PAE Nacional Sismo 10 de agosto de 2026 — UNGRD (PDF):** <https://portal.gestiondelriesgo.gov.co/pae/Documents/PAE-SISMO-2026.pdf>
     - Separación entre Fondo Milagro y >$1 billón en donaciones privadas/fundaciones: <https://m.elcolombiano.com/colombia/fondo-milagro-gobierno-detalla-recursos-reconstruccion-terremoto-IA43341922> y <https://www.infobae.com/colombia/2026/10/26/abelardo-de-la-espriella-respondio-las-criticas-al-manejo-del-fondo-milagro-y-las-donaciones-privadas-para-la-reconstruccion-tras-el-terremoto-absolutamente-claro>
     - Falta de trazabilidad de giros ($624.656 millones entre Cuenta Única Nacional y Fiducoldex — Observatorio Fiscal U. Javeriana): <https://www.infobae.com/colombia/2026/11/22/advierten-falta-de-datos-para-conocer-la-destinacion-de-recursos-del-fondo-milagro-no-se-sabe-cuanto-ha-llegado-a-los-territorios-segun-observatorio-fiscal>
5. **Informes 3.º (9 nov 2026) y 4.º (10 dic 2026) de «Transparencia Reconstruye» (Transparencia por Colombia):**
   - Examinaron la contratación en SECOP y TVEC entre el 11 de agosto y el 7 de diciembre de 2026: identificaron **1.871 contratos** en **130 municipios de 13 departamentos**, de los cuales el **84 % fueron por contratación directa** y **sin un identificador único de la emergencia** en SECOP.
   - Alertaron que el portal oficial `fondomilagro.co` seguía sin publicar contratos derivados en SECOP, que su manual permitía rezagos de hasta 20 días en publicidad contractual y que en los reportes de avance (ej. apenas 33 viviendas entregadas frente a 2.700 proyectadas para diciembre) no había trazabilidad pública de ubicación exacta, recursos invertidos ni beneficiarios.
   - *Fuentes:* Tercer Informe Transparencia por Colombia (<https://transparenciacolombia.org.co/wp-content/uploads/2026/11/20261109-Reporte-3-Transparencia-Reconstruye_TpC-compressed.pdf>), Portal Fondo Milagro (<https://fondomilagro.co>), cobertura del 4.º Informe del 10 de diciembre de 2026 (<https://www.portafolio.co/economia/gobierno/fondo-milagro-bajo-la-lupa-advierten-vacios-de-informacion-y-control-sobre-los-recursos-de-la-reconstruccion-508059>).
6. **Vigilancia fiscal existente (Resolución 0075 de 2026 CGR):** Plan especial de seguimiento con analítica y alertas tempranas, pero de carácter **no vinculante** (detecta cuando el compromiso o giro ya ocurrió, no bloquea previamente).

---

## 3. CROMA (`api.croma.run`): Integración real con datos públicos de Gobierno

**Fuentes primarias:**
- Documentación oficial: <https://docs.usecroma.com/llms.txt>
- Skill oficial para agentes: <https://usecroma.com/.well-known/agent-skills/croma-api/SKILL.md>
- Esquema OpenAPI 3.1: <https://api.croma.run/openapi> (también en <https://usecroma.com/openapi.json>)
- Servidor MCP: `https://api.croma.run/mcp` (<https://docs.usecroma.com/es/mcp-server>)

### Hallazgo estratégico clave para el jurado
El enunciado en `RETO.md` señala:
> *"Verificación de facturas electrónicas ante la DIAN (por CUFE) y consulta de empresas en el RUES: existen como servicios web de consulta, pero no admiten integración automática libre. En el prototipo deben simularse."*

Gracias a **CROMA** (patrocinador del hackathon), **existen endpoints REST y herramientas MCP reales y unificados para las 6 piezas del reto**, eliminando incluso la necesidad de consultar portales externos aislados: **Contaduría CHIP**, **SIGEP II**, **Banco de la República (TRM y divisas)**, **GLEIF global (cooperantes internacionales)**, **RUES en vivo**, **DIAN Factura Electrónica por CUFE en vivo**, **SECOP I y II (contratos, procesos abiertos, proponentes/bidders, adiciones, PAA y sanciones)**, **DANE / TerriData (1.122 municipios DIVIPOLA)**, **Supersociedades**, **Contraloría**, **Procuraduría**, **BDME**, **PEP**, **RNDC / RUNT (transporte y manifiestos de carga)**, **INVIMA / ReTHUS** y **COPNIA / CPNAA / Rama Judicial / SAMAI**.

**Política de integración y fallas de fuente (alineada con ADR-0004):**
- Todas las llamadas a CROMA se ejecutan **del lado del servidor** usando `CROMA_API_KEY` (nunca expuesta al navegador) y registran `{ metodo, fuente, fecha, resultadoOriginal }` con sello de tiempo (`as_of` / `checked_at`).
- Conforme a **ADR-0004**, si una fuente externa falla, expira o no devuelve coincidencia verificable, el estado permanece **`PENDIENTE`** hasta que la fuente responda o el `Coordinador` registre una verificación manual con evidencia oficial; **nunca** se reemplaza silenciosamente una falla real por una aprobación simulada. Los datos sintéticos se reservan exclusivamente para casos de demostración explícitamente etiquetados como tales.

### Convenciones técnicas de la API de CROMA
- **Base URL REST:** `https://api.croma.run`
- **Método y formato:** Todos los endpoints son **`POST`** con `Content-Type: application/json` y campos en `snake_case`.
- **Autenticación:** `Authorization: Bearer $CROMA_API_KEY` (llave de organización con formato `croma_live_...` generada en <https://platform.usecroma.com>; las llaves personales devuelven `401 personal_api_key_not_allowed`).
- **Sobre de respuesta:**
  - Éxito: `{ "data": { ... } }` (si un documento no tiene registros en la fuente, devuelve HTTP `200` con `"found": false`, lo cual es una respuesta válida, no un error).
  - Error: `{ "error": { "type", "code", "message" } }` (`400 invalid_param`, `401 invalid_api_key`, `429 rate_limited`, `502 <source>_upstream`).
  - Fuentes lentas (ej. Contraloría, DIAN): pueden responder `202` con `status_url` o mantenerse en línea enviando el header `Prefer: wait=30` (sobre MCP siempre esperan en línea automáticamente).
- **Costos en créditos:** Consultas sobre **Datasets** (CHIP, SIGEP II, BanRep TRM, GLEIF, SECOP búsquedas, DANE, Supersociedades, INVIMA, RNDC empresas, PEP) cuestan **1 crédito** y responden en milisegundos; consultas **Live** (RUES por NIT, DIAN por CUFE, Contraloría, Procuraduría, RNDC manifiestos/vehículos, Rama Judicial, COPNIA) cuestan **10 créditos** (el plan gratuito incluye 5.000 créditos/mes).

### Catálogo completo de endpoints de CROMA mapeados a las 6 piezas del reto

#### A. Validación Institucional de Actores y Tasas Oficiales de Cambio (Pieza 1)

| Qué valida en la Pieza 1 | Endpoint CROMA (`POST https://api.croma.run...`) | `operationId` / MCP (Costo) | Payload mínimo | Campos clave verificados en `data` |
|---|---|---|---|---|
| **Entidad pública por NIT exacto (Contaduría CHIP)** | `/co/contaduria-chip/entities-search/v1` | `contaduria_chip_entities_search` *(Dataset · 1 cr)* | `{"tax_id": "891680080"}` | `entities[]`: `entity_code`, `name`, `tax_id`, `tax_id_check_digit`, `department`, `municipality`, `status` (`active`), `sector`, `nature`. |
| **Perfil institucional estatal, código DANE/CUIN y representante legal (SIGEP II)** | `/co/sigep/entities-search/v1` | `sigep_entities_search` *(Dataset · 1 cr)* | `{"query": "San Jose del Palmar"}` | `results[]`: `nit`, `verification_digit`, `status` (`ACTIVA`), `government_order`, `legal_nature`, `dane_code` (`27660`), `cuin_code`, `legal_representative` *(alcalde/director)*, `email`, coordenadas. |
| **Verificación de servidores públicos / ordenadores (SIGEP II)** | `/co/sigep/servants-search/v1` | `sigep_servants_search` *(Dataset · 1 cr)* | `{"query": "Nombre", "entity_code": "1041"}` | Directorio oficial de servidores públicos y contratistas vinculados a la entidad estatal. |
| **Estados contables/presupuestales públicos (CHIP y PAA SECOP)** | `/co/contaduria-chip/statements-search/v1` · `/report-index/v1` · `/co/secop/plans-search/v1` | `contaduria_chip_statements_search` *(1 cr)* · `contaduria_chip_report_index` *(10 cr)* · `secop_plans_search` *(1 cr)* | `{"entity_code": "216027660", "year": 2025}` / `{"query": "Alcaldia", "year": 2026}` | Reportes contables y presupuestales oficiales ante la Contaduría y presupuesto total anunciado en el Plan Anual de Adquisiciones. |
| **Actor privado, ONG / fundación o fiduciaria (RUES + Supersociedades)** | `/co/rues/entity-by-nit/v1` · `/co/supersociedades/company/v1` · `/financial-statements/v1` | `rues_entity_by_nit` *(10 cr)* · `supersociedades_company` *(1 cr)* · `supersociedades_financial_statements` *(1 cr)* | `{"document_number": "800178148"}` | Existencia legal (`ACTIVA`), antigüedad, renovación, representantes legales en RUES y respaldo patrimonial en estados financieros reportados. |
| **Cooperante internacional u organización extranjera (GLEIF Global)** | `/global/gleif/entities-search/v1` · `/global/gleif/entity/v1` | `gleif_entities_search` *(Dataset · 1 cr)* · `gleif_entity` *(Dataset · 1 cr)* | `{"query": "Red Cross"}` o `{"lei": "4EDKCQ2ZCBIECQ6VUQ69"}` | Registro mundial LEI (3,4 M de organizaciones): `lei`, `legal_name`, jurisdicción, estado activo y matriz/filiales (`relationships-search`). |
| **TRM oficial `COP/USD` y tasas oficiales de divisas (`EUR`, +14 monedas — ADR-0006)** | `/co/banrep/series/v1` *(catálogo en `/co/banrep/series-search/v1`)* | `banrep_series` *(Dataset · 1 cr)* | `{"series_code": "1", "from_date": "2026-12-12", "to_date": "2026-12-12"}` | Serie `"1"`: **TRM oficial Superfinanciera (`COP/USD`)** diaria (incluye fines de semana y festivos vigentes). Serie `"30"`: **`COP/EUR` Tasa media** (Res. Externa 1/2018 BanRep), más `GBP`, `CAD`, `CHF`, `JPY`, `CNY`, etc. |
| **Integridad de representantes / funcionarios (PEP y BDME)** | `/co/funcion-publica-pep/person/v1` · `/co/contaduria/state-delinquent-debtors/v1` | `funcion_publica_pep_person` *(1 cr)* · `contaduria_state_delinquent_debtors` *(Live/Dataset)* | `{"document_number": "1234567890"}` | Condición PEP / familiares expuestos (+ `/declarations-search/v1`) y mora vigente con el Estado en el BDME. |

#### B. Línea Base Territorial DIVIPOLA y Priorización de Necesidades (Piezas 2 y 4 — 3W/4W)

| Qué aporta | Endpoint CROMA | `operationId` / MCP (Costo) | Payload mínimo | Campos clave |
|---|---|---|---|---|
| **Catálogo oficial de los 1.122 municipios DIVIPOLA, población y vivienda** | `/co/dane/census-municipalities/v1` | `dane_census_municipalities` *(Dataset · 1 cr)* | `{"territory_code": "27660"}` o `{"query": "San Jose del Palmar"}` | Código DANE DIVIPOLA de 5 dígitos, población, hogares y déficit habitacional (CNPV DANE). |
| **Pobreza multidimensional municipal (IPM) e indicadores DNP TerriData** | `/co/dane/municipal-ipm/v1` · `/co/terridata/series/v1` | `dane_municipal_ipm` *(1 cr)* · `terridata_series` *(1 cr)* | `{"territory_code": "27660"}` | Incidencia de pobreza multidimensional (total, cabecera, centros poblados/rural disperso) y series sectoriales de agua, salud y vivienda para validar prioridades del PAE. |

#### C. Validación Integral de Proveedores, Idoneidad Profesional y Litigios (Pieza 3)

| Qué valida en el reto | Endpoint CROMA (`POST https://api.croma.run...`) | `operationId` / MCP (Costo) | Payload mínimo | Campos clave en `data` |
|---|---|---|---|---|
| **Existencia legal, antigüedad, renovación, CIIU y representantes legales (RUES)** | `/co/rues/entity-by-nit/v1` | `rues_entity_by_nit` *(Live · 10 cr)* | `{"document_number": "900654922"}` *(NIT sin DV)* | `found`, `entity.name`, `entity.registration_status` (`ACTIVA`/`CANCELADA`), `entity.registration_date` *(detecta empresas creadas tras el sismo)*, `entity.last_renewed_year`, `entity.primary_activity`, `entity.secondary_activity`, `entity.ciiu_3`, `entity.ciiu_4` *(detecta actividad atípica)*, `financials[]`, `related_parties[]`. |
| **Accionistas / Beneficiarios declarados y composición societaria** | `/co/supersociedades/shareholders/v1` | `supersociedades_shareholders` *(Dataset · 1 cr)* | `{"document_number": "900249127"}` | `shareholders[]` (`name`, `document_number`, `participation_pct`), `foreign_investors[]`, `subsidiaries[]`, `officers[]`. |
| **Cruce inverso de vinculados (empresas con mismos dueños / colusión)** | `/co/supersociedades/ownership-search/v1` | `supersociedades_ownership_search` *(Dataset · 1 cr)* | `{"party_document_number": "79123456", "party_role": "any"}` | `results[]`: todas las sociedades donde esa cédula/NIT figura como accionista, representante, contador o revisor fiscal. |
| **Insolvencia / Liquidación** | `/co/supersociedades/insolvency-processes-search/v1` | `supersociedades_insolvency_processes_search` *(Dataset · 1 cr)* | `{"document_number": "900249127", "active_only": true}` | `results[]` (`process`: `REORGANIZACION`, `LIQUIDACION JUDICIAL`, `active`). |
| **Registro de proveedores y experiencia previa en SECOP I + II** | `/co/secop/profile/v1` · `/co/secop/suppliers-search/v1` | `secop_profile` *(1 cr)* · `secop_suppliers_search` *(1 cr)* | `{"document": "900195855"}` | Conteo exacto `as_contractor.contracts`, `largest_contracts[]`, cuenta activa en SECOP II y categorías UNSPSC. |
| **Multas y sanciones contractuales en SECOP** | `/co/secop/sanctions-search/v1` | `secop_sanctions_search` *(Dataset · 1 cr)* | `{"provider_document": "900195855"}` | `results[]`: entidad sancionadora, resolución, contrato, valor COP y fecha de firmeza. |
| **Antecedentes disciplinarios e inhabilidades (Procuraduría SIRI)** | `/co/procuraduria/disciplinary-records/v1` | `procuraduria_disciplinary_records` *(Live · 10 cr)* | `{"document_type": "NIT", "document_number": "900195855"}` | `has_records` (`false` = limpio), `status`, `records[]` (sanciones e inhabilidades). |
| **Responsabilidad fiscal (Contraloría SIBOR)** | `/co/contraloria/fiscal-records/v1` | `contraloria_fiscal_records` *(Live · 10 cr)* | `{"document_type": "CC", "document_number": "1234567890"}` | `is_fiscal_responsible` (`false` = limpio), `verification_code`, `records[]`. |
| **Deudores Morosos del Estado (Contaduría BDME)** | `/co/contaduria/state-delinquent-debtors/v1` | `contaduria_state_delinquent_debtors` | `{"document_number": "900195855"}` | Reportes vigentes de mora con entidades estatales. |
| **Conflicto de interés / Personas Expuestas Políticamente (PEP)** | `/co/funcion-publica-pep/person/v1` | `funcion_publica_pep_person` *(Dataset · 1 cr)* | `{"document_number": "1234567890"}` | `exposed_now`, `related_to_exposed_now`, `positions[]`, `related_to[]`. |
| **Litigios judiciales y contencioso-administrativos activos** | `/co/rama-judicial/cases-by-document/v1` · `/co/samai/processes/v1` | `rama_judicial_cases_by_document` *(10 cr)* · `samai_processes` *(10 cr)* | `{"document_number": "900195855"}` / `{"query": "900195855"}` | Procesos judiciales ordinarios y demandas administrativas ante Consejo de Estado / Tribunales. |
| **Idoneidad profesional sectorial (Ingeniería, Arquitectura, Salud, Contaduría)** | `/co/copnia/professional/v1` · `/co/cpnaa/professional/v1` · `/co/rethus/health-professional/v1` · `/co/jcc/accountant/v1` | `copnia_professional` · `cpnaa_professional` · `rethus_health_professional` · `jcc_accountant` | `{"document_number": "79123456"}` | Matrícula profesional vigente y ausencia de sanciones para interventores, ingenieros de obra, arquitectos, personal médico y contadores. |

#### D. Procesos Abiertos, Proponentes (Bidders), Sobrecostos y Adiciones en SECOP (Pieza 4)

- **`POST /co/secop/processes-search/v1`** (`secop_processes_search`, **1 crédito** Dataset):
  - Consulta todos los procesos de SECOP I y II. Para **convocatorias abiertas**, filtrar `platform: "secop_ii"`, `status: "Publicado"` (o `"Convocado"` en SECOP I), modalidad competitiva (`"Licitación pública"`, `"Selección abreviada"`, `"Mínima cuantía"`) y verificar en la respuesta `opening_status === "Abierto"` y `bid_deadline >= fecha_actual`. Para procesos con ofertas ya abiertas pero aún no adjudicados, filtrar `status: "Evaluación"`.
- **`POST /co/secop/bidders-search/v1`** (`secop_bidders_search`, **1 crédito** Dataset):
  - Devuelve **todos los proponentes (ganadores y perdedores)** que presentaron oferta en un proceso (`process_id`: acepta `CO1.NTC.*`, `CO1.BDOS.*`, `secop_ii:CO1.REQ.*` o número de referencia) o todos los procesos en los que ha licitado un NIT (`bidder_document`). *(Nota verificada en vivo: mientras `bid_deadline` sigue en el futuro, las ofertas están selladas; al pasar a `"Evaluación"` o vencer el cierre, expone los NIT de todos los oferentes, permitiendo cruzarlos contra Supersociedades/PEP/SIRI/SIBOR antes de adjudicar).*
- **`POST /co/secop/contracts-search/v1`** (`secop_contracts_search`, **1 crédito** Dataset) y **`POST /co/secop/contract/v1`** (`secop_contract`, **10 créditos** Live):
  - Referencia histórica unificada SECOP I + II (`value`, `value_with_additions`, `invoiced_value`, `paid_value`, filtros por `query`, `unspsc_code`, `department`, `modality`, `contract_type`, `provider_document`, `legal_rep_document`) y detalle en vivo de ítems entregados (`execution_items[]`: `unit`, `awarded_quantity`, `received_quantity`).
- **`POST /co/secop/awards-search/v1`** (`secop_awards_search`, **1 crédito**) y **`POST /co/secop/modifications-search/v1`** (`secop_modifications_search`, **1 crédito**):
  - Adjudicaciones por proveedor y búsqueda de **adiciones y prórrogas post-firma** (`added_value`, `added_days`) para detectar contratos inflados después de adjudicados.
- **`POST /co/secop/documents/v1`** y **`/document/v1`** (Live 10 créditos):
  - Lista y extrae el texto de pliegos, estudios previos, actas y adendas publicados en un proceso de SECOP II.

#### E. Verificación de Facturas DIAN, Transporte de Carga (Anti-Carrotanques) e Insumos INVIMA (Piezas 5 y 6)

- **`POST /co/dian/electronic-document/v1`** (`dian_electronic_document`, **10 créditos** Live):
  - Consulta directamente el registro público de la DIAN por `cufe` + `document_number` (NIT sin DV de emisor o receptor) sin requerir sesión del contribuyente.
  - Devuelve `found`, `document_type`, `issuer` (`{ nit, name }`), `recipient` (`{ nit, name }`), `total`, `taxes`, `validations[]` y `events[]` RADIAN (`030` Acuse de recibo, `032` **Recibo del bien o prestación del servicio**, `033` Aceptación expresa).
- **Control físico de transporte y entrega en terreno (`RNDC` Ministerio de Transporte + `RUNT`):**
  - **`POST /co/rndc/transport-company/v1`** (`rndc_transport_company`, **1 crédito** Dataset): verifica por `nit` si el transportador de carga está habilitado y activo.
  - **`POST /co/rndc/vehicle/v1`** y **`POST /co/rndc/manifests/v1`** (**10 créditos** Live, por `plate`) + **`POST /co/runt/vehicle-history-by-plate/v1`**: verifican la existencia real del camión/carrotanque y los **manifiestos electrónicos de carga** despachados hacia el municipio de la emergencia antes de dar por buena una entrega logística.
- **Control sanitario de medicamentos e insumos médicos (`INVIMA`):**
  - **`POST /co/invima/registrations-search/v1`** (`invima_registrations_search`, **1 crédito** Dataset) y **`POST /co/invima/medicines-search/v1`** (`invima_medicines_search`, **1 crédito** Dataset): validan que medicamentos, dispositivos médicos o alimentos facturados en el Rubro de Salud tengan registro sanitario / código CUM vigente.
- **Monitoreo continuo (`POST /monitors`):**
  - Permite programar vigilancias automáticas en CROMA sobre sanciones, procesos o reportes nuevos de los actores y proveedores inscritos.

---

## 4. Datos Abiertos (`datos.gov.co` — Socrata SODA API) como respaldo directo

**Fuente primaria verificada en vivo:** Portal de Datos Abiertos del Estado Colombiano (<https://www.datos.gov.co/>), operado con API Socrata SODA v2.1 (sin llave obligatoria para volumen moderado; soporta `X-App-Token` opcional para mayor cuota).

### Datasets principales de Colombia Compra Eficiente
| Conjunto de datos | ID `4x4` | Endpoint JSON | Granularidad |
|---|---|---|---|
| **SECOP II - Contratos Electrónicos** | `jbjy-vk9h` | `https://www.datos.gov.co/resource/jbjy-vk9h.json` | 1 fila = 1 contrato firmado en SECOP II |
| **SECOP II - Procesos de Contratación** | `p6dx-8zbt` | `https://www.datos.gov.co/resource/p6dx-8zbt.json` | 1 fila = 1 proceso / adjudicación |
| **SECOP II - Proponentes por Proceso** | `hgi6-6wh3` | `https://www.datos.gov.co/resource/hgi6-6wh3.json` | 1 fila = 1 oferta presentada |
| **SECOP Integrado (SECOP I + II)** | `rpmr-utcd` | `https://www.datos.gov.co/resource/rpmr-utcd.json` | Consolidado histórico |

### Esquema real verificado de `jbjy-vk9h` (probado con `GET ?$limit=1`)
Columnas clave devueltas por el endpoint oficial:
- **Entidad:** `nombre_entidad`, `nit_entidad`, `departamento`, `ciudad`, `orden`, `entidad_centralizada`.
- **Contrato y categoría:** `id_contrato` (`CO1.PCCNTR.*`), `proceso_de_compra` (`CO1.BDOS.*`), `referencia_del_contrato`, `estado_contrato`, `codigo_de_categoria_principal` (formato `V1.<8 dígitos UNSPSC>`, ej. `V1.81101512`), `tipo_de_contrato`, `modalidad_de_contratacion`, `justificacion_modalidad_de`, `objeto_del_contrato`, `descripcion_del_proceso`.
- **Proveedor y representante:** `tipodocproveedor`, `documento_proveedor`, `proveedor_adjudicado`, `es_pyme`, `es_grupo`, `nombre_representante_legal`, `identificaci_n_representante_legal`.
- **Valores (llegan como strings numéricos en COP):** `valor_del_contrato`, `valor_facturado`, `valor_pagado`, `valor_pendiente_de_pago`, `valor_pendiente_de_ejecucion`, `valor_de_pago_adelantado`, `origen_de_los_recursos`, `destino_gasto`.
- **Fechas (ISO 8601):** `fecha_de_firma`, `fecha_de_inicio_del_contrato`, `fecha_de_fin_del_contrato`, `dias_adicionados`, `ultima_actualizacion`.

### Ejemplos de consultas SoQL listas para usar
1. **Contratos recientes de una categoría UNSPSC o palabra clave (para comparar precios):**
   ```
   https://www.datos.gov.co/resource/jbjy-vk9h.json?$where=upper(objeto_del_contrato)%20like%20%27%25CARROTANQUE%25%27%20AND%20fecha_de_firma%20%3E%20%272024-01-01%27&$order=fecha_de_firma%20DESC&$limit=25
   ```
2. **Historial de contratos de un proveedor por NIT:**
   ```
   https://www.datos.gov.co/resource/jbjy-vk9h.json?documento_proveedor=900195855&$order=fecha_de_firma%20DESC&$limit=50
   ```
*(Nota técnica: en `datos.gov.co` los NIT a veces aparecen con o sin dígito de verificación y los montos vienen como texto; **CROMA** ya normaliza ambas cosas automáticamente en `/co/secop/contracts-search/v1`, por lo que CROMA debe ser la vía primaria y `datos.gov.co` el fallback sin API key).*

---

## 5. Especificaciones técnicas de documentos colombianos (Extracción IA y Simuladores)

Para extraer datos con IA sin digitación manual y validar reglas con rigor jurídico-técnico:

### 5.1 Factura Electrónica de Venta y CUFE (DIAN Anexo Técnico v1.9)
- **Fuente normativa:** Resolución DIAN 000165 de 2023 — Anexo Técnico de Factura Electrónica de Venta versión 1.9 (§11.2 y §11.7). Catálogo público: <https://catalogo-vpfe.dian.gov.co/User/SearchDocument>.
- **Formato del CUFE:** Cadena hexadecimal de exactamente **96 caracteres** resultante de aplicar **`SHA-384`** a la concatenación ordenada de:
  `NumFac + FecFac + HorFac + ValFac + CodImp1 (01=IVA) + ValImp1 + CodImp2 (04=INC) + ValImp2 + CodImp3 (03=ICA) + ValImp3 + ValTot + NitOFE + NumAdq + ClTec + TipoAmbiente`
- **URL del Código QR oficial en PDFs:** `https://catalogo-vpfe.dian.gov.co/document/searchqr?documentkey=<CUFE>`
- **Tipos de documento relevantes en emergencia (`document_type_code`):**
  - `01`: Factura electrónica de venta (estándar UBL 2.1).
  - `05`: **Documento soporte en adquisiciones efectuadas a sujetos no obligados a expedir factura de venta** (usa **CUDS** en vez de CUFE; fundamental cuando se contrata o compra localmente en municipios afectados a personas naturales/campesinos no facturadores electrónicos).
  - `91` / `92`: Nota crédito / Nota débito (ajustan el valor neto facturado en el cuadre).
- **Reglas antifraude de control sobre facturas (Piezas 5 y 6):**
  1. **Unicidad global de CUFE/CUDS** (y de tupla `nit_emisor + prefijo + numero`) en toda la plataforma → bloquea que la misma factura se cobre a dos actores distintos (ej. a una Alcaldía y a una ONG).
  2. **Identidad de partes:** `issuer.nit == proveedor_asignado.nit` y `recipient.nit == actor_asignacion.nit`.
  3. **Tope financiero estricto:** `suma_facturas_asignacion <= monto_asignado` y `total_asignado_rubro <= tope_actual_rubro`.
  4. **Cruce de precios unitarios (IA + SECOP):** comparar `lines[].unit_price` contra mediana/percentil de contratos similares en SECOP / catálogo de precios de referencia.
  5. **Cruce con Acta/Constancia de Recibido:** no habilitar estado "Listo para giro" hasta que exista constancia de recibido cuyas cantidades recibidas cuadren con las líneas facturadas (y opcionalmente evento `032` en DIAN).

### 5.2 Validación de NIT (Módulo 11 DIAN), RUT, CIIU y Beneficiarios Finales (RUB)
- **Dígito de verificación del NIT (Algoritmo Módulo 11 DIAN):**
  - Multiplicar los dígitos del NIT de derecha a izquierda por la serie de primos `[3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71]`, calcular `residuo = suma % 11`; si `residuo` es `0` o `1`, `DV = residuo`, de lo contrario `DV = 11 - residuo`. Permite detectar NITs mal extraídos o falsificados al instante.
- **Códigos CIIU Rev. 4 A.C. (DANE) vs. Rubros de Emergencia:**
  - El RUT (casillas 46–50) y el RUES (`primary_activity`, `secondary_activity`, `ciiu_3`, `ciiu_4`) registran códigos de 4 dígitos (ej. `4111`/`4290` Construcción de obras civiles, `4631` Comercio al por mayor de productos alimenticios, `3600` Captación, tratamiento y distribución de agua, `4645` Comercio de productos farmacéuticos y medicinales).
  - **Regla de Proveedor Atípico:** Si ninguno de los códigos CIIU del proveedor guarda relación semántica o sectorial con el rubro/UNSPSC de la asignación, o si `fecha_actual - registration_date < umbral_dias` (p. ej. empresa creada después del sismo del `2026-08-10` intentando contratar montos altos), el sistema bloquea o dispara alerta crítica antes de asignar.
- **Regla de Inscripción Tardía (del propio `RETO.md`):**
  - La inscripción permanece abierta durante toda la emergencia para incluir comercio local de la zona afectada, pero el sistema calcula un **`monto_maximo_contratacion` escalonado** según: (a) momento de inscripción (pre-emergencia vs. tardía durante la emergencia), (b) antigüedad mercantil en RUES (`registration_date`) y (c) experiencia verificada en SECOP.
- **Registro Único de Beneficiarios Finales — RUB (Ley 2155 de 2021 / Resolución DIAN 000164 de 2021):**
  - **Nota de viabilidad importante:** Por ley tributaria, el RUB ante la DIAN es **reservado** (solo accesible al propio contribuyente y a organismos de inspección/control como DIAN, Contraloría, Fiscalía, UIAF; no es un dato abierto).
  - Por eso en la inscripción (Pieza 3) el proveedor aporta **declaración firmada / certificado de composición accionaria (personas naturales con ≥ 5 % de capital/votos o control efectivo)**, la IA extrae sus cédulas, y el sistema las cruza automáticamente vía CROMA contra:
    1. Supersociedades (`shareholders` y `ownership-search`) para corroborar coherencia y detectar **colusión / empresas con los mismos dueños** contratando en el mismo rubro.
    2. Función Pública **PEP** (`funcion_publica_pep_person`), **Contraloría SIBOR** y **Procuraduría SIRI**.

---

## 6. Marco Normativo y Estándar Humanitario OCHA 3W/4W

### Normas de referencia exigidas en `RETO.md`
1. **Ley 1523 de 2012 (Política Nacional de Gestión del Riesgo de Desastres):**
   - *Fuente primaria:* Secretaría del Senado (<http://www.secretariasenado.gov.co/senado/basedoc/ley_1523_2012.html>).
   - **Art. 55–59:** Declaratoria de situación de desastre o calamidad pública.
   - **Art. 61:** **Plan de Acción Específico (PAE)** para la recuperación, de obligatorio cumplimiento por todas las entidades públicas y privadas que participen, coordinado por la UNGRD o el consejo territorial. *(Nuestros «Rubros y Topes %» materializan digitalmente las líneas del PAE).*
   - **Art. 66:** Régimen especial de contratación: permite que contratos celebrados por entidades estatales o por el Fondo Nacional de Gestión del Riesgo / patrimonios autónomos (Fiducoldex / Fondo Milagro) se sometan a **requisitos y formalidades de contratación entre particulares (derecho privado)**, sin perjuicio del control fiscal. *Esto explica por qué el 84 % de contratos son directos y por qué hace falta una capa de control previo antes del compromiso.*
2. **Ley 1581 de 2012 (Protección de Datos Personales) y Ley 1712 de 2014 (Transparencia):**
   - *Fuente primaria:* Secretaría del Senado (<http://www.secretariasenado.gov.co/senado/basedoc/ley_1581_2012.html>).
   - Los datos de personas jurídicas (NIT, razón social, CIIU, matrícula mercantil, contratos estatales y valores) son de naturaleza **pública**.
   - Los datos personales de personas naturales (beneficiarios finales declarados, teléfonos/direcciones privadas, beneficiarios damnificados) son **semiprivados o privados**: la plataforma debe recolectar autorización de tratamiento al inscribirse, mostrar en vistas públicas únicamente datos públicos o enmascarados (`CC 79.***.123`), y reservar el detalle completo para los roles de Coordinador y Organismos de Control con trazabilidad de acceso.

### Estándar OCHA 3W / 4W para evitar duplicidad geográfica (Deseable técnico)
- **Fuente primaria:** UN OCHA — *3W / 4W Operational Presence Standard* (<https://humanitarianaction.info/> / Humanitarian Data Exchange HDX Colombia <https://data.humdata.org/group/col>).
- Para cumplir el deseable de `RETO.md` (*"saber qué entidad atiende qué necesidad en qué municipio, para que dos actores no compren lo mismo para el mismo lugar"*), cada **Asignación (Pieza 4)** debe incluir las 4 dimensiones mínimas estandarizadas:
  1. **Who (Quién):** `actor_id` (Entidad pública, Fondo Milagro, ONG, empresa privada).
  2. **What (Qué):** `rubro_id` + categoría `unspsc_code` / tipo de bien o servicio + cantidad y unidad.
  3. **Where (Dónde):** Código **DIVIPOLA (DANE)** de 5 dígitos del municipio destino (ej. `27660` = San José del Palmar, Chocó; primeros 2 dígitos `27` = Departamento del Chocó) y opcionalmente corregimiento/albergue.
  4. **When (Cuándo):** Ventana de entrega esperada (`fecha_entrega_estimada`) y estado (`Asignado`, `Facturado`, `Recibido en terreno`).
- **Regla de alerta geográfica:** Antes de confirmar una asignación, si otro actor ya registró una asignación activa del **mismo rubro / categoría UNSPSC en el mismo código DIVIPOLA municipal** dentro de una ventana cercana, el sistema muestra una **alerta preventiva de posible duplicidad territorial (3W/4W)** indicando qué actor ya está cubriendo esa necesidad allí, permitiendo coordinar antes de comprometer el dinero.
