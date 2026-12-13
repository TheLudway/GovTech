# GovTech Hackathon 2026 - Gasto de la emergencia con control previo

## 🏛️ Contexto

**Evento:** GovTech Hackathon 2026, 12 y 13 de diciembre de 2026  
**Track:** Reconstrucción  
**Entidad:** PNUD · SIGOB  
**Jurado:** Tomás Orozco (PNUD · SIGOB), Juan Esteban Uribe Vásquez (Head of GovTech, ETB)  
**Fuente:** [hack.usecroma.com/retos/gasto-de-la-emergencia](https://hack.usecroma.com/retos/gasto-de-la-emergencia)

### 📋 Pregunta del Reto
> **¿Cómo poner en una misma plataforma el gasto de la emergencia de todos los actores, con reglas que se verifican antes de asignar recursos y no solo después?**

Un sistema de respuesta a crisis que valida proveedores, respeta topes por rubro y cuadra cada peso con su factura y su recibido antes de que el dinero se gire.

### 💰 Cifras Clave

| Métrica | Valor |
|---------|-------|
| **Necesidades de financiación** | $58,29 billones |
| **Departamentos cubiertos** | 16 |
| **Contratos directos identificados** | 84% |
| **Compromisos privados, fuera de registros** | $1 billón + |

### 🌍 Contexto
La respuesta al sismo del 10 de agosto involucra a decenas de actores: la UNGRD, gobernaciones y alcaldías, ministerios, organismos de cooperación, ONG y empresas privadas. Cada uno administra su propio presupuesto, proveedores y registros.

La declaratoria de emergencia cubre 16 departamentos, y el plan de acción específico aprobado en octubre estima necesidades por $58,29 billones. Buena parte de los recursos se canaliza a través del **Fondo Milagro**, patrimonio autónomo bajo derecho privado.

El reto se plantea desde quien debe coordinar ese conjunto y responder por cómo se usan los recursos: **qué se compró, a quién, a qué precio y para cubrir qué necesidad.**

---

## 📊 Cómo se Califica (Criterios y Pesos)

| Criterio | Peso | Qué significa en este reto |
|----------|------|---------------------------|
| **Impacto público** | 30% | Demuestra que una compra con sobrecosto, un proveedor atípico o una factura duplicada se detiene antes de girar el dinero, y que el cuadre por rubro se ve al instante |
| **Solución técnica** | 25% | Resuelve el punto difícil: el cupo es un porcentaje de un total que cambia con cada compromiso. Define cómo se recalcula y qué pasa con un rubro que queda por encima de su tope |
| **Innovación** | 20% | Valida antes de asignar, no después. Un tablero muestra lo ya ejecutado; aquí la regla impide gastar por fuera de lo acordado |
| **Viabilidad** | 15% | Complementa a SECOP y al régimen legal de contratación, simula las verificaciones ante DIAN y RUES que no admiten integración libre, y deja cada cambio de topes registrado y auditable |
| **Pitch** | 10% | Muestra el ciclo completo con datos: proveedor validado, rubro con tope, asignación, factura, recibido y la alerta que salta cuando algo no cuadra |

Cada criterio se califica de 1 a 5.

---

## 🏗️ Arquitectura del Sistema

El sistema sigue un flujo secuencial **P1 → P2 → P3 → P4 → P5 → P6**:

```mermaid
flowchart LR
  P1["1. Actores registrados"] --> P2["2. Rubros y topes"] --> P3["3. Proveedores validados"] --> P4["4. Asignación con cupo"] --> P5["5. Factura y recibido"] --> P6["6. Cuadre permanente"]
```

### Las 6 Piezas del Sistema

| Pieza | Descripción |
|-------|-------------|
| **P1: Actores registrados** | Perfil institucional, roles y presupuesto comprometido con respaldo verificable. Obligatorio para recursos públicos, voluntario para privados. |
| **P2: Rubros y topes** | Quien coordina define rubros y el porcentaje máximo de cada uno, reasignable con registro de cada cambio. |
| **P3: Proveedores validados** | Existencia legal, RUT, beneficiarios finales, experiencia y antecedentes. Quien se inscribe tarde queda con un monto máximo menor. |
| **P4: Asignación con cupo** | Cada asignación descuenta del cupo de su rubro. Cuando se llena, el sistema bloquea. |
| **P5: Factura y recibido** | Factura electrónica verificable ante la DIAN y constancia de quien recibe el bien o servicio. |
| **P6: Cuadre permanente** | Lo facturado no supera lo asignado, ni lo asignado el tope. Cualquier diferencia salta como alerta. |

### Flujo Completo (P1 → P6)

1. **P1:** Actor se inscribe con perfil institucional y presupuesto comprometido
2. **P2:** Coordinador define rubros y porcentajes (Σp_i ≤ 100%)
3. **P3:** Proveedor se inscribe y es validado (RUT, RUES, CIIU, experiencia). Estado: VALIDADO, VALIDADO_CON_TOPE_REDUCIDO o PENDIENTE_HUMANA
4. **P4:** Solicitud de asignación → sistema verifica: (a) actor con saldo, (b) proveedor validado, (c) rubro con cupo disponible, (d) asignación ≤ tope individual proveedor → APROBADA o BLOQUEADA
5. **P5:** Cargar factura CUFE + constancia de recibido → validación DIAN por CUFE, verificación de duplicados
6. **P6:** Verificación cuadre permanente (4 condiciones): (1) factura ≤ asignado, (2) asignado ≤ tope rubro, (3) recibido coincide con factura validada DIAN, (4) autorizado ≤ recibido en terreno → Habilitar giro o Alertas

---

## 💻 Aplicación Real

La solución vive en dos aplicaciones reales, no en un MVP estático:

- **`backend/`** — API FastAPI (`govtech_api`) con el módulo de Control Previo (`control_previo.py`/`control_previo_routes.py`): régimen contractual, verificación legal (RUES/RUP/inhabilidades), trayectoria/SECOP/PEP y tope reducido por inscripción tardía. Incluye procesamiento OCR de facturas vía Groq (`pdf_processor.py`) y una bitácora con huella (`bitacora.py`). Pruebas con `pytest` en `backend/tests/`.
- **`front/`** — aplicación Angular que consume esa API: pantallas de Facturas (conectada de punta a punta), Rubros (lógica completa, hoy solo en memoria del navegador), Bitácora, Proveedores y Asignaciones (estas últimas dos aún marcadas `en-construccion` en `front/src/app/layout/menu.ts`).

Ver el checklist de piezas pendientes más abajo y el issue [#22](../../issues/22) para el detalle de qué falta conectar.

---

## 🐳 Levantar todo con Docker

```bash
cp .env.example .env   # agrega CROMA_API_KEY y GROQ_API_KEY si las tienes (ambas opcionales)
docker compose up
```

- Backend en `http://localhost:8000` (Swagger UI en `/docs`).
- Front en `http://localhost:4200`, con el proxy de desarrollo (`proxy.conf.mjs`) apuntando al backend del propio `docker compose` (`GOVTECH_API_URL=http://backend:8000`).
- `backend/src`, `backend/tests`, `front/src`, `front/public` y `front/proxy.conf.mjs` quedan montados como volúmenes: los cambios se reflejan sin reconstruir la imagen (`uvicorn --reload` y `ng serve` ya recargan solos).
- Las bases SQLite (Actores, Rubros, Asignaciones, Facturas, Cuadre) persisten en el volumen con nombre `backend_data` entre reinicios; `docker compose down -v` las borra.

---

## 📁 Estructura del Repositorio

```
.
├── RETO.md                       # Documento completo del reto
├── GLOSSARY.md                   # Glosario y contexto del dominio
├── AGENTS.md                     # Skills y configuración de agentes
│
├── backend/                      # API FastAPI (govtech_api) + tests
├── front/                        # Aplicación Angular
├── facturas/                     # Facturas de ejemplo para el flujo de OCR
│
├── Documentacion_Endpoint_Factura_API.md   # Documentación del endpoint de procesamiento de facturas
│
└── docs/
    ├── adr/                       # Architecture Decision Records (7 ADRs)
    ├── agents/                    # Triaje de labels e issue tracker
    └── research/                  # Contexto y fuentes del reto, incluida la exploración
                                    # de diseño de Chroma DB (exploracion-chroma/) que no
                                    # llegó a integrarse en la app real
```

---

## 📦 Entregables del Hackathon

### 1. Video Pitch + Demo (obligatorio, 1-1.5 minutos)
- **Formato:** MP4
- **Contenido:** Los primeros 10s = problema con datos reales; los siguientes 30s = navegación del sistema; los últimos 30s = resultado/clausura
- **Enlace:** Subir a YouTube/Vimeo (no listed)

### 2. Publicación en LinkedIn o X (obligatorio)
- **LinkedIn:** Texto base incluido en este README
- **X (Twitter):** Thread con enlace al video

### 3. Repositorio en GitHub (opcional pero recomendado)
- Este repositorio contiene la aplicación real (`backend/` + `front/`) y su documentación de dominio (`docs/`)

---

## 👥 Referencias Técnicas

- **croma-labs/ventanilla:** Patrón de integración con fuentes oficiales colombianas
- **Patrones de datos abiertos:** datos.gov.co, SECOP II, DIAN, RUES

---

## 🚀 Estado Actual

Lo sólido:

- ✅ `docs/adr/0001`–`0007` cubren las decisiones difíciles de negocio (cupo dinámico y sobre-tope, bitácora de solo-anexado, ciclo financiero, fallas de fuente externa, separación de permisos, cierre de emergencia, reglas de validación de proveedores).
- ✅ Validación de Proveedor (P3) tiene la lógica más madura del backend: régimen contractual, verificación legal, trayectoria, tope reducido, revisión humana.
- ✅ El flujo de Factura (P5) está conectado de punta a punta vía OCR real (Groq).

Pendiente para cerrar el ciclo P1→P6 completo — ver el detalle en el issue [#22](../../issues/22) y sus sub-issues:

- ⬜ **P1 Actores registrados:** no existe módulo de alta de Actor ni de Compromiso Presupuestal.
- ⬜ **P2 Rubros y topes:** la lógica existe pero solo en memoria del navegador, sin persistencia ni API de backend.
- ⬜ **P3 Proveedores validados:** backend maduro, pero las pantallas de Proveedores y Revisión Humana del front siguen sin conectarse.
- ⬜ **P4 Asignación con cupo:** no hay verificación de saldo del actor, cupo del rubro ni tope individual.
- ⬜ **P5 Factura y recibido:** falta la Constancia de Recibido, el enganche del detector de duplicados y una verificación DIAN que no sea un stub fijo.
- ⬜ **P6 Cuadre permanente:** la pantalla es un placeholder; ninguna de las 4 condiciones está implementada.
- ⬜ **Transversal:** persistencia real (hoy todo vive en memoria del proceso) y una Bitácora unificada (hoy duplicada entre backend y front).
- ⬜ **Entregables del hackathon:** video de pitch y publicación en LinkedIn/X aún no existen.

---
*Repositorio creado para GovTech Hackathon 2026, Universidad del Rosario, Bogotá*
*Fuente original: https://hack.usecroma.com/retos/gasto-de-la-emergencia*