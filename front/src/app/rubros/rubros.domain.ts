// Rubros y topes por emergencia (RETO.md pieza 2, GLOSSARY.md y ADR 0001).
// Funciones puras: no dependen de Angular ni del almacenamiento, para poder moverlas al backend.
//
// Porcentajes en puntos básicos (1 % = 100 pb) para que las sumas sean exactas.
// Montos en pesos enteros.

export const MAX_PB = 10_000; // 100 %
export const UMBRAL_CERCA_DEL_TOPE = 0.9;
export const MOTIVO_MINIMO = 10;
export const JUSTIFICACION_EXCEPCION_MINIMA = 20;
/** Origen o destino especial de una reasignación: el porcentaje sin distribuir. */
export const RESERVA = 'RESERVA';

export interface Evaluacion {
  errores: string[];
  advertencias: string[];
}

export interface EvaluacionCambio extends Evaluacion {
  /** El cambio deja la suma de porcentajes por encima de 100 %. */
  requiereExcepcion: boolean;
}

// ---------- Modelo ----------

export type EstadoCompromiso = 'PRESENTADO' | 'VERIFICADO' | 'ANULADO';

/** Compromiso de financiación SIMULADO. Solo los VERIFICADOS suman a la Bolsa Total. */
export interface Compromiso {
  id: string;
  aportante: string;
  monto: number;
  estado: EstadoCompromiso;
  registradoPor: string;
  registradoEn: string;
  verificadoPor?: string;
  verificadoEn?: string;
  anuladoPor?: string;
  anuladoEn?: string;
  motivoAnulacion?: string;
  demo?: boolean;
}

export interface LineaRubro {
  /** Código del catálogo global (RUB-XXX). */
  codigo: string;
  porcentajePb: number;
  /** Valor inicialmente asignado al rubro. */
  asignado: number;
}

/** Excepción aprobada por el Coordinador para que la suma de porcentajes pase de 100 %. */
export interface ExcepcionPorcentaje {
  justificacion: string;
  confirmadaPor: string;
  confirmadaEn: string;
  sumaPb: number;
}

export interface ConfigPresupuestal {
  emergenciaId: string;
  compromisos: Compromiso[];
  lineas: LineaRubro[];
  excepcion: ExcepcionPorcentaje | null;
}

export type EstadoRubro = 'DENTRO_DEL_TOPE' | 'SOBRE_TOPE';

export interface LineaCalculada extends LineaRubro {
  /** Bolsa Total × porcentaje. */
  tope: number;
  /** máx(0, tope − asignado). */
  cupo: number;
  /** Lo asignado por encima del tope. */
  exceso: number;
  uso: number;
  estado: EstadoRubro;
  /** Dentro del tope pero con uso ≥ 90 %. */
  cercaDelTope: boolean;
}

export interface Resumen {
  bolsaTotal: number;
  /** Compromisos PRESENTADOS: no suman. */
  presentado: number;
  compromisosVerificados: number;
  distribuidoPb: number;
  reservaPb: number;
  reservaMonto: number;
  totalTopes: number;
  totalAsignado: number;
  totalCupo: number;
  rubrosSobreTope: number;
  rubrosCercaDelTope: number;
  superaCien: boolean;
}

/** Datos para registrar una excepción al 100 %. */
export interface SolicitudExcepcion {
  usar: boolean;
  justificacion: string;
  confirmada: boolean;
}

// ---------- Cálculos ----------

/** Base × porcentaje, truncado a pesos enteros. BigInt evita desbordes con montos grandes. */
export function tope(base: number, porcentajePb: number): number {
  return Number((BigInt(base) * BigInt(porcentajePb)) / BigInt(MAX_PB));
}

export function bolsaTotal(compromisos: Compromiso[]): number {
  return compromisos.filter((c) => c.estado === 'VERIFICADO').reduce((s, c) => s + c.monto, 0);
}

export function calcularLinea(bolsa: number, l: LineaRubro): LineaCalculada {
  const t = tope(bolsa, l.porcentajePb);
  const uso = t > 0 ? l.asignado / t : l.asignado > 0 ? Infinity : 0;
  const estado: EstadoRubro = l.asignado > t ? 'SOBRE_TOPE' : 'DENTRO_DEL_TOPE';
  return {
    ...l,
    tope: t,
    cupo: Math.max(0, t - l.asignado),
    exceso: Math.max(0, l.asignado - t),
    uso,
    estado,
    cercaDelTope: estado === 'DENTRO_DEL_TOPE' && t > 0 && uso >= UMBRAL_CERCA_DEL_TOPE,
  };
}

export function calcularLineas(c: ConfigPresupuestal): LineaCalculada[] {
  const bolsa = bolsaTotal(c.compromisos);
  return c.lineas.map((l) => calcularLinea(bolsa, l));
}

export function sumaPb(lineas: LineaRubro[], excluir?: string): number {
  return lineas.filter((l) => l.codigo !== excluir).reduce((s, l) => s + l.porcentajePb, 0);
}

export function resumen(c: ConfigPresupuestal): Resumen {
  const bolsa = bolsaTotal(c.compromisos);
  const lineas = calcularLineas(c);
  const distribuidoPb = sumaPb(c.lineas);
  const reservaPb = MAX_PB - distribuidoPb;
  return {
    bolsaTotal: bolsa,
    presentado: c.compromisos.filter((x) => x.estado === 'PRESENTADO').reduce((s, x) => s + x.monto, 0),
    compromisosVerificados: c.compromisos.filter((x) => x.estado === 'VERIFICADO').length,
    distribuidoPb,
    reservaPb,
    reservaMonto: reservaPb > 0 ? tope(bolsa, reservaPb) : 0,
    totalTopes: lineas.reduce((s, l) => s + l.tope, 0),
    totalAsignado: lineas.reduce((s, l) => s + l.asignado, 0),
    totalCupo: lineas.reduce((s, l) => s + l.cupo, 0),
    rubrosSobreTope: lineas.filter((l) => l.estado === 'SOBRE_TOPE').length,
    rubrosCercaDelTope: lineas.filter((l) => l.cercaDelTope).length,
    superaCien: distribuidoPb > MAX_PB,
  };
}

/** Rubros que pasarían a SOBRE_TOPE si la Bolsa Total cambia a `nuevaBolsa`. */
export function rubrosQuePasanASobreTope(c: ConfigPresupuestal, nuevaBolsa: number): LineaCalculada[] {
  const antes = bolsaTotal(c.compromisos);
  return c.lineas
    .filter((l) => calcularLinea(antes, l).estado !== 'SOBRE_TOPE')
    .map((l) => calcularLinea(nuevaBolsa, l))
    .filter((l) => l.estado === 'SOBRE_TOPE');
}

/** Convierte un porcentaje escrito (ej. 12,5) a puntos básicos. */
export function aPuntosBasicos(porcentaje: number): number {
  return Math.round(porcentaje * 100);
}

export function normalizarId(id: string): string {
  const limpio = id.trim().toUpperCase().replace(/\s+/g, '-');
  return limpio.startsWith('RUB-') ? limpio : `RUB-${limpio}`;
}

// ---------- Validaciones ----------

export function validarMotivo(motivo: string): string[] {
  return motivo.trim().length >= MOTIVO_MINIMO
    ? []
    : [`Escribe el motivo del cambio (mínimo ${MOTIVO_MINIMO} caracteres). Queda en la bitácora.`];
}

function validarPb(pb: number): string[] {
  return Number.isInteger(pb) && pb >= 0 && pb <= MAX_PB
    ? []
    : ['El porcentaje debe estar entre 0 % y 100 %, con máximo dos decimales.'];
}

function validarMonto(n: number, campo: string, minimo = 0): string[] {
  return Number.isSafeInteger(n) && n >= minimo
    ? []
    : [`${campo} debe ser un número entero de pesos${minimo > 0 ? ' mayor que 0' : ', mayor o igual a 0'}.`];
}

/** Suma ≤ 100 %, salvo excepción justificada y confirmada. Bajar una suma ya excedida siempre se permite. */
function reglaSuma(antesPb: number, despuesPb: number, exc?: SolicitudExcepcion): EvaluacionCambio {
  if (despuesPb <= MAX_PB || despuesPb <= antesPb) return { errores: [], advertencias: [], requiereExcepcion: false };
  const errores: string[] = [];
  const advertencias: string[] = [];
  if (!exc?.usar) {
    errores.push(
      `La suma de porcentajes quedaría en ${pct(despuesPb)}. El máximo es 100 %, salvo una excepción justificada.`,
    );
  } else {
    if (exc.justificacion.trim().length < JUSTIFICACION_EXCEPCION_MINIMA) {
      errores.push(`Justifica la excepción (mínimo ${JUSTIFICACION_EXCEPCION_MINIMA} caracteres).`);
    }
    if (!exc.confirmada) errores.push('Confirma como Coordinador que autorizas superar el 100 %.');
    if (!errores.length) {
      advertencias.push(`Se registrará una excepción permanente en la bitácora: la suma quedará en ${pct(despuesPb)}.`);
    }
  }
  return { errores, advertencias, requiereExcepcion: true };
}

function unir(...e: Evaluacion[]): EvaluacionCambio {
  return {
    errores: e.flatMap((x) => x.errores),
    advertencias: e.flatMap((x) => x.advertencias),
    requiereExcepcion: e.some((x) => (x as EvaluacionCambio).requiereExcepcion),
  };
}

export interface RubroDisponible {
  codigo: string;
  estado: 'ACTIVO' | 'INACTIVO';
}

export function validarAsociacion(
  c: ConfigPresupuestal,
  catalogo: RubroDisponible[],
  d: LineaRubro,
  exc?: SolicitudExcepcion,
): EvaluacionCambio {
  const errores: string[] = [];
  const rubro = catalogo.find((r) => r.codigo === d.codigo);
  if (!rubro) errores.push('Elige un rubro del catálogo.');
  else if (rubro.estado !== 'ACTIVO') errores.push(`${d.codigo} está inactivo en el catálogo.`);
  if (c.lineas.some((l) => l.codigo === d.codigo)) errores.push(`${d.codigo} ya está asociado a esta emergencia.`);
  errores.push(...validarPb(d.porcentajePb), ...validarMonto(d.asignado, 'El valor asignado'));
  if (!errores.length) {
    const t = tope(bolsaTotal(c.compromisos), d.porcentajePb);
    if (d.asignado > t) errores.push(`El valor asignado (${cop(d.asignado)}) supera el tope (${cop(t)}).`);
  }
  const suma = sumaPb(c.lineas);
  return unir({ errores, advertencias: [] }, reglaSuma(suma, suma + (errores.length ? 0 : d.porcentajePb), exc));
}

/**
 * Cambia porcentaje y/o valor asignado de un rubro.
 * En SOBRE_TOPE: se conserva lo asignado, no se permite aumentarlo, sí reducirlo o subir el porcentaje.
 */
export function validarModificacion(
  c: ConfigPresupuestal,
  codigo: string,
  d: { porcentajePb: number; asignado: number },
  exc?: SolicitudExcepcion,
): EvaluacionCambio {
  const linea = c.lineas.find((l) => l.codigo === codigo);
  if (!linea) return { errores: [`${codigo} no está asociado a esta emergencia.`], advertencias: [], requiereExcepcion: false };

  const errores = [...validarPb(d.porcentajePb), ...validarMonto(d.asignado, 'El valor asignado')];
  if (errores.length) return { errores, advertencias: [], requiereExcepcion: false };
  if (d.porcentajePb === linea.porcentajePb && d.asignado === linea.asignado) {
    return { errores: ['No hay cambios.'], advertencias: [], requiereExcepcion: false };
  }

  const bolsa = bolsaTotal(c.compromisos);
  const antes = calcularLinea(bolsa, linea);
  const despues = calcularLinea(bolsa, { ...linea, ...d });
  const advertencias: string[] = [];

  if (d.asignado > linea.asignado) {
    if (antes.estado === 'SOBRE_TOPE') {
      errores.push(`${codigo} está SOBRE TOPE: no se puede aumentar el valor asignado. Puedes reducirlo o subir el porcentaje.`);
    } else if (despues.estado === 'SOBRE_TOPE') {
      errores.push(`El valor asignado (${cop(d.asignado)}) supera el tope (${cop(despues.tope)}).`);
    }
  } else if (despues.estado === 'SOBRE_TOPE') {
    if (antes.estado !== 'SOBRE_TOPE') {
      errores.push(
        `El nuevo porcentaje deja el tope (${cop(despues.tope)}) por debajo de lo asignado (${cop(d.asignado)}). Reduce primero el valor asignado.`,
      );
    } else if (despues.exceso > antes.exceso) {
      errores.push('El cambio aumenta el exceso sobre el tope.');
    } else {
      advertencias.push(`Sigue SOBRE TOPE por ${cop(despues.exceso)}; los incrementos siguen bloqueados.`);
    }
  }
  if (!errores.length && antes.estado === 'SOBRE_TOPE' && despues.estado === 'DENTRO_DEL_TOPE') {
    advertencias.push(`${codigo} vuelve a quedar DENTRO DEL TOPE.`);
  }

  const suma = sumaPb(c.lineas);
  return unir({ errores, advertencias }, reglaSuma(suma, suma - linea.porcentajePb + d.porcentajePb, exc));
}

/** Mueve puntos porcentuales entre rubros o desde/hacia la reserva. No aumenta la suma total. */
export function validarReasignacion(c: ConfigPresupuestal, origen: string, destino: string, pb: number): Evaluacion {
  const errores: string[] = [];
  if (!origen || !destino) errores.push('Elige origen y destino.');
  if (origen && origen === destino) errores.push('El origen y el destino deben ser distintos.');
  if (!Number.isInteger(pb) || pb <= 0) errores.push('Indica cuántos puntos porcentuales mover (mayor que 0).');
  if (errores.length) return { errores, advertencias: [] };

  const lineaOrigen = c.lineas.find((l) => l.codigo === origen);
  const disponible = origen === RESERVA ? MAX_PB - sumaPb(c.lineas) : lineaOrigen?.porcentajePb;
  if (disponible === undefined) errores.push(`${origen} no está asociado a esta emergencia.`);
  else if (pb > disponible) errores.push(`El origen solo tiene ${pct(Math.max(0, disponible))} para mover.`);
  if (destino !== RESERVA && !c.lineas.some((l) => l.codigo === destino)) {
    errores.push(`${destino} no está asociado a esta emergencia.`);
  }
  if (errores.length || !lineaOrigen) return { errores, advertencias: [] };

  const bolsa = bolsaTotal(c.compromisos);
  const antes = calcularLinea(bolsa, lineaOrigen);
  const despues = calcularLinea(bolsa, { ...lineaOrigen, porcentajePb: lineaOrigen.porcentajePb - pb });
  if (despues.estado === 'SOBRE_TOPE' && (antes.estado !== 'SOBRE_TOPE' || despues.exceso > antes.exceso)) {
    errores.push(
      `${origen} quedaría con un tope (${cop(despues.tope)}) por debajo de lo asignado (${cop(despues.asignado)}).`,
    );
  }
  return { errores, advertencias: [] };
}

export function validarQuitar(c: ConfigPresupuestal, codigo: string): Evaluacion {
  const l = c.lineas.find((x) => x.codigo === codigo);
  if (!l) return { errores: [`${codigo} no está asociado a esta emergencia.`], advertencias: [] };
  if (l.asignado > 0) {
    return { errores: [`${codigo} tiene ${cop(l.asignado)} asignados. Reduce el valor asignado a 0 antes de quitarlo.`], advertencias: [] };
  }
  return { errores: [], advertencias: [`Su ${pct(l.porcentajePb)} pasará a la reserva sin distribuir.`] };
}

export function validarNuevoCompromiso(d: { aportante: string; monto: number }): Evaluacion {
  const n = d.aportante.trim().length;
  return {
    errores: [
      ...(n < 3 || n > 120 ? ['Aportante: entre 3 y 120 caracteres.'] : []),
      ...validarMonto(d.monto, 'El monto', 1),
    ],
    advertencias: ['Queda PRESENTADO: no suma a la Bolsa Total hasta que se verifique.'],
  };
}

export function validarVerificacion(c: ConfigPresupuestal, id: string): Evaluacion {
  const x = c.compromisos.find((k) => k.id === id);
  if (!x) return { errores: [`No existe el compromiso ${id}.`], advertencias: [] };
  if (x.estado !== 'PRESENTADO') return { errores: [`Solo se verifica un compromiso PRESENTADO (está ${x.estado}).`], advertencias: [] };
  const nueva = bolsaTotal(c.compromisos) + x.monto;
  return { errores: [], advertencias: [`La Bolsa Total pasará a ${cop(nueva)} y los topes se recalcularán.`] };
}

export function validarAnulacion(c: ConfigPresupuestal, id: string): Evaluacion {
  const x = c.compromisos.find((k) => k.id === id);
  if (!x) return { errores: [`No existe el compromiso ${id}.`], advertencias: [] };
  if (x.estado === 'ANULADO') return { errores: ['El compromiso ya está anulado.'], advertencias: [] };
  if (x.estado === 'PRESENTADO') return { errores: [], advertencias: ['No sumaba a la Bolsa Total: los topes no cambian.'] };
  const nueva = bolsaTotal(c.compromisos) - x.monto;
  const advertencias = [`La Bolsa Total bajará a ${cop(nueva)} y los topes se recalcularán.`];
  for (const l of rubrosQuePasanASobreTope(c, nueva)) {
    advertencias.push(
      `${l.codigo} quedará SOBRE TOPE: ${cop(l.asignado)} asignados frente a un tope de ${cop(l.tope)}. ` +
        'Se conserva lo asignado y se bloquean los incrementos.',
    );
  }
  return { errores: [], advertencias };
}

// ---------- Aplicar cambios (devuelven una configuración nueva) ----------

export function aplicarAsociacion(c: ConfigPresupuestal, d: LineaRubro): ConfigPresupuestal {
  return { ...c, lineas: [...c.lineas, { ...d }] };
}

export function aplicarModificacion(
  c: ConfigPresupuestal,
  codigo: string,
  d: { porcentajePb: number; asignado: number },
): ConfigPresupuestal {
  return { ...c, lineas: c.lineas.map((l) => (l.codigo === codigo ? { ...l, ...d } : l)) };
}

export function aplicarReasignacion(c: ConfigPresupuestal, origen: string, destino: string, pb: number): ConfigPresupuestal {
  return {
    ...c,
    lineas: c.lineas.map((l) =>
      l.codigo === origen
        ? { ...l, porcentajePb: l.porcentajePb - pb }
        : l.codigo === destino
          ? { ...l, porcentajePb: l.porcentajePb + pb }
          : l,
    ),
  };
}

export function aplicarQuitar(c: ConfigPresupuestal, codigo: string): ConfigPresupuestal {
  return { ...c, lineas: c.lineas.filter((l) => l.codigo !== codigo) };
}

export function aplicarCompromiso(c: ConfigPresupuestal, x: Compromiso): ConfigPresupuestal {
  return { ...c, compromisos: [...c.compromisos, x] };
}

export function aplicarCambioCompromiso(c: ConfigPresupuestal, id: string, cambio: Partial<Compromiso>): ConfigPresupuestal {
  return { ...c, compromisos: c.compromisos.map((x) => (x.id === id ? { ...x, ...cambio } : x)) };
}

// ---------- Formato para mensajes ----------

export function pct(pb: number): string {
  return `${(pb / 100).toLocaleString('es-CO', { maximumFractionDigits: 2 })} %`;
}

export function cop(n: number): string {
  return n.toLocaleString('es-CO', { style: 'currency', currency: 'COP', maximumFractionDigits: 0 });
}

// ---------- Modelo anterior (v1, una sola Bolsa global), solo para migrar ----------

export interface RubroV1 {
  id: string;
  nombre: string;
  descripcion: string;
  porcentajePb: number;
  asignado: number;
}

export interface EstadoRubrosV1 {
  bolsaTotal: number;
  rubros: RubroV1[];
}

export function esEstadoV1(x: unknown): x is EstadoRubrosV1 {
  const e = x as EstadoRubrosV1;
  return (
    !!e &&
    Number.isSafeInteger(e.bolsaTotal) &&
    Array.isArray(e.rubros) &&
    e.rubros.every((r) => typeof r.id === 'string' && Number.isInteger(r.porcentajePb) && Number.isSafeInteger(r.asignado))
  );
}
