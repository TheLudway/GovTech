# Documentación del Endpoint: Procesamiento de Facturas API

## API GovTech - Gasto de la Emergencia con Control Previo

---

## 📡 Endpoint: POST /api/factura/procesar

### Descripción
Recibe un archivo PDF de factura y ejecuta el flujo completo de procesamiento:
1. Extracción OCR - PaddleOCR para extraer texto del documento
2. Interpretación Groq - Modelo de lenguaje para generar JSON estructurado
3. Validación RUES/DIAN/SECOP - Consulta de fuentes externas para validar el proveedor
4. Motor de Reglas - Aplica reglas de negocio y define la decisión final
5. Retorno - Devuelve la decisión, monto aprobado y observaciones

### Método HTTP
POST

### URL Completa
```
http://localhost:8000/api/factura/procesar
```
*(O en producción: http://<host>:<puerto>/api/factura/procesar)*

---

## 📥 Parámetros de Entrada

### Formato de Solicitud
```json
{
  "pdf_base64": "<archivo PDF en base64>",
  "groq_api_key": "<llave API Groq>"
}
```

### Parámetros:

| Parámetro | Tipo | Descripción | Requerido | Ejemplo |
|-----------|------|-------------|-----------|---------|
| `pdf_base64` | string | Archivo PDF codificado en Base64 | Sí | JVBERi0xLjcK... |
| `groq_api_key` | string | Llave API del modelo Groq | Sí | gsk_... |

---

## 📤 Ejemplo de Solicitud (cURL)

### Opción 1: Usando cURL
```bash
curl -X POST "http://localhost:8000/api/factura/procesar" \
  -H "Content-Type: application/json" \
  -d '{
    "pdf_base64": "JVBERi0xLjcKJeLjz9MKNSAwIG9iago8PAovRmlsdGVyIC9GbGF0ZURlY29kZQovTiAzCi9MZW5ndGggMjg0Cj4+CnN0cmVhbQp4nGNgYDJwdHFyZRJgYMjNKykKcndSiIiMUmC/wMDBwM0gzGDMYJ2YXFzgGBDgwwAEefl5qQwY4Ns1BkYQfVkXZBamPF7AlVxQVAKk/wCxUUpqcTIDA6MBkJ1dXlIAFGecA2SLJGWD2RtA7KKQIGcg+wiQzZcOYV8BsZMg7CcgdhHQE0D2F5D6dDCbiQNsDoQtA2KXpFaA7GVwzi+oLMpMzyhRMDIwMFBwTMlPSlUIriwuSc0tVvDMS84vKsgvSixJTQGqhbgPDAQhCkEhpmFoaWmhSaK/CQJQPEBYnwPB4csodgYhhgDJpUVlUCYjkzFhPsKMORIMDP5LGRhY/iDETHoZGBboMDDwT0WIqRkyMAjoMzDsmwMAw69QbwplbmRzdHJlYW0KZW5kb2JqCjggMCBvYmoKPDwKL04gMwovTGVuZ3RoIDM2MzIKPj4Kc3RyZWFtCgAADjAAAAAABCAAAHNjbnJSR0IgWFlaIAAAAAAAAAAAAAAAAGFjc3BBUFBMAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD21QABAAAAANMsAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABWRlc2MAAADAAAAAVGNwcnQAAAEUAAAAXHd0cHQAAAFwAAAAFGJrcHQAAAGEAAAAFEEyQjAAAAGYAAAMmG1sdWMAAAAAAAAAAQAAAAxlblVTAAAAOAAAABwARwBoAG8AcwB0AHMAYwByAGkAcAB0ACAASQBuAHQAZQByAG4AYQBsACAAUAByAG8AZgBpAGwAZW1sdWMAAAAAAAAAAQAAAAxlblVTAAAAPgAAABwAQwBvAHAAeQByAGkAZwBoAHQAIABBAHIAdABpAGYAZQB4ACAAUwBvAGYAdAB3AGEAcgBlACAAMgAwADAAOQAAWFlaIAAAAAAAAPbVAAEAAAAA0yxYWVogAAAAAAAAAAAAAAAAAAAAAG1BQiAAAAAAAwMAAAAAACAAAABEAAAAdAAAAAAAAAAAY3VydgAAAAAAAAAAY3VydgAAAAAAAAAAY3VydgAAAAAAAAAAA3zgAAMUkAABJQAAAcewAAW8IAAAfBAAABxwAADG4AAFtgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABAAAAARgAAAC8AAAsAAAAAAAAAAAGAAAAABAAAAAAAAAAAY3JjZAAMAAAAAAABAAEQAAAAAAAAAAAAAAAEAAAAAAAEAAQAAAAAAAABAAQAAAABAAAAAGAAAAABAAAAABAAAAAAAAAABwABwYAAABAAAAOTkA+AAAAAAAAAAAAAAAAAAAAAAMAAQABAAAAAAgADgAAAAAA
",
    "groq_api_key": "gsk_tu_key_aqui"
  }'
```

### Opción 2: Usando Python
```python
import http.client
import json
import base64

# Leer PDF y convertir a base64
with open('factura.pdf', 'rb') as f:
    pdf_bytes = f.read()
pdf_base64 = base64.b64encode(pdf_bytes).decode()

# Conectar y enviar petición
conn = http.client.HTTPConnection('localhost', 8000)
conn.request('POST', '/api/factura/procesar', 
             body=json.dumps({
                 'pdf_base64': pdf_base64,
                 'groq_api_key': 'gsk_tu_key_aqui'
             }),
             headers={'Content-Type': 'application/json'})
resp = conn.getresponse()
data = json.loads(resp.read().decode())
conn.close()
print(data)
```

---

## 📤 Respuesta Exitosa

### Código de Status: 200 OK

### Estructura JSON de Respuesta:
```json
{
  "datos_ocr": {
    "nit_emisor": "800045276-1",
    "razon_social_emisor": "AUDITORIA INTEGRAL Y SEGURIDAD DE LOS SISTEMAS DE INFORMACION LIMITADA",
    "fecha_emision": "10/02/2022",
    "monto_total": 8128180.0,
    "concepto_o_rubro": "Licencia de software IDEA",
    "numero_factura": "FE 107",
    "cufe": "NO_APLICABLE",
    "departamento": "BOGOTA"
  },
  "resultado_validacion": {
    "decision_definitiva": "APROBADO",
    "motivo_decision": "Compra validada: el proveedor pasó RUES, DIAN y los topes de SECOP. Sin sobrecosto relevante ni restricciones detectadas.",
    "pode_contratar_automaticamente": true,
    "requiere_revision_coordinador": false,
    "bloqueo_duro_legal": false,
    "monto_aprobado_cop": 8128180.0,
    "sobrecosto_pct": 0.0,
    "observaciones": "Proveedor aprobado y habilitado. Compra validada..."
  },
  "tiempo_procesamiento_segundos": 0.06,
  "metodo_procesamiento": "ocr_groq_validacion_pipeline"
}
```

---

## 📋 Desglose de los Campos

### 1. `datos_ocr` - Datos extraídos del PDF por OCR

| Campo | Tipo | Descripción | Ejemplo |
|-------|------|-------------|---------|
| `nit_emisor` | string | NIT del emisor de la factura | 800045276-1 |
| `razon_social_emisor` | string | Razón social completa | AUDITORIA INTEGRAL Y... |
| `fecha_emision` | string | Fecha de emisión (formato DD/MM/YYYY) | 10/02/2022 |
| `monto_total` | float | Monto total de la factura en COP | 8128180.0 |
| `concepto_o_rubro` | string | Concepto o rubro de la factura | Licencia de software IDEA |
| `numero_factura` | string | Número de factura | FE 107 |
| `cufe` | string | Código Único de Facturación Electrónica | NO_APLICABLE |
| `departamento` | string | Departamento donde se emitió | BOGOTA |

### 2. `resultado_validacion` - Resultado del motor de validación

| Campo | Tipo | Descripción | Posibles Valores |
|-------|------|-------------|------------------|
| `decision_definitiva` | string | Decisión final del sistema | APROBADO, NO_APROBADO, SOLICITUD_COORDINADOR, APROBADO_CON_TOPE |
| `motivo_decision` | string | Motivo de la decisión | Texto descriptivo |
| `pode_contratar_automaticamente` | boolean | Si puede contratarse sin revisión adicional | true / false |
| `requiere_revision_coordinador` | boolean | Si requiere revisión del coordinador | true / false |
| `bloqueo_duro_legal` | boolean | Si hay bloqueo legal (RUES inactivo) | true / false |
| `monto_aprobado_cop` | float | Monto aprobado para girar en COP | 8128180.0 / 700000000 |
| `sobrecosto_pct` | float | Porcentaje de sobrecosto respecto a referencia | 0.0 / 5.5 / 25.0 |
| `observaciones` | string | Observaciones detalladas | Texto explicativo |

### 3. `tiempo_procesamiento_segundos` | float
Tiempo que tardó el procesamiento total (ej: 0.06)

### 4. `metodo_procesamiento` | string
Método utilizado (ocr_groq_validacion_pipeline)

---

## ⚠️ Códigos de Error Posibles

### Status 400 - Solicitud Inválida

| Código | Mensaje | Causa |
|--------|---------|-------|
| 400 | "Falta el parámetro pdf_base64" | No se envió el parámetro |
| 400 | "Cuerpo JSON inválido" | El body no es JSON válido |
| 400 | "Falta el parámetro groq_api_key" | No se proporcionó la llave Groq |
| 400 | "PDF Base64 inválido" | El base64 no decodifica a un PDF válido |
| 400 | "PDF vacío" | El PDF decodificado está vacío |

### Status 500 - Error Interno

| Código | Mensaje | Causa |
|--------|---------|-------|
| 500 | "Error durante el procesamiento OCR: ..." | Fallo en PaddleOCR o Groq |
| 500 | "Error al ejecutar el motor de validación: ..." | Fallo en RUES/DIAN/SECOP |

---

## 🔐 Seguridad

### Variables de Entorno Requeridas
```bash
GROQ_API_KEY="gsk_tu_secreto_aqui"
CROMA_API_KEY="tus_key_croma_aqui"
```

### Buenas Prácticas
- Nunca incluyas la `groq_api_key` en el código fuente o repositorio
- Usa variables de entorno o secret managers
- La llave se usa únicamente para la llamada a Groq

---

## 🛠 Dependencias del Sistema

### Backend
- FastAPI (framework API)
- Pydantic (esquemas de validación)
- PaddleOCR (extracción de texto de PDFs)
- Groq SDK (modelo LLM)

### Endpoints Relacionados en la Misma API

| Endpoint | Descripción |
|----------|-------------|
| GET /api/emergencia/procesos | Listar y clasificar procesos de la emergencia |
| GET /api/emergencia/procesos/{proceso_id} | Detalle 1:N de un proceso con bidders |
| **POST /api/factura/procesar** | **Nuevo: Procesar factura PDF** |

---

## 📝 Notas para los Compañeros

### Integración
1. El endpoint está integrado en la API FastAPI existente
2. No modifica endpoints existentes, solo agrega uno nuevo
3. Los datos fluyen: PDF → OCR → Groq → Validaciones → Decisión

### Posibles Decisiones
El motor de reglas soporta 4 estados:
- **APROBADO** - Proveedor activo, DIAN válido, SECOP sin sobrecosto
- **NO_APROBADO** - Proveedor inactivo en RUES (bloqueo legal)
- **SOLICITUD_COORDINADOR** - Sobrecosto > 20%
- **APROBADO_CON_TOPE** - Sobrecosto 5-20%

### Testing
- Usa facturas de prueba primero
- El PDF 3.128-2022 1.pdf ya fue validado exitosamente
- Prueba con diferentes rubros para ver los diferentes estados

---

## 📞 Soporte

**¿Dudas o problemas?**
- Revisa los logs del servidor (tail -f /tmp/servicio.log)
- Verifica que las variables de entorno estén configuradas
- Consulta la documentación OpenAPI en http://localhost:8000/docs

---

## 📞 Contacto

¿Dudas o problemas? Revisa los logs del servidor o consulta la documentación OpenAPI en `http://localhost:8000/docs`.

---

**Documento generado para el GovTech Hackathon 2026 - Validación de Facturas con IA**