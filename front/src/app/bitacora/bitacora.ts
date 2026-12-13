// Bitácora auditable de solo anexado (ADR 0002).
// Cada entrada guarda el hash SHA-256 de la anterior, así una edición o un borrado
// retroactivo rompe la cadena y se detecta al verificarla.

export type TipoEvento =
  // Modelo anterior (una sola Bolsa global). Se conservan para leer el historial.
  | 'RUBROS_DEFINICION_INICIAL'
  | 'RUBRO_CREADO'
  | 'RUBRO_PORCENTAJE_CAMBIADO'
  | 'RUBRO_ELIMINADO'
  | 'BOLSA_TOTAL_CAMBIADA'
  // Datos iniciales y migración
  | 'DATOS_DEMO_CARGADOS'
  | 'MIGRACION_RUBROS_V1'
  // Emergencias
  | 'EMERGENCIA_REGISTRADA'
  | 'EMERGENCIA_EDITADA'
  | 'EMERGENCIA_VINCULADA_API'
  // Catálogo global de rubros
  | 'CATALOGO_RUBRO_CREADO'
  | 'CATALOGO_RUBRO_EDITADO'
  | 'CATALOGO_RUBRO_ESTADO'
  // Configuración presupuestal por emergencia
  | 'COMPROMISO_REGISTRADO'
  | 'COMPROMISO_VERIFICADO'
  | 'COMPROMISO_ANULADO'
  | 'RUBRO_ASOCIADO'
  | 'RUBRO_MODIFICADO'
  | 'RUBRO_REASIGNACION'
  | 'RUBRO_DESASOCIADO'
  | 'EXCEPCION_100_REGISTRADA'
  | 'EXCEPCION_100_CERRADA'
  // Facturas
  | 'PREFACTURA_CARGADA';

export interface EntradaBitacora {
  seq: number;
  fecha: string;
  usuario: string;
  perfil: string;
  tipo: TipoEvento;
  descripcion: string;
  motivo: string;
  datos: Record<string, unknown>;
  hashPrevio: string;
  hash: string;
}

export type NuevaEntrada = Omit<EntradaBitacora, 'seq' | 'hashPrevio' | 'hash'>;

export const HASH_INICIAL = '0'.repeat(64);

export async function anexar(cadena: EntradaBitacora[], nueva: NuevaEntrada): Promise<EntradaBitacora> {
  const ultima = cadena.at(-1);
  const sinHash = { ...nueva, seq: (ultima?.seq ?? 0) + 1, hashPrevio: ultima?.hash ?? HASH_INICIAL };
  return { ...sinHash, hash: await hashEntrada(sinHash) };
}

export interface ResultadoVerificacion {
  integra: boolean;
  /** Primera entrada cuyo contenido o enlace no coincide. */
  seqAlterada?: number;
}

export async function verificarCadena(cadena: EntradaBitacora[]): Promise<ResultadoVerificacion> {
  let previo = HASH_INICIAL;
  for (let i = 0; i < cadena.length; i++) {
    const e = cadena[i];
    const { hash, ...resto } = e;
    if (e.seq !== i + 1 || e.hashPrevio !== previo || hash !== (await hashEntrada(resto))) {
      return { integra: false, seqAlterada: e.seq };
    }
    previo = hash;
  }
  return { integra: true };
}

async function hashEntrada(e: Omit<EntradaBitacora, 'hash'>): Promise<string> {
  return sha256(jsonEstable(e));
}

export async function sha256(texto: string): Promise<string> {
  const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(texto));
  return [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

/** JSON con las claves ordenadas, para que el hash no dependa del orden. */
export function jsonEstable(valor: unknown): string {
  if (Array.isArray(valor)) return `[${valor.map(jsonEstable).join(',')}]`;
  if (valor && typeof valor === 'object') {
    const obj = valor as Record<string, unknown>;
    return `{${Object.keys(obj)
      .filter((k) => obj[k] !== undefined)
      .sort()
      .map((k) => `${JSON.stringify(k)}:${jsonEstable(obj[k])}`)
      .join(',')}}`;
  }
  return JSON.stringify(valor);
}
