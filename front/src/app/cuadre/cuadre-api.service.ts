import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

/** Ruta del proxy de desarrollo (proxy.conf.mjs) hacia la API del equipo. */
export const CUADRE_URL = '/api/cuadre';

export type EstadoCondicionCuadre = 'CUMPLE' | 'ALERTA_PREVENTIVA' | 'BLOQUEO_DURO';

export interface CondicionCuadre {
  nombre: string;
  estado: EstadoCondicionCuadre;
  detalle: string;
}

export interface ExcepcionCuadre {
  asignacion_id: string;
  justificacion: string;
  actor_responsable: string;
  coordinador_responsable: string;
  fecha: string;
}

export interface Cuadre {
  asignacion_id: string;
  emergencia_id: string;
  rubro_codigo: string;
  monto_asignado_cop: number;
  monto_facturado_cop: number;
  monto_recibido_cop: number;
  condiciones: CondicionCuadre[];
  bloqueos_duros: string[];
  alertas_preventivas: string[];
  excepcion: ExcepcionCuadre | null;
  autorizacion_giro_habilitada: boolean;
}

export interface RubroCuadreResumen {
  emergencia_id: string;
  rubro_codigo: string;
  total_operaciones: number;
  operaciones_en_regla: number;
  operaciones_con_alerta: number;
  operaciones_bloqueadas: number;
  cuadres: Cuadre[];
}

export interface NuevaExcepcionCuadre {
  justificacion: string;
  actorResponsable: string;
  coordinadorResponsable: string;
}

/**
 * Cliente delgado del Cuadre Permanente (#29): el backend calcula todo en vivo (nunca lo
 * simula ni lo guarda aquí); este servicio solo consulta y anexa excepciones.
 */
@Injectable({ providedIn: 'root' })
export class CuadreApiService {
  private readonly http = inject(HttpClient);

  async cuadrePorRubro(emergenciaId: string, rubroCodigo: string): Promise<RubroCuadreResumen> {
    const params = new HttpParams().set('emergencia_id', emergenciaId);
    try {
      return await firstValueFrom(
        this.http.get<RubroCuadreResumen>(`${CUADRE_URL}/rubros/${rubroCodigo}`, { params }),
      );
    } catch (e) {
      throw new Error(`No se pudo consultar el Cuadre del Rubro '${rubroCodigo}': ${motivoError(e)}`);
    }
  }

  async registrarExcepcion(asignacionId: string, nueva: NuevaExcepcionCuadre): Promise<ExcepcionCuadre> {
    const cuerpo = {
      justificacion: nueva.justificacion,
      actor_responsable: nueva.actorResponsable,
      coordinador_responsable: nueva.coordinadorResponsable,
    };
    try {
      return await firstValueFrom(
        this.http.post<ExcepcionCuadre>(`${CUADRE_URL}/asignaciones/${asignacionId}/excepcion`, cuerpo),
      );
    } catch (e) {
      throw new Error(`No se pudo registrar la excepción: ${motivoError(e)}`);
    }
  }
}

function motivoError(e: unknown): string {
  if (!(e instanceof HttpErrorResponse)) return 'error inesperado.';
  if (e.status === 0) return 'no hay conexión con la API.';
  if (e.status >= 200 && e.status < 300) return 'la API respondió con una página en lugar de datos (reinicia "npm start").';
  if (e.status === 404) return 'la API no tiene el endpoint de Cuadre (¿backend sin actualizar?).';
  const detalle = (e.error as { detail?: unknown } | null)?.detail;
  if (typeof detalle === 'string') return `${detalle}.`;
  if (detalle && typeof detalle === 'object' && 'mensaje' in detalle) return `${(detalle as { mensaje: string }).mensaje}.`;
  return `error ${e.status}.`;
}
