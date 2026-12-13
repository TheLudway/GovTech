// Emergencias de trabajo. La plataforma no crea ni declara emergencias: el Coordinador busca
// en la API de procesos del equipo y vincula un registro de la API. A ese registro se le
// configuran después los rubros y topes.

import { NivelEmergencia, ProcesoEmergenciaItemDTO } from './emergencia-api.service';
import { DEPARTAMENTOS_SISMO } from './territorios.mock';

export type TipoEmergencia = 'SISMO' | 'INUNDACION' | 'DESLIZAMIENTO' | 'INCENDIO' | 'OTRO';
export type TipoActo = 'DECRETO' | 'RESOLUCION';

export const TIPOS_EMERGENCIA: Record<TipoEmergencia, { nombre: string; icono: string }> = {
  SISMO: { nombre: 'Sismo', icono: 'bi-activity' },
  INUNDACION: { nombre: 'Inundación', icono: 'bi-water' },
  DESLIZAMIENTO: { nombre: 'Deslizamiento', icono: 'bi-triangle-half' },
  INCENDIO: { nombre: 'Incendio', icono: 'bi-fire' },
  OTRO: { nombre: 'Otro', icono: 'bi-exclamation-octagon' },
};

export const TIPOS_ACTO: Record<TipoActo, string> = { DECRETO: 'Decreto', RESOLUCION: 'Resolución' };

/** Copia del registro de la API en el momento de vincularlo. Se conserva aunque la API cambie. */
export interface RegistroApi {
  /** Identificador original de la API, p. ej. secop_ii:CO1.REQ.11430005. */
  id: string;
  plataforma: string;
  noticeUid: string | null;
  referencia: string | null;
  urlSecop: string | null;
  entidad: { nombre: string; nit: string | null; departamento: string | null; municipio: string | null };
  objeto: string;
  descripcion: string | null;
  modalidad: string | null;
  valorBaseCop: number;
  estadoProceso: string | null;
  fechaPublicacion: string | null;
  clasificacion: { nivel: NivelEmergencia; puntaje: number; rubroSugerido: { id: string; nombre: string }; evidencias: string[] };
  /** Fecha de corte de los datos que reportó la API. */
  asOf: string | null;
}

export interface CriteriosBusqueda {
  texto: string;
  fechaDesde: string | null;
  fechaHasta: string | null;
}

// Tipos de los registros manuales anteriores (solo lectura).
export type SoporteDocumental =
  | { tipo: 'PDF'; nombreArchivo: string; tamanoBytes: number; sha256: string }
  | { tipo: 'URL'; url: string };
export interface Territorio {
  departamento: string;
  municipios: string[];
}
export interface ActoAdministrativo {
  tipo: TipoActo;
  numero: string;
  fecha: string;
  entidad: string;
}

export interface Emergencia {
  /** Clave de la configuración presupuestal. En las vinculadas es el id original de la API. */
  id: string;
  nombre: string;
  tipo: TipoEmergencia;
  /** API_PROCESOS: vinculada desde la API. MANUAL: registro anterior (solo lectura). */
  origen: 'API_PROCESOS' | 'MANUAL';
  registroApi?: RegistroApi;
  criterios?: CriteriosBusqueda;
  /** Por qué el Coordinador asoció este registro como emergencia de trabajo. */
  justificacion?: string;
  registradaEn: string;
  registradaPor: string;
  // Solo en registros manuales anteriores:
  fechaOcurrencia?: string;
  descripcion?: string;
  acto?: ActoAdministrativo;
  soporte?: SoporteDocumental | null;
  territorios?: Territorio[];
  actualizadaEn?: string;
  demo?: boolean;
}

export interface DatosVinculacion {
  nombre: string;
  tipo: TipoEmergencia;
  justificacion: string;
}

const FECHA = /^\d{4}-\d{2}-\d{2}$/;

/** Filtros del buscador antes de llamar a la API. */
export function validarFiltros(f: { texto: string; fechaDesde: string | null; fechaHasta: string | null; limit: number }): string[] {
  const e: string[] = [];
  const n = f.texto.trim().length;
  if (n < 3 || n > 100) e.push('Escribe la descripción a buscar (entre 3 y 100 caracteres).');
  if (f.fechaDesde && !FECHA.test(f.fechaDesde)) e.push('La fecha desde no es válida.');
  if (f.fechaHasta && !FECHA.test(f.fechaHasta)) e.push('La fecha hasta no es válida.');
  if (f.fechaDesde && f.fechaHasta && f.fechaDesde > f.fechaHasta) e.push('La fecha desde no puede ser posterior a la fecha hasta.');
  if (!Number.isInteger(f.limit) || f.limit < 1 || f.limit > 100) e.push('El límite debe estar entre 1 y 100.');
  return e;
}

export function validarVinculacion(existentes: Emergencia[], registroId: string, d: DatosVinculacion): string[] {
  const e: string[] = [];
  const ya = existentes.find((x) => x.id === registroId);
  if (ya) e.push(`Este registro de la API ya está vinculado como "${ya.nombre}".`);
  const n = d.nombre.trim().length;
  if (n < 5 || n > 120) e.push('Nombre: entre 5 y 120 caracteres.');
  if (!(d.tipo in TIPOS_EMERGENCIA)) e.push('Elige el tipo de emergencia.');
  if (d.justificacion.trim().length < 10) e.push('Justifica la asociación (mínimo 10 caracteres). Queda en la bitácora.');
  return e;
}

/** Copia los campos del registro de la API que conservamos. */
export function registroDesdeApi(item: ProcesoEmergenciaItemDTO, asOf: string | null): RegistroApi {
  const c = item.clasificacion_emergencia;
  return {
    id: item.id,
    plataforma: item.plataforma,
    noticeUid: item.notice_uid,
    referencia: item.referencia,
    urlSecop: item.url_secop,
    entidad: { ...item.entidad },
    objeto: item.objeto,
    descripcion: item.descripcion,
    modalidad: item.modalidad,
    valorBaseCop: item.valor_base_cop,
    estadoProceso: item.estado_proceso,
    fechaPublicacion: item.fecha_publicacion,
    clasificacion: { nivel: c.nivel, puntaje: c.puntaje, rubroSugerido: { ...c.rubro_sugerido }, evidencias: [...c.evidencias] },
    asOf,
  };
}

/** Tipo sugerido a partir del texto buscado y del registro. El Coordinador puede cambiarlo. */
export function inferirTipo(...textos: (string | null | undefined)[]): TipoEmergencia {
  const t = textos
    .filter(Boolean)
    .join(' ')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
  if (/sism|terremot/.test(t)) return 'SISMO';
  if (/inund|desbord|creciente|avenida torrencial/.test(t)) return 'INUNDACION';
  if (/desliz|movimiento(s)? en masa|remocion/.test(t)) return 'DESLIZAMIENTO';
  if (/incendi/.test(t)) return 'INCENDIO';
  return 'OTRO';
}

/** Nombre sugerido: el objeto del proceso, recortado sin partir palabras. */
export function nombreSugerido(item: ProcesoEmergenciaItemDTO): string {
  const objeto = (item.objeto || item.descripcion || item.id).replace(/\s+/g, ' ').trim();
  if (objeto.length <= 120) return objeto;
  const corte = objeto.slice(0, 117);
  return `${corte.slice(0, corte.lastIndexOf(' ') > 60 ? corte.lastIndexOf(' ') : 117)}…`;
}

/** Los registros guardados antes de este cambio no tienen `origen`: son manuales. */
export function normalizarGuardada(e: Emergencia): Emergencia {
  return e.origen ? e : { ...e, origen: 'MANUAL' };
}

/** Emergencia SINTÉTICA de demostración (registro manual anterior), basada en docs/research. */
export const EMERGENCIA_DEMO: Emergencia = {
  id: 'EMG-2026-001',
  nombre: 'Sismo del 10 de agosto de 2026',
  tipo: 'SISMO',
  origen: 'MANUAL',
  fechaOcurrencia: '2026-08-10',
  descripcion:
    'Sismo con afectación en 16 departamentos. Estado de Emergencia Económica, Social y Ecológica declarado por el Gobierno nacional.',
  acto: { tipo: 'DECRETO', numero: '1261', fecha: '2026-08-19', entidad: 'Presidencia de la República' },
  soporte: null,
  territorios: DEPARTAMENTOS_SISMO.map((departamento) => ({ departamento, municipios: [] })),
  registradaEn: '2026-08-20T00:00:00.000Z',
  registradaPor: 'Sistema (datos de demostración)',
  demo: true,
};
