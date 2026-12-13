import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

/** Ruta del proxy de desarrollo (proxy.conf.mjs) hacia la API del equipo. */
export const ACTORES_URL = '/api/actores';

export interface BolsaTotalDTO {
  emergencia_id: string;
  bolsa_total_cop: number;
}

/**
 * Cliente delgado de Actores (#24): hoy solo expone la Bolsa Total real de una Emergencia, suma de
 * los Compromisos Presupuestales verificados en el backend. No simula ni calcula nada localmente.
 */
@Injectable({ providedIn: 'root' })
export class ActoresApiService {
  private readonly http = inject(HttpClient);

  async bolsaTotal(emergenciaId: string): Promise<number> {
    const params = new HttpParams().set('emergencia_id', emergenciaId);
    const dto = await firstValueFrom(this.http.get<BolsaTotalDTO>(`${ACTORES_URL}/bolsa-total`, { params }));
    return dto.bolsa_total_cop;
  }
}
