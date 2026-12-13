# Front: consulta de empresas en Croma

App Angular 22 con Bootstrap 5 que lista, con filtros y paginación, las empresas
de Supersociedades usando la API de Croma
(`POST /co/supersociedades/companies-search/v1`, 1 crédito por página).
La referencia de la API está en [CROMA.md](CROMA.md).

## Uso

1. `npm install`
2. `npm start` y abre <http://localhost:4200>.
3. Pega tu llave de organización (`croma_live_...`) en el campo
   **CROMA_API_KEY** y pulsa **Usar llave**.

### Dónde va la llave

Hay dos formas, y la de la interfaz tiene prioridad:

| Forma | Cómo | Dónde queda |
| - | - | - |
| Campo en la interfaz | Pegarla en **CROMA_API_KEY**. | `sessionStorage` de la pestaña. Se borra al cerrarla o con **Olvidar llave**. |
| Archivo `.env` | Copiar `.env.example` a `.env`. | Solo en el proxy de desarrollo. Nunca llega al navegador. |

El navegador siempre llama a `/croma/...`. El proxy de desarrollo
(`proxy.conf.mjs`) reenvía a `https://api.croma.run`. Si la petición no trae
`Authorization`, el proxy agrega la del `.env`.

Cuando la llave se ingresa en la interfaz, cualquier script que corra en la
página puede leerla. Para una demo local está bien. En producción la llave debe
quedarse en un backend, y como `ng build` genera archivos estáticos sin proxy,
también hará falta ese backend.

## Estructura

| Archivo | Qué hace |
| - | - |
| `src/app/croma/empresa.model.ts` | Tipos de la petición, la página y el error de Croma. |
| `src/app/croma/empresas.service.ts` | Llama al endpoint y traduce los errores a mensajes. |
| `src/app/croma/croma-key.service.ts` | Guarda la llave ingresada en `sessionStorage`. |
| `src/app/croma/croma-auth.interceptor.ts` | Agrega `Authorization` solo a las peticiones `/croma/...`. |
| `src/app/app.ts` / `app.html` | Campo de llave, filtros, tabla y paginación (Bootstrap). |
| `proxy.conf.mjs` | Proxy `/croma` → `https://api.croma.run`, con la llave del `.env` como respaldo. |
| `src/app/emergencias/` | Buscador sobre la API de procesos (`buscador-emergencias.*`, usado en Rubros y topes) y vínculo de registros. |
| `src/app/rubros/catalogo.*` | Catálogo global de rubros (sin dinero), compartido entre emergencias. |
| `src/app/rubros/rubros.domain.ts` | Reglas de topes por emergencia, en funciones puras para poder moverlas al backend. |
| `src/app/rubros/rubros.store.ts` | Configuración presupuestal por emergencia: compromisos, rubros asociados, excepción al 100 % y bitácora. |
| `src/app/rubros/rubros.page.*`, `compromisos-card.ts`, `catalogo-card.ts` | Pantalla de Rubros y topes. |
| `src/app/facturas/` | Carga de prefacturas: servicio de la API, reglas, almacenamiento y pantalla. |
| `src/app/datos-iniciales.ts` | Datos de demostración y migración única desde `govtech_rubros_v1`. |
| `src/app/bitacora/` | Cliente HTTP de la bitácora del backend (`/api/bitacora`) y su pantalla en vivo. El front no guarda eventos. |
| `src/app/proveedores/` | Cliente de `/api/control-previo`, store, pantallas de Proveedores y Revisión humana. |
| `src/app/procesos/` | Pantalla de Procesos de emergencia con el control previo de cada oferente. |

## Proveedores, Revisión humana y Procesos (pieza 3)

- **Proveedores:** el Coordinador o el Actor llenan los datos del proveedor y del gasto. El front llama en orden a iniciar
  validación, verificación legal y trayectoria, y muestra el Estado de Validación que decide el backend
  (`VALIDADO`, `VALIDADO CON TOPE REDUCIDO`, `PENDIENTE DE REVISIÓN HUMANA`, `RECHAZADO`). El front no calcula ni guarda nada.
- **Revisión humana** (solo Coordinador): lista los casos pendientes. Cada decisión exige motivo y evidencia; rechazar exige
  confirmar inhabilidad o falsedad (ADR 0007). Si el régimen no está definido, primero se resuelve el régimen. Aquí también se
  registra la política versionada de tope individual.
- **Procesos de emergencia:** lista `GET /api/emergencia/procesos` y, por proceso, sus oferentes con el control previo en vivo.
  Desde un oferente se puede ir a validarlo como proveedor.
- Todo queda guardado en la base SQLite del backend y cada paso en la Bitácora.

## Bitácora (única, en el backend)

- La fuente de verdad es la bitácora del backend: una sola cadena SHA-256 de solo anexado (ADR 0002) para Control Previo y la plataforma.
- La pantalla consulta `GET /api/bitacora` con filtros (tipo, origen, emergencia, fechas) en páginas de 50, y verifica la cadena con `GET /api/bitacora/integridad`.
- Los módulos escriben con `POST /api/bitacora/eventos`. El servidor pone fecha, secuencia y hash. Si la escritura falla, el cambio no se aplica.
- "Reiniciar datos de demostración" ya no borra la bitácora: anexa `DATOS_DEMO_REINICIADOS`.
- Las entradas antiguas en `localStorage` (`govtech_bitacora_v1`) ya no se muestran ni se migran.

## Emergencias (vinculadas a la API de procesos)

- La plataforma **no crea** emergencias. En **Rubros y topes**, el Coordinador busca en `GET /api/emergencia/procesos` (API del equipo)
  por descripción y rango de fechas de publicación, con filtros opcionales de nivel, departamento y solo activos.
- El nivel (CONFIRMADO, PROBABLE, POR_CONFIRMAR) lo calcula la heurística de la API; no es una confirmación oficial.
- Al elegir un registro se guarda la estructura del vínculo: **id original de la API**, copia de sus datos (entidad,
  objeto, enlace a SECOP, clasificación, `as_of`), criterios de búsqueda, nombre, tipo, justificación, quién y cuándo.
  Queda en la bitácora. Un registro solo se puede vincular una vez.
- Ese id es la clave de su configuración de Rubros y topes. Al asociar rubros se propone el que sugiere la API.
- No hay pantalla de Emergencias: el registro se busca y se elige en la API desde Rubros y topes. Los registros
  manuales anteriores (incluida la demostración) se conservan y se pueden seguir seleccionando.
- La API no permite CORS: el navegador llama a `/api/...` y `proxy.conf.mjs` reenvía a `http://10.23.184.77:8000`
  (se puede cambiar con `GOVTECH_API_URL` en `.env`). Requiere acceso a la red interna.
## Rubros y topes por emergencia (pieza 2 del reto)

- **Bolsa Total** = suma de compromisos **VERIFICADOS** (simulados). Los PRESENTADOS no suman; los ANULADOS dejan de sumar.
- **Tope** = Bolsa Total × % máximo, en pesos enteros. **Cupo** = tope − valor asignado.
- **Estados:** `DENTRO_DEL_TOPE` o `SOBRE_TOPE`. Al llegar al 90 % del tope la barra se pone amarilla.
- La suma de % no puede pasar de 100 %, salvo **excepción** con justificación y confirmación del Coordinador. La
  excepción queda en la bitácora de forma permanente y se muestra mientras la suma pase de 100 %.
- Si la bolsa baja y un rubro queda **SOBRE_TOPE**, se conserva lo asignado, se bloquean los incrementos y se permite
  reducirlo o subir el % con motivo.
- Todo cambio exige motivo y queda en la bitácora con el antes y el después.
- Migración: la primera vez, `govtech_rubros_v1` pasa a la emergencia de demostración. Se ejecuta una sola vez, nunca
  sobrescribe una configuración existente y no borra la clave anterior.
- La pantalla es un asistente de 4 pasos (Registro, Fondos, Rubros, Revisión). Abre en el primer paso pendiente,
  dice "Qué hacer ahora" y, tras cada acción, muestra el resultado, resalta lo cambiado y ofrece el siguiente paso.
  Los montos se muestran en millones ($ 118.000 M); el valor exacto aparece al pasar el mouse.
- La configuración se guarda en `localStorage` del navegador (en producción debe ir al backend). La bitácora ya está en el backend.
## Prefacturas (pieza 5, parcial)

- El Proveedor (o el Coordinador en su nombre) sube el PDF de su factura en **Prefacturas**. El front llama a
  `POST /api/factura/procesar` (OCR + Groq + RUES/DIAN/SECOP) y muestra lo que leyó y la decisión del servicio.
- Es una **prefactura**, no una factura: sin CUFE verificado ante la DIAN no pasa a factura (GLOSSARY.md). Nada se gira por esta vía.
- Las decisiones se muestran con el vocabulario del glosario: `NO_APROBADO` = Bloqueo duro, `APROBADO_CON_TOPE` = Alerta preventiva,
  `SOLICITUD_COORDINADOR` = Revisión humana, `APROBADO` = Sin alertas.
- El proveedor elige el rubro de la emergencia seleccionada y confirma que los datos leídos coinciden con su factura antes de guardar.
  Se rechazan duplicados (mismo PDF, mismo emisor y número, o mismo CUFE). El Proveedor ve solo sus prefacturas (ADR 0005).
- Del PDF solo se guardan nombre, tamaño y huella SHA-256. Cada carga queda en la bitácora del backend. Las prefacturas se guardan en `localStorage`.
- **La llave de Groq** se define en `front/.env` (`GROQ_API_KEY`). El proxy la agrega al cuerpo de la petición; nunca llega al navegador.
  Sin ella el servicio responde 400 "Falta el parámetro groq_api_key" y la pantalla lo explica.
- Pendiente: verificar el CUFE ante la DIAN, la constancia de recibido y la revisión del Coordinador.
## Pruebas

`npm test -- --watch=false`
