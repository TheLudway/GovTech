import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, catchError, map, throwError } from 'rxjs';
import { BusquedaEmpresas, Empresa, ErrorCroma, PaginaCroma, RespuestaCroma } from './empresa.model';

/** Ruta del proxy de desarrollo (proxy.conf.mjs) que reenvía a https://api.croma.run. */
export const CROMA_BASE = '/croma';

@Injectable({ providedIn: 'root' })
export class EmpresasService {
  private readonly http = inject(HttpClient);

  buscar(filtros: BusquedaEmpresas): Observable<PaginaCroma<Empresa>> {
    return this.http
      .post<RespuestaCroma<PaginaCroma<Empresa>>>(
        `${CROMA_BASE}/co/supersociedades/companies-search/v1`,
        limpiar(filtros),
      )
      .pipe(
        map((r) => r.data),
        catchError((e: HttpErrorResponse) => throwError(() => new Error(mensajeDeError(e)))),
      );
  }
}

/** Quita campos vacíos para no mandar filtros que Croma rechace. */
function limpiar(filtros: BusquedaEmpresas): Partial<BusquedaEmpresas> {
  return Object.fromEntries(
    Object.entries(filtros).filter(([, v]) => v !== '' && v !== null && v !== undefined),
  );
}

export function mensajeDeError(e: HttpErrorResponse): string {
  const cuerpo = leerCuerpo(e.error);
  const code = cuerpo?.error?.code;
  // Siempre se muestra lo que respondió Croma, para poder diagnosticar.
  const detalle = cuerpo?.error?.message
    ? ` Croma respondió: "${cuerpo.error.message}"${code ? ` (${code})` : ''}.`
    : '';

  switch (e.status) {
    case 0:
      return 'No se pudo conectar con Croma. ¿Está corriendo ng serve con el proxy?';
    case 401:
      if (code === 'personal_api_key_not_allowed') {
        return (
          'La llave es personal y Croma solo acepta llaves de organización. ' +
          'Créala dentro de tu organización en platform.usecroma.com.' +
          detalle
        );
      }
      return (
        'Croma rechazó la llave (CROMA_API_KEY). Verifica que esté completa, que no esté revocada ' +
        'y que sea de producción (croma_live_...).' +
        detalle
      );
    case 402:
      return 'Se acabaron los créditos de Croma de este mes.' + detalle;
    case 403:
      return 'Tu organización no te dio acceso a Supersociedades en Croma.' + detalle;
    case 429:
      return 'Demasiadas consultas a Croma. Espera un momento e intenta de nuevo.' + detalle;
  }
  if (e.status >= 500) {
    return 'La fuente de Croma no respondió. Intenta más tarde.' + detalle;
  }
  return `Error ${e.status} consultando Croma.` + detalle;
}

/** El cuerpo del error puede llegar como objeto o como texto JSON. */
function leerCuerpo(error: unknown): ErrorCroma | null {
  if (typeof error === 'string') {
    try {
      return JSON.parse(error) as ErrorCroma;
    } catch {
      return null;
    }
  }
  return (error as ErrorCroma | null) ?? null;
}
