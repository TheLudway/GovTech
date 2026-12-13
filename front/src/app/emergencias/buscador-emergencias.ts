import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, DestroyRef, computed, inject, output, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';
import { ErrorDeValidacion } from '../comun';
import {
  EmergenciaApiService,
  ListadoProcesosEmergenciaResponse,
  NivelEmergencia,
  ProcesoEmergenciaItemDTO,
} from './emergencia-api.service';
import { CriteriosBusqueda, Emergencia, TIPOS_EMERGENCIA, TipoEmergencia, inferirTipo, nombreSugerido, validarFiltros } from './emergencias.domain';
import { EmergenciasStore } from './emergencias.store';

export const NIVELES: Record<NivelEmergencia, { clase: string; texto: string }> = {
  CONFIRMADO: { clase: 'bg-success-subtle text-success-emphasis', texto: 'Confirmado' },
  PROBABLE: { clase: 'bg-warning-subtle text-warning-emphasis', texto: 'Probable' },
  POR_CONFIRMAR: { clase: 'bg-secondary-subtle text-secondary-emphasis', texto: 'Por confirmar' },
};

/**
 * Buscador sobre GET /api/emergencia/procesos. El Coordinador elige un registro y lo vincula
 * como emergencia de trabajo; a ese registro se le configuran después los rubros y topes.
 */
@Component({
  selector: 'app-buscador-emergencias',
  imports: [ReactiveFormsModule, DatePipe, DecimalPipe],
  templateUrl: './buscador-emergencias.html',
})
export class BuscadorEmergencias {
  protected readonly store = inject(EmergenciasStore);
  private readonly api = inject(EmergenciaApiService);
  private readonly fb = inject(FormBuilder).nonNullable;
  private consulta?: Subscription;

  /** Se emite al vincular un registro (ya queda seleccionado) o al elegir uno ya vinculado. */
  readonly seleccionada = output<Emergencia>();

  protected readonly TIPOS_EMERGENCIA = TIPOS_EMERGENCIA;
  protected readonly NIVELES = NIVELES;
  protected readonly tipos = Object.keys(TIPOS_EMERGENCIA) as TipoEmergencia[];
  protected readonly niveles = Object.keys(NIVELES) as NivelEmergencia[];

  protected readonly filtros = this.fb.group({
    texto: '',
    fechaDesde: '',
    fechaHasta: '',
    nivel: '' as NivelEmergencia | '',
    departamento: '',
    soloActivos: false,
    limit: 30,
  });
  private readonly vFiltros = toSignal(this.filtros.valueChanges, { initialValue: this.filtros.getRawValue() });
  protected readonly erroresFiltros = computed(() => {
    const v = this.vFiltros();
    return validarFiltros({ texto: v.texto ?? '', fechaDesde: v.fechaDesde || null, fechaHasta: v.fechaHasta || null, limit: Number(v.limit) });
  });
  protected readonly intentoBuscar = signal(false);

  protected readonly resultado = signal<ListadoProcesosEmergenciaResponse | null>(null);
  /** Criterios con los que se obtuvo `resultado`. Se guardan al vincular. */
  private criteriosResultado: CriteriosBusqueda | null = null;
  protected readonly buscando = signal(false);
  protected readonly errorBusqueda = signal<string | null>(null);
  protected readonly expandido = signal<string | null>(null);

  protected readonly elegido = signal<ProcesoEmergenciaItemDTO | null>(null);
  protected readonly formVincular = this.fb.group({ nombre: '', tipo: 'OTRO' as TipoEmergencia, justificacion: '' });
  private readonly vVincular = toSignal(this.formVincular.valueChanges, { initialValue: this.formVincular.getRawValue() });
  protected readonly erroresVincular = computed(() => {
    const item = this.elegido();
    const v = this.vVincular();
    return item
      ? this.store.evaluarVinculacion(item.id, { nombre: v.nombre ?? '', tipo: (v.tipo ?? 'OTRO') as TipoEmergencia, justificacion: v.justificacion ?? '' })
      : [];
  });
  protected readonly guardando = signal(false);
  protected readonly errorGuardar = signal<string | null>(null);

  constructor() {
    inject(DestroyRef).onDestroy(() => this.consulta?.unsubscribe());
  }

  protected buscar(): void {
    this.intentoBuscar.set(true);
    if (this.erroresFiltros().length) return;
    const v = this.filtros.getRawValue();
    const criterios: CriteriosBusqueda = { texto: v.texto.trim(), fechaDesde: v.fechaDesde || null, fechaHasta: v.fechaHasta || null };
    this.consulta?.unsubscribe();
    this.buscando.set(true);
    this.errorBusqueda.set(null);
    this.expandido.set(null);
    this.consulta = this.api
      .buscarProcesos({
        busqueda: criterios.texto,
        fechaDesde: criterios.fechaDesde,
        fechaHasta: criterios.fechaHasta,
        nivel: v.nivel || null,
        departamento: v.departamento,
        soloActivos: v.soloActivos,
        limit: Number(v.limit),
      })
      .subscribe({
        next: (r) => {
          this.resultado.set(r);
          this.criteriosResultado = criterios;
          this.buscando.set(false);
        },
        error: (e: Error) => {
          this.errorBusqueda.set(e.message);
          this.buscando.set(false);
        },
      });
  }

  protected limpiar(): void {
    this.consulta?.unsubscribe();
    this.resultado.set(null);
    this.errorBusqueda.set(null);
    this.buscando.set(false);
  }

  protected alternar(id: string): void {
    this.expandido.update((x) => (x === id ? null : id));
  }

  protected usarVinculada(e: Emergencia): void {
    this.store.seleccionar(e.id);
    this.seleccionada.emit(e);
  }

  protected abrirVincular(item: ProcesoEmergenciaItemDTO): void {
    this.formVincular.reset({
      nombre: nombreSugerido(item),
      tipo: inferirTipo(this.criteriosResultado?.texto, item.objeto, item.descripcion),
      justificacion: '',
    });
    this.errorGuardar.set(null);
    this.elegido.set(item);
  }

  protected cerrar(): void {
    if (!this.guardando()) this.elegido.set(null);
  }

  protected async vincular(): Promise<void> {
    const item = this.elegido();
    if (!item || this.erroresVincular().length || !this.criteriosResultado) return;
    this.guardando.set(true);
    this.errorGuardar.set(null);
    try {
      const e = await this.store.vincular(item, this.resultado()?.as_of ?? null, this.criteriosResultado, this.formVincular.getRawValue());
      this.elegido.set(null);
      this.seleccionada.emit(e);
    } catch (e) {
      this.errorGuardar.set(e instanceof ErrorDeValidacion ? e.message : 'No se pudo vincular. Intenta de nuevo.');
    } finally {
      this.guardando.set(false);
    }
  }
}
