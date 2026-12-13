import { Injectable, computed, inject, signal } from '@angular/core';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { RubrosStore } from '../rubros/rubros.store';
import { CuadreApiService, NuevaExcepcionCuadre, RubroCuadreResumen } from './cuadre-api.service';

/**
 * Tablero de Cuadre Permanente por Rubro: el estado viene siempre del backend (#29), nunca se
 * calcula ni se simula en el front. `actualizar()` lo trae para la Emergencia seleccionada.
 */
@Injectable({ providedIn: 'root' })
export class CuadreStore {
  private readonly api = inject(CuadreApiService);
  private readonly emergencias = inject(EmergenciasStore);
  private readonly rubros = inject(RubrosStore);

  private readonly _resumenes = signal<Record<string, RubroCuadreResumen>>({});
  private readonly _cargando = signal(false);
  private readonly _error = signal<string | null>(null);

  readonly cargando = this._cargando.asReadonly();
  readonly error = this._error.asReadonly();
  readonly resumenes = computed(() => Object.values(this._resumenes()));

  /** Consulta el Cuadre de cada Rubro de la Emergencia seleccionada. */
  async actualizar(): Promise<void> {
    const emergencia = this.emergencias.seleccionada();
    if (!emergencia) {
      this._resumenes.set({});
      return;
    }
    const codigos = this.rubros.rubros().map((r) => r.codigo);
    this._cargando.set(true);
    this._error.set(null);
    try {
      const resultados = await Promise.all(codigos.map((codigo) => this.api.cuadrePorRubro(emergencia.id, codigo)));
      this._resumenes.set(Object.fromEntries(resultados.map((r) => [r.rubro_codigo, r])));
    } catch (e) {
      this._error.set(e instanceof Error ? e.message : 'Error inesperado consultando el Cuadre.');
    } finally {
      this._cargando.set(false);
    }
  }

  async registrarExcepcion(asignacionId: string, nueva: NuevaExcepcionCuadre): Promise<void> {
    await this.api.registrarExcepcion(asignacionId, nueva);
    await this.actualizar();
  }
}
