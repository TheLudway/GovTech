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
