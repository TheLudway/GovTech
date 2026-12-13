import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, catchError, throwError } from 'rxjs';

// Tipos de GET /api/emergencia/procesos según el OpenAPI de la API del equipo
// (http://10.23.184.77:8000/openapi.json). No hay endpoints para crear emergencias.

export type NivelEmergencia = 'CONFIRMADO' | 'PROBABLE' | 'POR_CONFIRMAR';

export interface EntidadCompradoraDTO {
  nombre: string;
  nit: string | null;
  departamento: string | null;
  municipio: string | null;
}

export interface ClasificacionEmergenciaDTO {
  nivel: NivelEmergencia;
  puntaje: number;
  metodo: string;
  rubro_sugerido: { id: string; nombre: string };
  evidencias: string[];
}

export interface ProcesoEmergenciaItemDTO {
  id: string;
  plataforma: string;
  notice_uid: string | null;
  referencia: string | null;
  url_secop: string | null;
  entidad: EntidadCompradoraDTO;
  objeto: string;
  descripcion: string | null;
  modalidad: string | null;
  justificacion_modalidad: string | null;
  unspsc_code: string | null;
  valor_base_cop: number;
  estado_proceso: string | null;
  estado_apertura: string | null;
  adjudicado: boolean;
  fecha_publicacion: string | null;
  fecha_cierre_ofertas: string | null;
  clasificacion_emergencia: ClasificacionEmergenciaDTO;
  bidders_resumen: { estado_sobres: 'SOBRES_SELLADOS' | 'OFERTAS_ABIERTAS'; proveedores_respondientes_reportados: number };
}

export interface ListadoProcesosEmergenciaResponse {
  as_of: string | null;
  resumen: {
    total_procesos: number;
    monto_estimado_total_cop: number;
    confirmados: number;
    probables: number;
    por_confirmar: number;
  };
  items: ProcesoEmergenciaItemDTO[];
}

export type VeredictoBidder = 'VALIDADO' | 'ALERTA_PREVENTIVA' | 'BLOQUEO_DURO' | 'PENDIENTE_REVISION_HUMANA';

export interface BidderEnriquecidoDTO {
  id: string;
  razon_social: string;
  documento_nit: string | null;
  tipo_documento: string | null;
  puntaje_oferta: string | null;
  adjudicado: boolean | null;
  numero_contrato: string | null;
  control_previo: {
    veredicto: VeredictoBidder;
    estado_fuentes: 'VERIFICADA' | 'PENDIENTE_FALLA_FUENTE' | 'SIN_DOCUMENTO_TRIBUTARIO' | 'NO_CONSULTADA';
    estado_matricula_rues: string | null;
    fecha_constitucion_rues: string | null;
    creada_post_sismo: boolean;
    contratos_previos_secop: number | null;
    sanciones_secop: number | null;
    es_pep_o_vinculado: boolean | null;
    alertas: string[];
  };
}

export interface DetalleProcesoBiddersResponse {
  as_of: string | null;
  proceso: ProcesoEmergenciaItemDTO;
  estado_sobres: 'SOBRES_SELLADOS' | 'OFERTAS_ABIERTAS';
  mensaje_sobres: string | null;
  bidders_total: number;
  bidders_con_alertas: number;
  bidders: BidderEnriquecidoDTO[];
}

export interface FiltrosBusqueda {
  busqueda: string;
  fechaDesde?: string | null;
  fechaHasta?: string | null;
  nivel?: NivelEmergencia | null;
  departamento?: string | null;
  soloActivos?: boolean;
  limit?: number;
}

/** Ruta del proxy de desarrollo (proxy.conf.mjs) hacia la API del equipo. */
export const API_BASE = '/api';

@Injectable({ providedIn: 'root' })
export class EmergenciaApiService {
  private readonly http = inject(HttpClient);

  buscarProcesos(f: FiltrosBusqueda): Observable<ListadoProcesosEmergenciaResponse> {
    let params = new HttpParams().set('busqueda', f.busqueda.trim());
    if (f.fechaDesde) params = params.set('fecha_desde', f.fechaDesde);
    if (f.fechaHasta) params = params.set('fecha_hasta', f.fechaHasta);
    if (f.nivel) params = params.set('nivel', f.nivel);
    if (f.departamento?.trim()) params = params.set('departamento', f.departamento.trim());
    params = params.set('solo_activos', String(f.soloActivos ?? false)).set('limit', String(f.limit ?? 30));

    return this.http
      .get<ListadoProcesosEmergenciaResponse>(`${API_BASE}/emergencia/procesos`, { params })
      .pipe(catchError((e: HttpErrorResponse) => throwError(() => new Error(mensajeErrorApi(e)))));
  }

  /** Detalle 1:N del proceso con sus oferentes y el control previo en vivo de cada uno. */
  detalleProceso(id: string): Observable<DetalleProcesoBiddersResponse> {
    return this.http
      .get<DetalleProcesoBiddersResponse>(`${API_BASE}/emergencia/procesos/${encodeURIComponent(id)}`)
      .pipe(
        catchError((e: HttpErrorResponse) =>
          throwError(() => new Error(e.status === 404 ? 'Croma no encontró ese proceso en SECOP.' : mensajeErrorApi(e))),
        ),
      );
  }
}

export function mensajeErrorApi(e: HttpErrorResponse): string {
  if (e.status === 0) return 'No se pudo conectar con la API de procesos. ¿Está corriendo ng serve y hay acceso a la red interna?';
  if (e.status >= 200 && e.status < 300) {
    // Respondió, pero no con JSON: casi siempre es el index.html de Angular porque el proxy /api no está activo.
    return 'La API respondió con una página en lugar de datos. Reinicia "npm start" para que cargue el proxy /api (proxy.conf.mjs).';
  }
  if (e.status === 422) {
    const detalle = (e.error?.detail as { loc?: unknown[]; msg?: string }[] | undefined)
      ?.map((d) => `${(d.loc ?? []).slice(-1)[0] ?? ''}: ${d.msg ?? ''}`)
      .join('; ');
    return `La API rechazó los filtros${detalle ? ` (${detalle})` : ''}.`;
  }
  if (e.status === 502) return 'La API no pudo consultar su fuente externa (Croma). Intenta más tarde.';
  if (e.status >= 500) return 'La API de procesos falló. Intenta más tarde.';
  return `Error ${e.status} consultando la API de procesos.`;
}
