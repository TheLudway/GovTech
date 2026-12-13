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

## Pruebas

`npm test -- --watch=false`
