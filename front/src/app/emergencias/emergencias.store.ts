import { Injectable, computed, inject, signal } from '@angular/core';
import { AuthService } from '../auth/auth.service';
import { BitacoraService } from '../bitacora/bitacora.service';
import { ErrorDeValidacion, guardarJson, leerJson } from '../comun';
import { ProcesoEmergenciaItemDTO } from './emergencia-api.service';
import {
  CriteriosBusqueda,
  DatosVinculacion,
  EMERGENCIA_DEMO,
  Emergencia,
  normalizarGuardada,
  registroDesdeApi,
  validarVinculacion,
} from './emergencias.domain';

export const STORAGE_EMERGENCIAS = 'govtech_emergencias_v1';
export const STORAGE_EMERGENCIA_ACTUAL = 'govtech_emergencia_actual';

/**
 * Emergencias de trabajo guardadas en el navegador. Las nuevas se vinculan a un registro de
 * la API de procesos; no se crean a mano ni se eliminan.
 */
@Injectable({ providedIn: 'root' })
export class EmergenciasStore {
  private readonly auth = inject(AuthService);
  private readonly bitacora = inject(BitacoraService);

  private readonly _emergencias = signal<Emergencia[]>(leerJson<Emergencia[]>(STORAGE_EMERGENCIAS, []).map(normalizarGuardada));
  private readonly _seleccionadaId = signal<string | null>(leerJson(STORAGE_EMERGENCIA_ACTUAL, null));

  readonly emergencias = this._emergencias.asReadonly();
  readonly puedeEditar = computed(() => this.auth.usuario()?.perfil === 'coordinador');
  readonly seleccionada = computed(() => {
    const lista = this._emergencias();
    return lista.find((e) => e.id === this._seleccionadaId()) ?? lista[0] ?? null;
  });

  /** Carga la emergencia de demostración si no hay ninguna. Devuelve true si la cargó. */
  sembrarSiVacio(): boolean {
    if (this._emergencias().length) return false;
    this.guardar([EMERGENCIA_DEMO]);
    return true;
  }

  /** Asegura que exista la emergencia de demostración (para la migración de datos anteriores). */
  asegurarDemo(): void {
    if (!this._emergencias().some((e) => e.id === EMERGENCIA_DEMO.id)) this.guardar([...this._emergencias(), EMERGENCIA_DEMO]);
  }

  seleccionar(id: string): void {
    if (!this._emergencias().some((e) => e.id === id)) return;
    this._seleccionadaId.set(id);
    guardarJson(STORAGE_EMERGENCIA_ACTUAL, id);
  }

  /** La emergencia vinculada a un registro de la API, si existe. */
  vinculada(registroId: string): Emergencia | undefined {
    return this._emergencias().find((e) => e.id === registroId);
  }

  evaluarVinculacion(registroId: string, d: DatosVinculacion): string[] {
    return validarVinculacion(this._emergencias(), registroId, d);
  }

  /** Vincula un registro de la API como emergencia de trabajo y lo selecciona. */
  async vincular(
    item: ProcesoEmergenciaItemDTO,
    asOf: string | null,
    criterios: CriteriosBusqueda,
    d: DatosVinculacion,
  ): Promise<Emergencia> {
    if (!this.puedeEditar()) throw new ErrorDeValidacion(['Solo el Coordinador puede vincular registros de la API.']);
    const errores = this.evaluarVinculacion(item.id, d);
    if (errores.length) throw new ErrorDeValidacion(errores);

    const firma = this.auth.firma();
    const nueva: Emergencia = {
      id: item.id,
      nombre: d.nombre.trim(),
      tipo: d.tipo,
      origen: 'API_PROCESOS',
      registroApi: registroDesdeApi(item, asOf),
      criterios: {
        texto: criterios.texto.trim(),
        fechaDesde: criterios.fechaDesde || null,
        fechaHasta: criterios.fechaHasta || null,
      },
      justificacion: d.justificacion.trim(),
      registradaEn: new Date().toISOString(),
      registradaPor: firma.usuario,
    };
    await this.bitacora.anexar({
      fecha: nueva.registradaEn,
      ...firma,
      tipo: 'EMERGENCIA_VINCULADA_API',
      descripcion: `Vinculó el registro ${item.id} de la API como emergencia "${nueva.nombre}".`,
      motivo: nueva.justificacion!,
      datos: { emergenciaId: nueva.id, registroApi: nueva.registroApi, criterios: nueva.criterios },
    });
    this.guardar([...this._emergencias(), nueva]);
    this.seleccionar(nueva.id);
    return nueva;
  }

  /** Solo para reiniciar los datos de demostración. */
  reemplazarTodo(lista: Emergencia[]): void {
    this.guardar(lista);
    this._seleccionadaId.set(null);
    localStorage.removeItem(STORAGE_EMERGENCIA_ACTUAL);
  }

  private guardar(lista: Emergencia[]): void {
    this._emergencias.set(lista);
    guardarJson(STORAGE_EMERGENCIAS, lista);
  }
}
