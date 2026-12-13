# Chroma DB Design for GovTech Hackathon 2026
## "Gasto de la emergencia con control previo"

---

## 1. Overview

This design proposes a Chroma DB configuration to support semantic search and validation logic for the hackathon challenge: **"poner en una misma plataforma el gasto de la emergencia con reglas que se verifican antes de asignar recursos"**.

The system integrates:
- `challenge-text-chunks.json` — 21 text chunks (questions, criteria, metrics, system pieces, contexts)
- `challenge-structure.json` — All structured data (key figures, evaluation criteria, system pieces, data sources, APIs, etc.)
- Patterns from `chroma-labs/ventanilla` and `chroma-chat-template` (retrieval-augmented generation patterns)

---

## 2. Collection Schema

### Collection Name: `govtech_emergency_spending`

Each document (chunk or structured entity) stored in Chroma will have the following fields:

| Field | Type | Description |
|------|------|-------------|
| `id` | `string` | Unique identifier (matches chunk `id` or entity key) |
| `text` | `string` | Full text content (for embedding) |
| `source` | `string` | Origin file: `challenge-text-chunks.json` or `challenge-structure.json` |
| `category` | `string` | `question`, `statistics`, `context`, `criterion`, `metric`, `system_component`, `current_systems`, `data_sources`, `api_integrations`, `innovation_context`, `constraints`, `legal`, `deliverables` |
| `criterion_name` | `string` | *Nullable*: Name of evaluation criterion (if category = `criterion`) |
| `criterion_weight` | `number` | *Nullable*: Weight percentage (if category = `criterion`) |
| `criterion_meaning` | `string` | *Nullable*: Meaning/description of criterion |
| `system_piece_id` | `integer` | *Nullable*: 1-6, referring to the 6 system pieces |
| `system_piece_title` | `string` | *Nullable*: Title of the system piece |
| `system_piece_description` | `string` | *Nullable*: Description of the system piece |
| `metric_name` | `string` | *Nullable*: Metric name (if category = `metric`) |
| `metric_hoy` | `string` | *Nullable*: Current state description |
| `metric_meta` | `string` | *Nullable*: Target/meta state |
| `figure_key` | `string` | *Nullable*: Key like `financiacion_necesaria`, `departamentos_cubiertos`, etc. |
| `figure_value` | `string` | *Nullable*: Value of the key figure |
| `api_name` | `string` | *Nullable*: API name (if category = `api_integrations`) |
| `api_description` | `string` | *Nullable*: Description of the API |
| `innovation_section` | `string` | *Nullable*: Section name (e.g., `lo_que_existe`, `lagunas`) |
| `innovation_content` | `string` | *Nullable*: Content within the innovation section |
| `viability_constraint` | `string` | *Nullable*: Constraint key (e.g., `datos_personales`, `no_sustituye`) |
| `viability_content` | `string` | *Nullable*: Content of the constraint |
| `law_name` | `string` | *Nullable*: Law name (if category = `legal`) |
| `pitch_deliverable` | `string` | *Nullable*: Pitch deliverable type |
| `metadata` | `jsonb` | Free-form metadata for any additional tags/flags |

### Index Strategy

- **Primary index**: `vector` on `text` field (for semantic search)
- **Secondary indexes (metadata filters)**:
  - `category`
  - `criterion_name`
  - `system_piece_id`
  - `figure_key`
  - `api_name`
  - `innovation_section`

---

## 3. Embeddings Definition

### What text to embed

The embedding model (e.g., `all-MiniLM-L6-v2` or `sentence-transformers`) will embed the **`text`** field of each document. The `text` content is derived as follows:

#### For chunks from `challenge-text-chunks.json`:
- The full `text` field of each chunk (already normalized in the JSON)
- Example: `"Pregunta del reto: ¿Cómo poner en una misma plataforma el gasto de la emergencia de todos los actores, con reglas que se verifican antes de asignar recursos y no solo después?"`

#### For structured data from `challenge-structure.json`:
- Generated "natural language" summaries from the structured fields
- Example for `evaluation_criteria`:
  ```
  "Criterio Impacto público con peso 30 por ciento. Significado: Demuestra que una compra con sobrecosto, un proveedor atípico o una factura duplicada se detiene antes de girar el dinero, y que el cuadre por rubro se ve al instante."
  ```
- Example for `system_pieces`:
  ```
  "Pieza 1 Actores registrados: Perfil institucional roles y presupuesto comprometido con respaldo verificable obligatorio para recursos públicos voluntario para privados."
  ```
- Example for `key_figures`:
  ```
  "Figura financiacion_necesaria valor $58.29 billones 16 departamentos cubiertos 84 por ciento contratos directos más de 1 billón compromisos privados."
  ```

#### Hybrid approach
- For **semantic search** (finding related chunks/criteria): embed the user's query phrase against the `text` field.
- For **filtering**: use the `metadata` or dedicated fields (`category`, `criterion_name`, `system_piece_id`) to narrow results.

---

## 4. Metadata Structure for Semantic Search

Metadata enables filtered retrieval. The structure supports the following query patterns:

### Example metadata object for a document:

```json
{
  "category": "criterion",
  "criterion_name": "Impacto público",
  "criterion_weight": 30,
  "criterion_meaning": "Demuestra que una compra con sobrecosto, un proveedor atípico o una factura duplicada se detiene antes de girar el dinero, y que el cuadre por rubro se ve al instante.",
  "system_piece_id": 6,
  "system_piece_title": "Cuadre permanente",
  "figure_key": null,
  "api_name": null,
  "innovation_section": null,
  "viability_constraint": null,
  "law_name": null,
  "pitch_deliverable": null
}
```

### Metadata for system pieces:

```json
{
  "category": "system_component",
  "system_piece_id": 1,
  "system_piece_title": "Actores registrados",
  "system_piece_description": "Perfil institucional roles y presupuesto comprometido con respaldo verificable obligatorio para recursos públicos voluntario para privados.",
  "category_metadata": "system"
}
```

### Metadata for key figures:

```json
{
  "category": "statistics",
  "figure_key": "financiacion_necesaria",
  "figure_value": "$58,29 billones",
  "category_metadata": "key_figures"
}
```

---

## 5. Query Patterns for Each of the 5 Evaluation Criteria

Each criterion can be targeted with specific Chroma queries (where `query_text` is the user's query, and metadata filters narrow the search):

### 5.1 Impacto público (weight: 30%)

**Goal**: Find documents that demonstrate early stopping of overcosts, atypical suppliers, duplicate invoices, and instant rubro cuadre.

```json
{
  "query_text": "sobrecosto proveedor atípico factura duplicada cuadre rubro detener antes de girar dinero",
  "n_results": 5,
  "where": {
    "category": "criterion",
    "criterion_name": "Impacto público"
  }
}
```

**Expected results**: Chunks `criteria_impacto_publico`, `context_main`, and related system piece `Cuadre permanente` (id=6).

---

### 5.2 Solución técnica (weight: 25%)

**Goal**: Find how the dynamic cupo is recalculated, what happens when a rubro exceeds its tope.

```json
{
  "query_text": "cupo porcentaje total cambia recalcular rubro encima tope bloquear",
  "n_results": 5,
  "where": {
    "category": "criterion",
    "criterion_name": "Solución técnica"
  }
}
```

**Expected results**: `criteria_sol_tec`, `seis_piezas_4` (Asignación con cupo), `seis_piezas_2` (Rubros y topes).

---

### 5.3 Innovación (weight: 20%)

**Goal**: Find validation-before-assignment patterns, dashboard showing executed spending, rules preventing out-of-agreement spending.

```json
{
  "query_text": "validar antes de asignar tablero mostrar ejecutado impedir gastar fuera de lo acordado",
  "n_results": 5,
  "where": {
    "category": "criterion",
    "criterion_name": "Innovación"
  }
}
```

**Expected results**: `criteria_innovacion`, `innovation_context`, `seis_piezas_1` through `seis_piezas_6`.

---

### 5.4 Viabilidad (weight: 15%)

**Goal**: Find SECOP/RUES/Dian complementation, auditability of topes changes, agile reasignment, open supplier inscription.

```json
{
  "query_text": "SECOP RUES DIAN complementar auditoria registro topes reasignacion agil inscripción proveedores abierta",
  "n_results": 5,
  "where": {
    "category": "criterion",
    "criterion_name": "Viabilidad"
  }
}
```

**Expected results**: `criteria_viabilidad`, `viability_constraints_1`, `reference_laws`, `apis_integracion`.

---

### 5.5 Pitch (weight: 10%)

**Goal**: Find the complete cycle: validated supplier, rubro with tope, assignment, invoice, received, alert when something doesn't add up.

```json
{
  "query_text": "ciclo completo proveedor validado rubro tope asignación factura recibido alerta algo no cuadra",
  "n_results": 5,
  "where": {
    "category": "criterion",
    "criterion_name": "Pitch"
  }
}
```

**Expected results**: `criteria_pitch`, `pitch_entregables`, `seis_piezas_1` through `seis_piezas_6`, `metricas_exito_1`, `metricas_exito_2`.

---

## 6. Sample Semantic Search Queries

These queries demonstrate useful searches the application would support:

| Query | Purpose | Expected Top Results |
|------|---------|----------------------|
| `"¿Cómo poner en una misma plataforma el gasto de la emergencia?"` | General question from the challenge | `context_main`, `challenge_question`, `innovation_context` |
| `"factura electrónica DIAN verificable"` | Validation of invoices | `seis_piezas_5`, `apis_integracion`, `criteria_impacto_publico` |
| `"proveedor validado RUT experiencia antecedentes"` | Supplier validation | `seis_piezas_3`, `data_sources`, `viability_constraints_1` |
| `"rubro tope cupo dinámico recalcular"` | Dynamic cupo management | `criteria_sol_tec`, `seis_piezas_2`, `seis_piezas_4` |
| `"alerta algo no cuadra factura asignado"` | Anomaly detection | `seis_piezas_6`, `criteria_impacto_publico`, `metricas_exito_1` |
| `"100 por ciento gasto registrado proveedor validado"` | Success metrics | `metricas_exito_1`, `criteria_pitch`, `system_pieces` |
| `"tiempo ejecutado rubro frente total comprometido"` | Execution timing | `metricas_exito_2`, `context_main`, `key_figures` |
| `"Ley 1523 de 2012 contratar bajo derecho privado"` | Legal framework | `reference_laws`, `innovation_context`, `viability_constraints_1` |
| `"Fondo Milagro patrimonio autónomo derecho privado"` | Funding source | `key_figures`, `current_spending_venues`, `innovation_context` |
| `"SECOP II sin identificador común sismo"` | Data integration challenge | `donde_se_registra`, `data_available`, `apis_integracion` |
| `"panel tablero cuadre por rubro"` | Dashboard visualization | `seis_piezas_6`, `metricas_exito_1`, `criteria_innovacion` |

---

## 7. Integration with Existing JSONs

### 7.1 Ingesting `challenge-text-chunks.json`

Each of the 21 chunks will be stored as a separate document with:
- `id` → chunk `id` (e.g., `criteria_impacto_publico`, `seis_piezas_3`)
- `text` → chunk `text`
- `category` → chunk `category`
- `source` → `"challenge-text-chunks.json"`

**Sample document**: 
```json
{
  "id": "criteria_impacto_publico",
  "text": "Criterio Impacto público (30 %): Demuestra que una compra con sobrecosto, un proveedor atípico o una factura duplicada se detiene antes de girar el dinero, y que el cuadre por rubro se ve al instante.",
  "category": "criterion",
  "source": "challenge-text-chunks.json",
  "criterion_name": "Impacto público",
  "criterion_weight": 30,
  "criterion_meaning": "Demuestra que una compra con sobrecosto, un proveedor atípico o una factura duplicada se detiene antes de girar el dinero, y que el cuadre por rubro se ve al instante."
}
```

### 7.2 Ingesting `challenge-structure.json`

Structured data will be transformed into natural-language documents and stored with appropriate metadata:

**a) `evaluation_criteria`** → Each criterion becomes a document with `category: "criterion"`, `criterion_name`, `criterion_weight`, `criterion_meaning`.

**b) `system_pieces`** → Each of the 6 pieces becomes a document with `category: "system_component"`, `system_piece_id`, `system_piece_title`, `system_piece_description`.

**c) `key_figures`** → Each figure becomes a document with `category: "statistics"`, `figure_key`, `figure_value`.

**d) `current_spending_venues`** → Each venue becomes a document with `category: "current_systems"`.

**e) `apis_integrations`** → Each API becomes a document with `category: "api_integrations"`, `api_name`, `api_description`.

**f) `innovation_context`** → Each section (`lo_que_existe`, `lagunas`, `avances_control`, `complemento`) becomes a document with `category: "innovation_section"`, `innovation_section`, `innovation_content`.

**g) `viability_constraints`** → Each constraint becomes a document with `category: "constraints"`, `viability_constraint`, `viability_content`.

**h) `reference_laws`** → Each law becomes a document with `category: "legal"`, `law_name`.

**i) `success_metrics`** → Each metric becomes a document with `category: "metric"`, `metric_name`, `metric_hoy`, `metric_meta`.

**Sample document** (from `system_pieces`):
```json
{
  "id": "seis_piezas_4",
  "text": "Asignación con cupo: Cada asignación descuenta del cupo de su rubro. Cuando se llena, el sistema bloquea.",
  "category": "system_component",
  "source": "challenge-structure.json",
  "system_piece_id": 4,
  "system_piece_title": "Asignación con cupo",
  "system_piece_description": "Cada asignación descuenta del cupo de su rubro. Cuando se llena, el sistema bloquea.",
  "metadata": "system"
}
```

### 7.3 Chunk-to-System Relationship

The 21 chunks map to the 6 system pieces as follows:

| Chunk ID | System Piece | Relationship |
|----------|-------------|--------------|
| `criteria_impacto_publico` | 6 (Cuadre permanente) | Validates the final cuadre logic |
| `criteria_sol_tec` | 4 (Asignación con cupo) | Addresses the dynamic cupo problem |
| `criteria_innovacion` | 1-6 (All pieces) | Innovation across the whole flow |
| `criteria_viabilidad` | 1-6 (All pieces) | Viability constraints per piece |
| `criteria_pitch` | 1-6 (All pieces) | End-to-end pitch cycle |
| `seis_piezas_1` | 1 (Actores registrados) | Direct mapping |
| `seis_piezas_2` | 2 (Rubros y topes) | Direct mapping |
| `seis_piezas_3` | 3 (Proveedores validados) | Direct mapping |
| `seis_piezas_4` | 4 (Asignación con cupo) | Direct mapping |
| `seis_piezas_5` | 5 (Factura y recibido) | Direct mapping |
| `seis_piezas_6` | 6 (Cuadre permanente) | Direct mapping |
| `metricas_exito_1` | 1-6 (Metrics across) | Success metrics |
| `metricas_exito_2` | 1-6 (Metrics across) | Success metrics |
| `donde_se_registra` | Current systems | Where spending is recorded today |
| `data_available` | Data sources | What data is available |
| `apis_integracion` | APIs | Integration points |
| `innovacion_contexto` | Innovation context | What exists and what's missing |
| `viability_constraints_1` | Viability constraints | Legal/operational constraints |
| `normas_referencia` | Reference laws | Legal framework |
| `pitch_entregables` | Pitch requirements | Demo deliverables |

---

## 8. How the Application Uses Chroma Searches

### 8.1 Validating Suppliers (before assignment)

**Workflow**:
1. User or system submits a new supplier profile.
2. Application embeds the supplier description and queries Chroma.
3. Chroma returns: `seis_piezas_3` (Proveedores validados), similar validated suppliers, RUES/LEI data references, and `viability_constraints_1` (constraints about data personal and legal compliance).
4. If the supplier is new (recently created) → max allocation reduced (per `seis_piezas_3` description).
5. If the supplier lacks RUT or has no experience in the rubro → alert surfaces.

**Sample query**:
```json
{
  "query_text": "proveedor RUT experiencia antecedentes inscripción emergencia",
  "where": { "category": "system_component", "system_piece_id": 3 }
}
```

---

### 8.2 Topes por rubro (respecting dynamic cupos)

**Workflow**:
1. Coordinator defines rubros and topes (e.g., 15% for medical supplies, 10% for housing).
2. Application stores the rubro/tope config in Chroma (or a separate DB), but **also indexes the descriptions** in Chroma for semantic matching.
3. When a new assignment is proposed:
   - Application queries Chroma for `seis_piezas_2` (Rubros y topes) and `seis_piezas_4` (Asignación con cupo).
   - Chroma returns the cupo calculation logic and the dynamic recalculation rules.
   - Application computes the remaining cupo and checks if the assignment exceeds it.
4. If cupo exceeded → block assignment and show alert (per `seis_piezas_6` Cuadre permanente).

**Sample query**:
```json
{
  "query_text": "cupo rubro porcentaje máximo reasignación bloquear cuándo se llena",
  "where": { "category": "system_component", "system_piece_id": 2 }
}
```

---

### 8.3 End-to-End Pitch Validation (for the final demo)

**Workflow**:
1. The demo shows the complete cycle: supplier validated → rubro with tope → assignment → invoice → received → cuadre alert.
2. At each step, Chroma is queried to retrieve the relevant piece and validate the transition.
3. Example flow queries:
   - Step 1: `category: "system_component", system_piece_id: 3` → validated supplier
   - Step 2: `category: "system_component", system_piece_id: 2` → rubro and tope check
   - Step 3: `category: "system_component", system_piece_id: 4` → assignment within cupo
   - Step 4: `category: "system_component", system_piece_id: 5` → invoice with CUFE verification
   - Step 5: `category: "system_component", system_piece_id: 6` → cuadre permanente alert

**Sample combined query** (retrieving all 6 pieces in order):
```json
{
  "query_text": "flujo completo actor rubro proveedor asignación factura cuadre",
  "where": { "category": "system_component" }
  # Application then orders by system_piece_id: 1 → 2 → 3 → 4 → 5 → 6
}
```

---

## 9. Poblamiento (Population) Plan

### Step 1: Parse `challenge-text-chunks.json`
- 21 documents → Chroma collection `govtech_emergency_spending`
- Fields: `id`, `text`, `category`, `source`, + derived criterion/system/metric fields

### Step 2: Parse `challenge-structure.json`
- Transform each top-level key into one or more Chroma documents
- Use natural-language generation to create the `text` field from structured data
- Assign `category`, `source: "challenge-structure.json"`, and relevant metadata

### Step 3: Generate Embeddings
- Use `sentence-transformers/all-MiniLM-L6-v2` (or equivalent)
- Batch embed all 21 + ~50 structured documents (~71 total)
- Store embeddings in Chroma vector index

### Step 4: Create Metadata Indexes
- Ensure all secondary fields (`category`, `criterion_name`, `system_piece_id`, etc.) are searchable
- Create persistent filters for the 5 criteria queries

### Step 5: Verify Relationships
- Cross-check that chunk-to-system mappings are consistent
- Test that queries for each criterion return expected results
- Validate that metadata filters narrow results correctly

### Step 6: Application Integration
- At startup, load Chroma collection and make it available via a simple API (e.g., `/search?query=...&criterion=...`)
- The demo prototype will call these search endpoints at each step of the flow
- Results are displayed in the pitch video/demo (1-1.5 min)

---

## 10. Technical Implementation Notes

### Embedding Model
- `all-MiniLM-L6-v2`: 384 dimensions, fast, good for short-to-medium texts
- Alternative: `multi-qa-MiniLM-L6-cos-v1` if question/retrieval heavy
- Chunk texts are mostly 1-3 sentences → MiniLM is sufficient

### Chroma Configuration
- Persist directory: `/home/nicolis15/govtech-repo/chroma_design/chroma_data`
- Collection: `govtech_emergency_spending`
- Enable metadata filtering: `metadata = {"hnsw": {"space": "cosine"}}`
- Default `search_type`: `similarity` with `filter` on metadata

### Query API (pseudo-code)
```python
def search_chroma(query, criterion=None, system_piece=None, n_results=5):
    where = {}
    if criterion:
        where["criterion_name"] = criterion
    if system_piece:
        where["system_piece_id"] = system_piece
    
    results = chroma_collection.query(
        query_texts=[query],
        n_results=n_results,
        where=where
    )
    return results
```

### Validation in the Demo
- At each step of the prototype, the relevant Chroma query is executed
- Results are shown to the user (e.g., "According to the system, rubro X has Y% remaining cupo")
- If the user tries to assign beyond the tope, the system blocks and shows the `seis_piezas_6` alert logic

---

## 11. Example: Full Notebook Cell

Below is an example of how the notebook would look when populating Chroma:

```python
import chromadb
import json
from sentence_transformers import SentenceTransformer

# 1. Load data
with open("/home/nicolis15/govtech-repo/challenge-text-chunks.json") as f:
    chunks = json.load(f)

with open("/home/nicolis15/govtech-repo/challenge-structure.json") as f:
    structure = json.load(f)

# 2. Initialize Chroma
client = chromadb.PersistentClient(path="/home/nicolis15/govtech-repo/chroma_design/chroma_data")
collection = client.get_or_create_collection(name="govtech_emergency_spending")

# 3. Initialize embedding model
model = SentenceTransformer("all-MiniLM-L6-v2")

# 4. Process chunks
for chunk in chunks:
    # Derive metadata from chunk id/text
    doc = {
        "id": chunk["id"],
        "text": chunk["text"],
        "category": chunk["category"],
        "source": "challenge-text-chunks.json"
    }
    
    # Add criterion-specific fields if applicable
    if chunk["category"] == "criterion":
        # Extract criterion name from text (e.g., "Criterio Impacto público")
        import re
        m = re.search(r"Criterio (.+?) %:", chunk["text"])
        if m:
            doc["criterion_name"] = m.group(1).strip()
            doc["criterion_weight"] = int(re.search(r"\((\d+) %\)", chunk["text"]).group(1))
    
    # Embed and add
    embedding = model.encode(doc["text"]).tolist()
    collection.add(
        ids=[doc["id"]],
        embeddings=[embedding],
        documents=[doc["text"]],
        metadatas=[{k: v for k, v in doc.items() if k not in ("id", "text", "embedding")}]
    )

# 5. Process structure.json (simplified example for evaluation_criteria)
for crit in structure["evaluation_criteria"]:
    text = f"Criterio {crit['criterio']} con peso {crit['peso']} por ciento. Significado: {crit['significado']}"
    doc = {
        "id": crit["criterio"].lower().replace(" ", "_"),
        "text": text,
        "category": "criterion",
        "criterion_name": crit["criterio"],
        "criterion_weight": crit["peso"],
        "criterion_meaning": crit["significado"]
    }
    embedding = model.encode(text).tolist()
    collection.add(
        ids=[doc["id"]],
        embeddings=[embedding],
        documents=[text],
        metadatas=[{k: v for k, v in doc.items() if k not in ("id", "text", "embedding")}]
    )

# ... continue for system_pieces, key_figures, APIs, etc.

print(f"Population complete. Collection has {collection.count()} documents.")
```

---

## 12. Conclusión

This Chroma DB design provides:
- **Semantic search** across all challenge data (21 chunks + structured data)
- **Metadata-filtered queries** for each of the 5 evaluation criteria
- **Direct relationship** between text chunks and the 6 system pieces of the prototype
- **Integration path** from the existing `challenge-text-chunks.json` and `challenge-structure.json`
- **Practical query patterns** for validating suppliers, respecting rubro topes, and building the end-to-end pitch demo
- A **population + usage plan** that can be implemented in a few hours and used directly in the hackathon demo

The design is deliberately practical: it doesn't try to replace SECOP or SIIF, but rather provides a Chroma-powered layer that sits *alongside* those systems, enabling the "control previo" (prior control) that the hackathon challenge demands.
