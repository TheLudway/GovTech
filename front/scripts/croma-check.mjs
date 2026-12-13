// Prueba la llave de Croma directamente desde Node, sin navegador ni proxy,
// igual que el ejemplo oficial croma-labs/croma-clickhouse.
// Uso: pon CROMA_API_KEY en front/.env y corre `npm run croma:check`.
// Gasta 1 crédito. Nunca imprime la llave completa.
import { existsSync } from 'node:fs';

if (existsSync('.env')) process.loadEnvFile('.env');

const raw = process.env.CROMA_API_KEY ?? '';
const key = raw.trim();

if (!key) {
  console.error('Falta CROMA_API_KEY. Copia .env.example a .env y pega tu llave.');
  process.exit(1);
}

console.log('Llave leída de .env:');
console.log(`  inicio:        ${key.slice(0, 11)}…`);
console.log(`  final:         …${key.slice(-4)}`);
console.log(`  largo:         ${key.length} caracteres`);
console.log(`  espacios:      ${/\s/.test(raw.trim()) ? 'SÍ (no debería tener)' : 'no'}`);
console.log(`  comillas:      ${/["'`]/.test(key) ? 'SÍ (quítalas)' : 'no'}`);
console.log(`  formato croma: ${/^croma_[a-z]+_\S+$/.test(key) ? 'sí' : 'NO (debe empezar por croma_live_)'}`);

const res = await fetch('https://api.croma.run/co/supersociedades/companies-search/v1', {
  method: 'POST',
  headers: { authorization: `Bearer ${key}`, 'content-type': 'application/json' },
  body: JSON.stringify({ page: 1, per_page: 1 }),
});

const body = await res.json().catch(() => null);
console.log(`\nCroma respondió HTTP ${res.status}`);
console.log(`  request id:        ${res.headers.get('x-request-id') ?? 'n/d'}`);
console.log(`  créditos restantes: ${res.headers.get('x-ratelimit-remaining') ?? 'n/d'}`);

if (res.ok) {
  console.log(`  OK: ${body?.data?.total ?? '?'} empresas. La llave funciona.`);
} else {
  console.log(`  error: ${body?.error?.code ?? '?'}: ${body?.error?.message ?? ''}`);
  process.exit(1);
}
