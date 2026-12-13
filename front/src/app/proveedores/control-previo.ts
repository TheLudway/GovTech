// Tipos del contrato /api/control-previo del backend (control_previo_schemas.py).

export type EstadoValidacion = 'VALIDADO' | 'VALIDADO CON TOPE REDUCIDO' | 'PENDIENTE DE REVISIÓN HUMANA' | 'RECHAZADO';
export type RegimenContractual = 'LEY_80_ESTATUTO_GENERAL' | 'LEY_1523_DERECHO_PRIVADO' | 'DERECHO_PRIVADO_NO_ESTATAL' | 'SIN_DETERMINAR';
export type EstadoRegimen = 'DEFINIDO' | 'SIN_RESOLVER' | 'CONTRADICTORIO';
export type ActorTipo = 'PUBLICO' | 'PATRIMONIO_AUTONOMO' | 'PRIVADO' | 'ONG' | 'COOPERANTE';
export type OrigenFondos = 'PUBLICO' | 'PRIVADO' | 'MIXTO' | 'COOPERACION';
export type ModalidadContratacion =
  | 'CONTRATACION_DIRECTA'
  | 'LICITACION_PUBLICA'
  | 'SELECCION_ABREVIADA'
  | 'MINIMA_CUANTIA'
  | 'DERECHO_PRIVADO_EMERGENCIA'
  | 'OTRA';
export type DecisionHumana = 'VALIDADO' | 'VALIDADO CON TOPE REDUCIDO' | 'RECHAZADO';
export type CriterioTopeReducido = 'INSCRIPCION_TARDIA' | 'TRAYECTORIA_LIMITADA';

export const ESTADOS_VALIDACION: Record<EstadoValidacion, { etiqueta: string; clase: string; icono: string }> = {
  VALIDADO: { etiqueta: 'Validado', clase: 'bg-success-subtle text-success-emphasis', icono: 'bi-shield-check' },
  'VALIDADO CON TOPE REDUCIDO': { etiqueta: 'Validado con tope reducido', clase: 'bg-warning-subtle text-warning-emphasis', icono: 'bi-shield-exclamation' },
  'PENDIENTE DE REVISIÓN HUMANA': { etiqueta: 'Pendiente de revisión humana', clase: 'bg-info-subtle text-info-emphasis', icono: 'bi-person-check' },
  RECHAZADO: { etiqueta: 'Rechazado', clase: 'bg-danger-subtle text-danger-emphasis', icono: 'bi-shield-x' },
};

export const REGIMENES: Record<Exclude<RegimenContractual, 'SIN_DETERMINAR'>, string> = {
  LEY_80_ESTATUTO_GENERAL: 'Ley 80 (Estatuto General)',
  LEY_1523_DERECHO_PRIVADO: 'Ley 1523 · derecho privado',
  DERECHO_PRIVADO_NO_ESTATAL: 'Derecho privado no estatal',
};

export const ACTORES: Record<ActorTipo, string> = {
  PUBLICO: 'Público',
  PATRIMONIO_AUTONOMO: 'Patrimonio autónomo',
  PRIVADO: 'Privado',
  ONG: 'ONG',
  COOPERANTE: 'Cooperante',
};

export const FONDOS: Record<OrigenFondos, string> = {
  PUBLICO: 'Públicos',
  PRIVADO: 'Privados',
  MIXTO: 'Mixtos',
  COOPERACION: 'Cooperación',
};

export const MODALIDADES: Record<ModalidadContratacion, string> = {
  CONTRATACION_DIRECTA: 'Contratación directa',
  LICITACION_PUBLICA: 'Licitación pública',
  SELECCION_ABREVIADA: 'Selección abreviada',
  MINIMA_CUANTIA: 'Mínima cuantía',
  DERECHO_PRIVADO_EMERGENCIA: 'Derecho privado de emergencia',
  OTRA: 'Otra',
};

export interface ContextoOperacion {
  emergencia_id: string;
  actor_id: string;
  actor_tipo: ActorTipo;
  origen_fondos: OrigenFondos;
  proposito_gasto: string;
  rubro_id: string;
  modalidad: ModalidadContratacion;
  regimen_declarado: RegimenContractual | null;
  fundamento_regimen: string | null;
}

export interface ConsultaLegal {
  fuente: string;
  identificador_consultado: string;
  metodo: string;
  fecha_consulta: string;
  vigencia_estado: 'VIGENTE' | 'VENCIDA' | 'DESCONOCIDA';
  resultado: 'CONFIRMADO' | 'NO_ENCONTRADO' | 'IDENTIDAD_AMBIGUA' | 'FALLA_FUENTE';
  referencia_evidencia: string;
}

export interface ResolucionHumana {
  etapa: string;
  estado_previo: string;
  nuevo_estado: string;
  responsable: string;
  motivo: string;
  evidencia_ref: string;
  fecha: string;
}

export interface ValidacionProveedor {
  validacion_id: string;
  proveedor_id: string;
  proveedor_nombre: string | null;
  proveedor_documento: string;
  contexto: ContextoOperacion;
  estado_regimen: EstadoRegimen;
  regimen_aplicable: RegimenContractual;
  exento_rup: boolean;
  estado_validacion: EstadoValidacion;
  bloquea_asignacion: boolean;
  motivos_pendientes: string[];
  alertas_no_bloqueantes: string[];
  historial_resoluciones: ResolucionHumana[];
  consultas_legales: ConsultaLegal[];
  verificacion_legal_completada: boolean;
  verificacion_legal_limpia: boolean;
  bloqueo_duro_legal: boolean;
  politica_version_aplicada: string | null;
  tope_individual_cop: number | null;
  acumulado_proveedor_emergencia_cop: number;
  margen_individual_disponible_cop: number | null;
  senales_riesgo_pendientes: string[];
  bitacora_seqs: number[];
}

export interface PoliticaTope {
  version: string;
  vigente_desde: string;
  umbral_antiguedad_dias: number;
  minimo_contratos_acreditados: number;
  tope_inscripcion_tardia_cop: number;
  tope_trayectoria_limitada_cop: number;
  responsable: string;
  motivo: string;
}

/** Datos que captura la pantalla de Proveedores para iniciar una validación. */
export interface SolicitudValidacion {
  nombre: string;
  documento: string;
  emergenciaId: string;
  rubroId: string;
  proposito: string;
  actorTipo: ActorTipo;
  origenFondos: OrigenFondos;
  modalidad: ModalidadContratacion;
  regimen: RegimenContractual | null;
  fundamento: string;
  tieneRup: boolean | null;
  inscripcionTardia: boolean;
  ciiuIncongruente: boolean;
  posibleConflicto: boolean;
}

export interface DecisionRevision {
  decision: DecisionHumana;
  motivo: string;
  evidenciaRef: string;
  criterioTopeReducido: CriterioTopeReducido | null;
  confirmarInhabilidad: boolean;
}

export interface ResolucionRegimen {
  regimen: Exclude<RegimenContractual, 'SIN_DETERMINAR'>;
  fundamento: string;
  motivo: string;
  evidenciaRef: string;
}

export function documentoLimpio(documento: string): string {
  return documento.replace(/\D/g, '');
}

/** Errores de la solicitud antes de enviarla al backend. */
export function validarSolicitud(s: SolicitudValidacion): string[] {
  const errores: string[] = [];
  if (!s.nombre.trim()) errores.push('Escribe el nombre o razón social del proveedor.');
  const doc = documentoLimpio(s.documento);
  if (doc.length < 6 || doc.length > 15) errores.push('El NIT o documento debe tener entre 6 y 15 dígitos.');
  if (!s.emergenciaId) errores.push('Elige la emergencia.');
  if (!s.rubroId) errores.push('Elige el rubro del gasto.');
  if (!s.proposito.trim()) errores.push('Describe el propósito del gasto.');
  if (s.regimen && s.regimen !== 'SIN_DETERMINAR' && !s.fundamento.trim()) {
    errores.push('Indica el fundamento normativo del régimen declarado.');
  }
  return errores;
}

export function validarDecision(d: DecisionRevision): string[] {
  const errores: string[] = [];
  if (!d.motivo.trim()) errores.push('La decisión exige un motivo.');
  if (!d.evidenciaRef.trim()) errores.push('Indica la referencia de la evidencia.');
  if (d.decision === 'VALIDADO CON TOPE REDUCIDO' && !d.criterioTopeReducido) errores.push('Elige el criterio del tope reducido.');
  if (d.decision === 'RECHAZADO' && !d.confirmarInhabilidad) {
    errores.push('Para rechazar confirma que hay inhabilidad legal o falsedad documental.');
  }
  return errores;
}
