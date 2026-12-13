import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, catchError, throwError } from 'rxjs';

// Tipos de POST /api/factura/procesar según el OpenAPI de la API del equipo
// (http://10.23.184.77:8000/openapi.json) y Documentacion_Endpoint_Factura_API.md.

export type DecisionServicio = 'APROBADO' | 'NO_APROBADO' | 'SOLICITUD_COORDINADOR' | 'APROBADO_CON_TOPE';

export interface DatosOcr {
  nit_emisor: string;
  razon_social_emisor: string;
  /** DD/MM/AAAA tal como la lee el servicio. */
  fecha_emision: string;
  monto_total: number;
  concepto_o_rubro: string;
  numero_factura: string;
  /** "NO_APLICABLE" cuando el PDF no trae CUFE. */
  cufe: string;
  departamento: string;
}

export interface ResultadoValidacion {
  decision_definitiva: DecisionServicio;
  motivo_decision: string;
  pode_contratar_automaticamente: boolean;
  requiere_revision_coordinador: boolean;
  bloqueo_duro_legal: boolean;
  monto_aprobado_cop: number;
  sobrecosto_pct: number;
  observaciones: string;
  /** Número de fuentes validadas (RUES, DIAN, SECOP). */
  fuentes_consultadas: number;
}

export interface RespuestaProcesamiento {
  datos_ocr: DatosOcr;
  resultado_validacion: ResultadoValidacion;
  tiempo_procesamiento_segundos?: number | null;
  metodo_procesamiento?: string;
  fuentes_adicionales?: string[] | null;
}

/** Ruta del proxy de desarrollo (proxy.conf.mjs), que agrega la llave de Groq. */
export const FACTURA_URL = '/api/factura/procesar';

@Injectable({ providedIn: 'root' })
export class FacturaApiService {
  private readonly http = inject(HttpClient);

  /** La llave de Groq no se envía desde aquí: la agrega el proxy desde GROQ_API_KEY. */
  procesar(pdfBase64: string): Observable<RespuestaProcesamiento> {
    return this.http
      .post<RespuestaProcesamiento>(FACTURA_URL, { pdf_base64: pdfBase64 })
      .pipe(catchError((e: HttpErrorResponse) => throwError(() => new Error(mensajeErrorFactura(e)))));
  }
}

/** Saca un texto legible del cuerpo de un error, venga como texto o como objeto. */
export function textoDeError(cuerpo: unknown): string {
  if (!cuerpo) return '';
  if (typeof cuerpo === 'string') {
    try {
      return textoDeError(JSON.parse(cuerpo));
    } catch {
      return cuerpo.trim();
    }
  }
  const o = cuerpo as { detail?: unknown; message?: unknown; error?: unknown; text?: unknown };
  if (Array.isArray(o.detail)) {
    return o.detail.map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(-1)[0] ?? ''}: ${d.msg ?? ''}`).join('; ');
  }
  for (const v of [o.detail, o.message, o.error]) if (typeof v === 'string' && v.trim()) return v.trim();
  return '';
}

export function mensajeErrorFactura(e: HttpErrorResponse): string {
  const detalle = textoDeError(e.error);
  const extra = detalle ? ` Detalle: ${detalle}` : '';

  if (e.status === 0) return 'No se pudo conectar con la API de facturas. ¿Está corriendo ng serve y hay acceso a la red interna?';
  if (e.status >= 200 && e.status < 300) {
    // Respondió, pero no con JSON: casi siempre es el index.html de Angular porque el proxy no cargó.
    return 'La API respondió con una página en lugar de datos. Reinicia "npm start" para que cargue el proxy (proxy.conf.mjs).';
  }
  if (e.status === 400) {
    if (/groq/i.test(detalle)) {
      return 'Falta la llave de Groq. Define GROQ_API_KEY en front/.env y reinicia "npm start".';
    }
    if (/pdf/i.test(detalle)) return `El servicio no pudo leer el PDF.${extra}`;
    return `El servicio rechazó la solicitud.${extra}`;
  }
  if (e.status === 413) return 'El PDF es demasiado grande. El máximo es 10 MB.';
  if (e.status === 422) return `El servicio rechazó los datos enviados.${extra}`;
  if (e.status === 502 || e.status === 503 || e.status === 504) {
    return `No se pudo llegar al servicio de facturas.${extra || ' Intenta más tarde.'}`;
  }
  if (e.status >= 500) {
    return `El servicio falló al leer o validar la factura (OCR, Groq, RUES, DIAN o SECOP). Intenta de nuevo.${extra}`;
  }
  return `Error ${e.status} procesando la factura.${extra}`;
}
