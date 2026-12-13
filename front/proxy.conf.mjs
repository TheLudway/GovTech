// Proxy de desarrollo hacia la API de Croma y hacia la API de procesos del equipo.
// La llave puede llegar de dos lugares:
//   1. El campo "API key" de la interfaz (header Authorization de la petición).
//   2. CROMA_API_KEY en el entorno o en front/.env, si la petición no trae una.
import { existsSync } from 'node:fs';

if (existsSync('.env')) {
  process.loadEnvFile('.env');
}

const apiKey = process.env.CROMA_API_KEY?.trim();
// API del equipo (FastAPI). No permite CORS, por eso el navegador pasa por aquí.
const apiEquipo = process.env.GOVTECH_API_URL?.trim() || 'http://10.23.184.77:8000';
// POST /api/factura/procesar exige la llave de Groq en el cuerpo. Se agrega aquí para que no pase por el navegador.
const groqKey = process.env.GROQ_API_KEY?.trim();
const LIMITE_CUERPO = 20 * 1024 * 1024; // un PDF de 10 MB en base64 pesa ~13,4 MB

if (!groqKey) {
  console.warn('[proxy] GROQ_API_KEY no está definida. La carga de prefacturas fallará hasta que la pongas en front/.env.');
}

function leerCuerpo(req) {
  return new Promise((resolve, reject) => {
    const partes = [];
    let total = 0;
    req.on('data', (c) => {
      total += c.length;
      if (total > LIMITE_CUERPO) {
        reject(Object.assign(new Error('Cuerpo demasiado grande'), { status: 413 }));
        req.destroy();
      } else partes.push(c);
    });
    req.on('end', () => resolve(Buffer.concat(partes).toString('utf8')));
    req.on('error', reject);
  });
}

function responder(res, status, cuerpo) {
  res.statusCode = status;
  res.setHeader('content-type', 'application/json; charset=utf-8');
  res.end(JSON.stringify(cuerpo));
}

/**
 * Atiende POST /api/factura/procesar: agrega groq_api_key (si el cuerpo no la trae) y reenvía a la API del equipo.
 * Se usa como `bypass`: Vite deja la respuesta como está cuando ya terminó.
 */
async function procesarFactura(req, res) {
  if (req.method !== 'POST') return undefined; // el resto lo reenvía el proxy normal
  let cuerpo;
  try {
    const crudo = await leerCuerpo(req);
    cuerpo = crudo ? JSON.parse(crudo) : {};
  } catch (e) {
    responder(res, e.status ?? 400, { detail: e.status === 413 ? 'El PDF es demasiado grande' : 'Cuerpo JSON inválido' });
    return req.url;
  }
  if (!cuerpo.groq_api_key && groqKey) cuerpo.groq_api_key = groqKey;
  try {
    const r = await fetch(`${apiEquipo}${req.url}`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(cuerpo),
    });
    res.statusCode = r.status;
    res.setHeader('content-type', r.headers.get('content-type') ?? 'application/json');
    res.end(Buffer.from(await r.arrayBuffer()));
  } catch (e) {
    responder(res, 502, { detail: `No se pudo conectar con la API de facturas (${e.cause?.code ?? e.message})` });
  }
  return req.url;
}

if (!apiKey) {
  console.warn(
    '[proxy] CROMA_API_KEY no está definida en el entorno. ' +
      'Habrá que ingresar la llave en la interfaz.',
  );
}

// Headers que pone el navegador y que no deben llegar a Croma. Así la petición
// queda igual a una llamada servidor a servidor, como en el ejemplo oficial
// croma-labs/croma-clickhouse, y no se filtran cookies de localhost.
const HEADERS_DEL_NAVEGADOR = [
  'origin',
  'referer',
  'cookie',
  'sec-fetch-site',
  'sec-fetch-mode',
  'sec-fetch-dest',
  'sec-ch-ua',
  'sec-ch-ua-mobile',
  'sec-ch-ua-platform',
];

export default {
  // Debe ir antes de '/api': Vite usa la primera coincidencia.
  '/api/factura': {
    target: apiEquipo,
    secure: false,
    changeOrigin: true,
    bypass: procesarFactura,
  },
  '/api': {
    target: apiEquipo,
    secure: false,
    changeOrigin: true,
  },
  '/croma': {
    target: 'https://api.croma.run',
    secure: true,
    changeOrigin: true,
    pathRewrite: { '^/croma': '' },
    configure: (proxy) => {
      proxy.on('proxyReq', (proxyReq, req) => {
        for (const h of HEADERS_DEL_NAVEGADOR) proxyReq.removeHeader(h);
        if (!req.headers.authorization && apiKey) {
          proxyReq.setHeader('Authorization', `Bearer ${apiKey}`);
        }
      });
      proxy.on('proxyRes', (proxyRes, req) => {
        if (proxyRes.statusCode === 401) {
          const origen = req.headers.authorization ? 'interfaz' : apiKey ? '.env' : 'ninguna';
          console.warn(
            `[proxy] Croma respondió 401 en ${req.url} (llave: ${origen}, ` +
              `request id: ${proxyRes.headers['x-request-id'] ?? 'n/d'})`,
          );
        }
      });
    },
  },
};
