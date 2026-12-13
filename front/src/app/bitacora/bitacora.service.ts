import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { ErrorDeValidacion } from '../comun';
import { EntradaBitacora, FiltrosBitacora, IntegridadBitacora, NuevaEntrada, PaginaBitacora } from './bitacora';

/** Ruta del proxy de desarrollo (proxy.conf.mjs) hacia la API del equipo. */
export const BITACORA_URL = '/api/bitacora';

/**
 * Cliente delgado de la Bitácora Auditable del backend. No guarda entradas ni calcula huellas:
 * cada lectura va al servidor y cada evento se anexa allí. Si el servidor no lo registra, el
 * evento no existe, y quien llama no debe aplicar el cambio (ADR 0002).
 */
@Injectable({ providedIn: 'root' })
export class BitacoraService {
  private readonly http = inject(HttpClient);

  /** Anexa un evento. Lanza ErrorDeValidacion si el servidor no lo registra. */
  async anexar(nueva: NuevaEntrada): Promise<EntradaBitacora> {
    const emergenciaId = nueva.datos['emergenciaId'];
    const cuerpo = {
      tipo_evento: nueva.tipo,
      responsable: `${nueva.usuario} · ${nueva.perfil}`,
      resumen: nueva.descripcion,
      motivo: nueva.motivo,
      emergencia_id: typeof emergenciaId === 'string' && emergenciaId ? emergenciaId : null,
      datos: nueva.datos,
    };
    try {
      return await firstValueFrom(this.http.post<EntradaBitacora>(`${BITACORA_URL}/eventos`, cuerpo));
    } catch (e) {
      throw new ErrorDeValidacion([`No se pudo registrar en la Bitácora: ${motivoError(e)} El cambio no se aplicó.`]);
    }
  }

  /** Consulta una página de la Bitácora con la integridad de la cadena completa. */
  async consultar(f: FiltrosBitacora = {}): Promise<PaginaBitacora> {
    let params = new HttpParams();
    for (const t of f.tipos ?? []) if (t) params = params.append('tipo_evento', t);
    if (f.origen) params = params.set('origen', f.origen);
    if (f.emergenciaId) params = params.set('emergencia_id', f.emergenciaId);
    if (f.desde) params = params.set('desde', f.desde);
    if (f.hasta) params = params.set('hasta', f.hasta);
    if (f.offset) params = params.set('offset', String(f.offset));
    if (f.limit) params = params.set('limit', String(f.limit));
    if (f.orden) params = params.set('orden', f.orden);
    try {
      return await firstValueFrom(this.http.get<PaginaBitacora>(BITACORA_URL, { params }));
    } catch (e) {
      throw new ErrorDeValidacion([`No se pudo leer la Bitácora: ${motivoError(e)}`]);
    }
  }

  /** Pide al servidor recalcular toda la cadena de huellas. */
  async integridad(): Promise<IntegridadBitacora> {
    try {
      return await firstValueFrom(this.http.get<IntegridadBitacora>(`${BITACORA_URL}/integridad`));
    } catch (e) {
      throw new ErrorDeValidacion([`No se pudo verificar la Bitácora: ${motivoError(e)}`]);
    }
  }
}

function motivoError(e: unknown): string {
  if (!(e instanceof HttpErrorResponse)) return 'error inesperado.';
  if (e.status === 0) return 'no hay conexión con la API.';
  if (e.status >= 200 && e.status < 300) return 'la API respondió con una página en lugar de datos (reinicia "npm start").';
  if (e.status === 404) return 'la API no tiene el endpoint de Bitácora (¿backend sin actualizar?).';
  const detalle = (e.error as { detail?: unknown } | null)?.detail;
  if (typeof detalle === 'string') return `${detalle}.`;
  if (Array.isArray(detalle)) {
    return `${detalle.map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(-1)[0] ?? ''}: ${d.msg ?? ''}`).join('; ')}.`;
  }
  return `error ${e.status}.`;
}
