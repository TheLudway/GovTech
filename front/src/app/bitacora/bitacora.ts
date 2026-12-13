// Tipos de la Bitácora Auditable unificada (ADR 0002). La Bitácora vive en el backend
// (backend/src/govtech_api/bitacora.py): el front solo la lee y le anexa eventos por HTTP.
// No guarda entradas propias ni calcula huellas: la cadena SHA-256 la mantiene y verifica el servidor.

/** Eventos que emiten los módulos de la plataforma (origen PLATAFORMA). */
export const TIPOS_PLATAFORMA = [
  // Datos iniciales y migración
  'DATOS_DEMO_CARGADOS',
  'DATOS_DEMO_REINICIADOS',
  'MIGRACION_RUBROS_V1',
  // Emergencias
  'EMERGENCIA_VINCULADA_API',
  // Catálogo global de rubros
  'CATALOGO_RUBRO_CREADO',
  'CATALOGO_RUBRO_EDITADO',
  'CATALOGO_RUBRO_ESTADO',
  // Configuración presupuestal por emergencia
  'COMPROMISO_REGISTRADO',
  'COMPROMISO_VERIFICADO',
  'COMPROMISO_ANULADO',
  'RUBRO_ASOCIADO',
  'RUBRO_MODIFICADO',
  'RUBRO_REASIGNACION',
  'RUBRO_DESASOCIADO',
  'EXCEPCION_100_REGISTRADA',
  'EXCEPCION_100_CERRADA',
  // Facturas
  'PREFACTURA_CARGADA',
] as const;

/** Eventos que solo emite Control Previo en el backend. No se pueden anexar desde el front. */
export const TIPOS_CONTROL_PREVIO = [
  'INICIO_VALIDACION_REGIMEN',
  'RESOLUCION_HUMANA_REGIMEN',
  'VERIFICACION_IDENTIDAD_Y_LEGAL',
  'VERIFICACION_LEGAL_BLOQUEADA_POR_REGIMEN',
  'EVALUACION_TRAYECTORIA_Y_SENALES',
  'RESOLUCION_HUMANA_VALIDACION',
  'REGISTRO_POLITICA_TOPE_INDIVIDUAL',
  'REGISTRO_ASIGNACION_ACUMULADA',
] as const;

export type TipoEvento = (typeof TIPOS_PLATAFORMA)[number];
export type OrigenEvento = 'CONTROL_PREVIO' | 'PLATAFORMA';

/** Entrada tal como la devuelve el backend (BitacoraEntradaDTO). */
export interface EntradaBitacora {
  seq: number;
  fecha: string;
  tipo_evento: string;
  responsable: string;
  validacion_id: string;
  resumen: string;
  evidencia_ref: string;
  prev_hash: string;
  hash: string;
  origen: OrigenEvento;
  emergencia_id: string | null;
  motivo: string | null;
  datos: Record<string, unknown> | null;
}

/** Integridad de la cadena COMPLETA, recalculada por el servidor (IntegridadBitacoraDTO). */
export interface IntegridadBitacora {
  integra: boolean;
  total_entradas: number;
  seq_alterada: number | null;
  ultimo_hash: string;
}

export interface PaginaBitacora {
  total: number;
  offset: number;
  limit: number;
  orden: 'asc' | 'desc';
  integridad: IntegridadBitacora;
  entradas: EntradaBitacora[];
}

export interface FiltrosBitacora {
  tipos?: string[];
  origen?: OrigenEvento | null;
  emergenciaId?: string | null;
  /** AAAA-MM-DD, inclusive. */
  desde?: string | null;
  hasta?: string | null;
  offset?: number;
  limit?: number;
  orden?: 'asc' | 'desc';
}

/** Lo que anexa un módulo. La fecha, el número de secuencia y la huella los pone el servidor. */
export interface NuevaEntrada {
  usuario: string;
  perfil: string;
  tipo: TipoEvento;
  descripcion: string;
  motivo: string;
  /** Si trae `emergenciaId`, el evento queda asociado a esa emergencia y se puede filtrar por ella. */
  datos: Record<string, unknown>;
}
