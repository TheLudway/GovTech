import { Injectable, computed, inject, signal } from '@angular/core';
import { AuthService } from '../auth/auth.service';
import { BitacoraService } from '../bitacora/bitacora.service';
import { ErrorDeValidacion, guardarJson, leerJson } from '../comun';
import {
  DatosRubro,
  EstadoCatalogo,
  RubroCatalogo,
  validarCambioEstado,
  validarEdicion,
  validarNuevoRubro,
} from './catalogo.domain';
import { Evaluacion, normalizarId, validarMotivo } from './rubros.domain';

export const STORAGE_CATALOGO = 'govtech_catalogo_rubros_v1';

const SISTEMA = 'Sistema (datos de demostración)';
const EN = '2026-08-20T00:00:00.000Z';

/** Catálogo inicial SINTÉTICO. Los códigos coinciden con los que usa la API del equipo. */
export const CATALOGO_DEMO: RubroCatalogo[] = [
  { codigo: 'RUB-AGUA', nombre: 'Agua y saneamiento', descripcion: 'Carrotanques, plantas potabilizadoras, baterías sanitarias.', estado: 'ACTIVO', creadoPor: SISTEMA, creadoEn: EN },
  { codigo: 'RUB-ALOJ', nombre: 'Alojamiento temporal', descripcion: 'Albergues, carpas, kits de cocina y aseo.', estado: 'ACTIVO', creadoPor: SISTEMA, creadoEn: EN },
  { codigo: 'RUB-SALUD', nombre: 'Salud', descripcion: 'Atención médica, medicamentos, salud mental.', estado: 'ACTIVO', creadoPor: SISTEMA, creadoEn: EN },
  { codigo: 'RUB-ALIM', nombre: 'Alimentación', descripcion: 'Kits alimentarios y cocinas comunitarias.', estado: 'ACTIVO', creadoPor: SISTEMA, creadoEn: EN },
  { codigo: 'RUB-PREV', nombre: 'Prevención y reconstrucción', descripcion: 'Estudios, demoliciones y obras de mitigación.', estado: 'ACTIVO', creadoPor: SISTEMA, creadoEn: EN },
  { codigo: 'RUB-GEN', nombre: 'Atención general de emergencia', descripcion: 'Gastos que no encajan en otro rubro.', estado: 'ACTIVO', creadoPor: SISTEMA, creadoEn: EN },
];

/** Catálogo GLOBAL de rubros: no tiene dinero; cada emergencia asocia los que necesita. */
@Injectable({ providedIn: 'root' })
export class CatalogoStore {
  private readonly auth = inject(AuthService);
  private readonly bitacora = inject(BitacoraService);

  private readonly _rubros = signal<RubroCatalogo[]>(leerJson(STORAGE_CATALOGO, []));
  readonly rubros = this._rubros.asReadonly();
  readonly activos = computed(() => this._rubros().filter((r) => r.estado === 'ACTIVO'));
  readonly puedeEditar = computed(() => this.auth.usuario()?.perfil === 'coordinador');

  nombre(codigo: string): string {
    return this._rubros().find((r) => r.codigo === codigo)?.nombre ?? codigo;
  }

  sembrarSiVacio(): boolean {
    if (this._rubros().length) return false;
    this.guardar(CATALOGO_DEMO);
    return true;
  }

  /** Agrega rubros que falten (usado por la migración). No modifica los existentes. */
  agregarFaltantes(rubros: RubroCatalogo[]): RubroCatalogo[] {
    const nuevos = rubros.filter((r) => !this._rubros().some((x) => x.codigo === r.codigo));
    if (nuevos.length) this.guardar([...this._rubros(), ...nuevos]);
    return nuevos;
  }

  evaluarNuevo(d: DatosRubro, motivo: string): Evaluacion {
    const e = validarNuevoRubro(this._rubros(), { ...d, codigo: normalizarId(d.codigo) });
    return { ...e, errores: [...e.errores, ...validarMotivo(motivo)] };
  }

  evaluarEdicion(d: DatosRubro, motivo: string): Evaluacion {
    const e = validarEdicion(this._rubros(), d);
    return { ...e, errores: [...e.errores, ...validarMotivo(motivo)] };
  }

  evaluarEstado(codigo: string, estado: EstadoCatalogo, usadoEn: string[], motivo: string): Evaluacion {
    const e = validarCambioEstado(this._rubros(), codigo, estado, usadoEn);
    return { ...e, errores: [...e.errores, ...validarMotivo(motivo)] };
  }

  async crear(d: DatosRubro, motivo: string): Promise<void> {
    this.exigirCoordinador();
    const ev = this.evaluarNuevo(d, motivo);
    if (ev.errores.length) throw new ErrorDeValidacion(ev.errores);
    const firma = this.auth.firma();
    const rubro: RubroCatalogo = {
      codigo: normalizarId(d.codigo),
      nombre: d.nombre.trim(),
      descripcion: d.descripcion.trim(),
      estado: 'ACTIVO',
      creadoPor: firma.usuario,
      creadoEn: new Date().toISOString(),
    };
    await this.bitacora.anexar({
      fecha: rubro.creadoEn,
      ...firma,
      tipo: 'CATALOGO_RUBRO_CREADO',
      descripcion: `Agregó ${rubro.codigo} "${rubro.nombre}" al catálogo de rubros.`,
      motivo: motivo.trim(),
      datos: { rubro },
    });
    this.guardar([...this._rubros(), rubro]);
  }

  async editar(d: DatosRubro, motivo: string): Promise<void> {
    this.exigirCoordinador();
    const ev = this.evaluarEdicion(d, motivo);
    if (ev.errores.length) throw new ErrorDeValidacion(ev.errores);
    const antes = this._rubros().find((r) => r.codigo === d.codigo)!;
    const despues = { ...antes, nombre: d.nombre.trim(), descripcion: d.descripcion.trim() };
    await this.bitacora.anexar({
      fecha: new Date().toISOString(),
      ...this.auth.firma(),
      tipo: 'CATALOGO_RUBRO_EDITADO',
      descripcion: `Editó ${d.codigo} en el catálogo de rubros.`,
      motivo: motivo.trim(),
      datos: { antes, despues },
    });
    this.guardar(this._rubros().map((r) => (r.codigo === d.codigo ? despues : r)));
  }

  async cambiarEstado(codigo: string, estado: EstadoCatalogo, usadoEn: string[], motivo: string): Promise<void> {
    this.exigirCoordinador();
    const ev = this.evaluarEstado(codigo, estado, usadoEn, motivo);
    if (ev.errores.length) throw new ErrorDeValidacion(ev.errores);
    await this.bitacora.anexar({
      fecha: new Date().toISOString(),
      ...this.auth.firma(),
      tipo: 'CATALOGO_RUBRO_ESTADO',
      descripcion: `${estado === 'ACTIVO' ? 'Activó' : 'Inactivó'} ${codigo} en el catálogo de rubros.`,
      motivo: motivo.trim(),
      datos: { codigo, estado, usadoEn },
    });
    this.guardar(this._rubros().map((r) => (r.codigo === codigo ? { ...r, estado } : r)));
  }

  reemplazarTodo(rubros: RubroCatalogo[]): void {
    this.guardar(rubros);
  }

  private guardar(rubros: RubroCatalogo[]): void {
    this._rubros.set(rubros);
    guardarJson(STORAGE_CATALOGO, rubros);
  }

  private exigirCoordinador(): void {
    if (!this.puedeEditar()) throw new ErrorDeValidacion(['Solo el Coordinador puede cambiar el catálogo de rubros.']);
  }
}
