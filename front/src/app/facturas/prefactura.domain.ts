// Prefactura: PDF cargado por el proveedor, leído y validado por el servicio de facturas.
// Es una PREFACTURA y no una Factura (GLOSSARY.md): la Factura es el documento tributario con CUFE
// validable ante la DIAN, y un PDF no lo reemplaza. Mientras no haya CUFE verificado, no pasa a Factura.
//
// Funciones puras: no dependen de Angular ni del almacenamiento.

import { DatosOcr, DecisionServicio, ResultadoValidacion } from './factura-api.service';

export const PDF_MAX_BYTES = 10 * 1024 * 1024;

/** Del PDF solo se guardan metadatos y la huella SHA-256; el archivo no se almacena. */
export interface ArchivoPdf {
  nombre: string;
  tamanoBytes: number;
  sha256: string;
}

export interface Prefactura {
  id: string;
  emergenciaId: string;
  rubroCodigo: string;
  archivo: ArchivoPdf;
  datos: DatosOcr;
  resultado: ResultadoValidacion;
  procesamiento: { segundos: number | null; metodo: string | null; fuentesAdicionales: string[] };
  /** Una prefactura no es una factura: el CUFE no está verificado ante la DIAN. */
  estado: 'PREFACTURA';
  tieneCufe: boolean;
  cargadaPor: string;
  cargadaPorCorreo: string;
  cargadaEn: string;
}

export interface EntradaRegistro {
  emergenciaId: string;
  rubroCodigo: string;
  archivo: ArchivoPdf;
  datos: DatosOcr;
  resultado: ResultadoValidacion;
  /** El proveedor confirma que los datos leídos coinciden con su factura. */
  confirmada: boolean;
}

export interface Evaluacion {
  errores: string[];
  advertencias: string[];
}

/** Cómo se presenta cada decisión del servicio con el vocabulario de GLOSSARY.md. */
export const DECISIONES: Record<DecisionServicio, { etiqueta: string; glosario: string; clase: string; icono: string; nota: string }> = {
  APROBADO: {
    etiqueta: 'Sin alertas',
    glosario: 'Aprobada por el servicio',
    clase: 'bg-success-subtle text-success-emphasis',
    icono: 'bi-check-circle',
    nota: 'Pasó RUES, DIAN y los topes de SECOP.',
  },
  APROBADO_CON_TOPE: {
    etiqueta: 'Alerta preventiva',
    glosario: 'Aprobada con tope por sobrecosto',
    clase: 'bg-warning-subtle text-warning-emphasis',
    icono: 'bi-exclamation-circle',
    nota: 'Sobrecosto entre 5 % y 20 %: solo se aprueba hasta el tope.',
  },
  SOLICITUD_COORDINADOR: {
    etiqueta: 'Revisión humana',
    glosario: 'Pendiente de revisión humana',
    clase: 'bg-warning-subtle text-warning-emphasis',
    icono: 'bi-person-check',
    nota: 'Sobrecosto superior al 20 %: la decide el Coordinador.',
  },
  NO_APROBADO: {
    etiqueta: 'Bloqueo duro',
    glosario: 'No aprobada',
    clase: 'bg-danger text-white',
    icono: 'bi-slash-circle',
    nota: 'Proveedor inactivo en RUES: bloqueo legal.',
  },
};

// ---------- Normalización ----------

/** NIT sin puntos, espacios ni dígito de verificación: "800.045.276-1" → "800045276". */
export function normalizarNit(nit: string): string {
  return (nit ?? '').split('-')[0].replace(/\D/g, '');
}

/** Número de factura comparable: "FE 107" y "fe-107" son el mismo. */
export function normalizarNumero(numero: string): string {
  return (numero ?? '').toUpperCase().replace(/[^A-Z0-9]/g, '');
}

/** Un CUFE de la DIAN es hexadecimal (SHA-384, 96 caracteres). "NO_APLICABLE" o vacío = no hay. */
export function tieneCufe(cufe: string): boolean {
  return /^[0-9a-f]{64,128}$/i.test((cufe ?? '').trim());
}

export function normalizarCufe(cufe: string): string {
  return (cufe ?? '').trim().toLowerCase();
}

// ---------- Validaciones ----------

export function validarArchivo(a: { nombre: string; tamanoBytes: number }): string[] {
  const e: string[] = [];
  if (!/\.pdf$/i.test(a.nombre)) e.push('El archivo debe ser un PDF.');
  if (!(a.tamanoBytes > 0)) e.push('El PDF está vacío.');
  else if (a.tamanoBytes > PDF_MAX_BYTES) e.push('El PDF pesa más de 10 MB.');
  return e;
}

/** Busca una prefactura ya cargada con el mismo PDF, el mismo emisor y número, o el mismo CUFE. */
export function buscarDuplicada(existentes: Prefactura[], datos: DatosOcr, sha256: string): { prefactura: Prefactura; motivo: string } | null {
  const nit = normalizarNit(datos.nit_emisor);
  const numero = normalizarNumero(datos.numero_factura);
  const cufe = tieneCufe(datos.cufe) ? normalizarCufe(datos.cufe) : null;
  for (const p of existentes) {
    if (p.archivo.sha256 === sha256) return { prefactura: p, motivo: 'el mismo archivo PDF' };
    if (cufe && p.tieneCufe && normalizarCufe(p.datos.cufe) === cufe) return { prefactura: p, motivo: 'el mismo CUFE' };
    if (nit && numero && normalizarNit(p.datos.nit_emisor) === nit && normalizarNumero(p.datos.numero_factura) === numero) {
      return { prefactura: p, motivo: 'el mismo emisor y número de factura' };
    }
  }
  return null;
}

export interface ContextoRubro {
  codigo: string;
  nombre: string;
  /** Cupo disponible del rubro en pesos. */
  cupo: number;
}

/**
 * Reglas para guardar una prefactura. Los errores impiden guardar; las advertencias solo informan:
 * una prefactura con alertas igual queda registrada para que el Coordinador la revise.
 */
export function evaluarRegistro(e: EntradaRegistro, existentes: Prefactura[], rubros: ContextoRubro[]): Evaluacion {
  const errores: string[] = [];
  const advertencias: string[] = [];

  if (!e.emergenciaId) errores.push('Selecciona la emergencia en Rubros y topes.');
  const rubro = rubros.find((r) => r.codigo === e.rubroCodigo);
  if (!rubro) errores.push('Elige el rubro al que corresponde la prefactura.');

  errores.push(...validarArchivo({ nombre: e.archivo.nombre, tamanoBytes: e.archivo.tamanoBytes }));
  if (!/^[0-9a-f]{64}$/.test(e.archivo.sha256)) errores.push('No se pudo calcular la huella del PDF.');

  const d = e.datos;
  if (!normalizarNit(d.nit_emisor)) errores.push('El servicio no pudo leer el NIT del emisor. Revisa que el PDF sea legible.');
  if (!normalizarNumero(d.numero_factura)) errores.push('El servicio no pudo leer el número de la factura.');
  if (!(d.monto_total > 0)) errores.push('El servicio no pudo leer un monto total válido.');

  const dup = buscarDuplicada(existentes, d, e.archivo.sha256);
  if (dup) errores.push(`Ya está cargada como ${dup.prefactura.id}: ${dup.motivo}.`);

  if (!e.confirmada) errores.push('Confirma que los datos leídos coinciden con tu factura.');

  if (!tieneCufe(d.cufe)) {
    advertencias.push('Sin CUFE verificable: queda como prefactura. Solo pasa a factura cuando se verifique ante la DIAN.');
  }
  if (rubro && d.monto_total > rubro.cupo) {
    advertencias.push(
      `El monto (${cop(d.monto_total)}) supera el cupo disponible de ${rubro.nombre} (${cop(rubro.cupo)}).`,
    );
  }
  if (e.resultado.decision_definitiva !== 'APROBADO') {
    advertencias.push(`El servicio no la aprobó sin alertas: ${DECISIONES[e.resultado.decision_definitiva].glosario.toLowerCase()}.`);
  }
  return { errores, advertencias };
}

export function siguienteId(existentes: Prefactura[]): string {
  const n = existentes.reduce((max, p) => Math.max(max, Number(p.id.replace(/\D/g, '')) || 0), 0) + 1;
  return `PRE-${String(n).padStart(3, '0')}`;
}

export function cop(n: number): string {
  return n.toLocaleString('es-CO', { style: 'currency', currency: 'COP', maximumFractionDigits: 0 });
}
