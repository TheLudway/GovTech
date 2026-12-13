import { Component, computed, inject, input, output, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { ErrorDeValidacion } from '../comun';
import { EstadoCatalogo, RubroCatalogo } from './catalogo.domain';
import { CatalogoStore } from './catalogo.store';
import { Evaluacion, normalizarId } from './rubros.domain';
import { RubrosStore } from './rubros.store';

type Accion = { tipo: 'nuevo' } | { tipo: 'editar'; codigo: string } | { tipo: 'estado'; codigo: string; nuevo: EstadoCatalogo };

/** Catálogo GLOBAL de rubros. No tiene dinero: cada emergencia asocia los que necesita. */
@Component({
  selector: 'app-catalogo-card',
  imports: [ReactiveFormsModule],
  template: `
    <section class="card">
      <div class="card-header d-flex flex-wrap align-items-center gap-2 py-3">
        <div class="me-auto">
          <h2 class="h6 mb-0">Catálogo de rubros</h2>
          <small class="text-body-secondary">Global: se comparte entre emergencias y no tiene porcentajes ni valores.</small>
        </div>
        @if (catalogo.puedeEditar()) {
          <button type="button" class="btn btn-sm btn-outline-primary" (click)="abrir({ tipo: 'nuevo' })">
            <i class="bi bi-folder-plus"></i> Nuevo rubro
          </button>
        }
      </div>
      <div class="table-responsive">
        <table class="table align-middle mb-0 tabla-rubros">
          <thead>
            <tr><th>Código</th><th>Nombre</th><th>Estado</th><th>Usado en</th>@if (catalogo.puedeEditar()) {<th class="text-end">Acciones</th>}</tr>
          </thead>
          <tbody>
            @for (r of filas(); track r.codigo) {
              <tr>
                <td><code>{{ r.codigo }}</code></td>
                <td>
                  <div class="fw-semibold">{{ r.nombre }}</div>
                  <div class="small text-body-secondary">{{ r.descripcion }}</div>
                </td>
                <td>
                  @if (r.estado === 'ACTIVO') {
                    <span class="badge rounded-pill bg-success-subtle text-success-emphasis">ACTIVO</span>
                  } @else {
                    <span class="badge rounded-pill bg-secondary-subtle text-secondary-emphasis">INACTIVO</span>
                  }
                </td>
                <td class="small">
                  @if (r.usadoEn.length) {
                    {{ r.usadoEn.length }} {{ r.usadoEn.length === 1 ? 'emergencia' : 'emergencias' }}
                    @if (mostrarAsociar() && r.enEsta) { <span class="text-body-secondary">(incluida esta)</span> }
                  } @else {
                    <span class="text-body-secondary">Ninguna</span>
                  }
                </td>
                @if (catalogo.puedeEditar()) {
                  <td class="text-end text-nowrap">
                    @if (mostrarAsociar() && r.estado === 'ACTIVO' && !r.enEsta) {
                      <button type="button" class="btn btn-sm btn-outline-primary" (click)="asociar.emit(r.codigo)" [attr.aria-label]="'Asociar ' + r.nombre">
                        <i class="bi bi-plus-circle"></i> Asociar
                      </button>
                    }
                    <button type="button" class="btn btn-sm btn-light ms-1" (click)="abrir({ tipo: 'editar', codigo: r.codigo })" [attr.aria-label]="'Editar ' + r.nombre">
                      <i class="bi bi-pencil"></i>
                    </button>
                    <button type="button" class="btn btn-sm btn-light ms-1" (click)="abrir({ tipo: 'estado', codigo: r.codigo, nuevo: r.estado === 'ACTIVO' ? 'INACTIVO' : 'ACTIVO' })"
                      [attr.aria-label]="(r.estado === 'ACTIVO' ? 'Inactivar ' : 'Activar ') + r.nombre">
                      <i class="bi" [class.bi-toggle-on]="r.estado === 'ACTIVO'" [class.bi-toggle-off]="r.estado !== 'ACTIVO'"></i>
                    </button>
                  </td>
                }
              </tr>
            }
          </tbody>
        </table>
      </div>
    </section>

    @if (accion(); as a) {
      <div class="modal d-block" tabindex="-1" role="dialog" aria-modal="true" (click)="cerrar()">
        <div class="modal-dialog modal-dialog-centered" (click)="$event.stopPropagation()">
          <div class="modal-content">
            <div class="modal-header">
              <h2 class="modal-title h5">
                @switch (a.tipo) {
                  @case ('nuevo') { Nuevo rubro del catálogo }
                  @case ('editar') { Editar {{ a.codigo }} }
                  @case ('estado') { {{ a.nuevo === 'ACTIVO' ? 'Activar' : 'Inactivar' }} {{ a.codigo }} }
                }
              </h2>
              <button type="button" class="btn-close" aria-label="Cerrar" (click)="cerrar()"></button>
            </div>
            <form [formGroup]="form" (ngSubmit)="confirmar()">
              <div class="modal-body">
                @if (a.tipo !== 'estado') {
                  <div class="mb-3">
                    <label class="form-label" for="cat-codigo">Código</label>
                    <div class="input-group">
                      <span class="input-group-text">RUB-</span>
                      <input id="cat-codigo" class="form-control text-uppercase" formControlName="codigo" maxlength="12" [readonly]="a.tipo === 'editar'" />
                    </div>
                    @if (a.tipo === 'editar') { <div class="form-text">El código no se puede cambiar.</div> }
                  </div>
                  <div class="mb-3">
                    <label class="form-label" for="cat-nombre">Nombre</label>
                    <input id="cat-nombre" class="form-control" formControlName="nombre" />
                  </div>
                  <div class="mb-3">
                    <label class="form-label" for="cat-desc">Descripción <span class="text-body-secondary">(opcional)</span></label>
                    <input id="cat-desc" class="form-control" formControlName="descripcion" />
                  </div>
                }
                <label class="form-label" for="cat-motivo">Motivo</label>
                <textarea id="cat-motivo" class="form-control" rows="2" formControlName="motivo"></textarea>

                @if (evaluacion(); as ev) {
                  @if (ev.advertencias.length) {
                    <div class="alert alert-warning mt-3 mb-0">
                      @for (w of ev.advertencias; track w) { <div>{{ w }}</div> }
                    </div>
                  }
                  @if (ev.errores.length) {
                    <ul class="lista-errores mt-3 mb-0">
                      @for (er of ev.errores; track er) { <li><i class="bi bi-x-circle-fill"></i> {{ er }}</li> }
                    </ul>
                  }
                }
                @if (errorGuardar(); as eg) {
                  <div class="alert alert-danger mt-3 mb-0" role="alert">{{ eg }}</div>
                }
              </div>
              <div class="modal-footer">
                <button type="button" class="btn btn-light" (click)="cerrar()" [disabled]="guardando()">Cancelar</button>
                <button type="submit" class="btn btn-primary" [disabled]="guardando() || !!evaluacion()?.errores?.length">Confirmar</button>
              </div>
            </form>
          </div>
        </div>
      </div>
      <div class="modal-backdrop show"></div>
    }
  `,
})
export class CatalogoCard {
  protected readonly catalogo = inject(CatalogoStore);
  private readonly rubros = inject(RubrosStore);

  /** Muestra el botón para asociar el rubro a la emergencia seleccionada. */
  readonly mostrarAsociar = input(false);
  /** Pide al padre abrir la asociación del rubro a la emergencia seleccionada. */
  readonly asociar = output<string>();

  protected readonly accion = signal<Accion | null>(null);
  protected readonly guardando = signal(false);
  protected readonly errorGuardar = signal<string | null>(null);

  protected readonly form = inject(FormBuilder).nonNullable.group({ codigo: '', nombre: '', descripcion: '', motivo: '' });
  private readonly v = toSignal(this.form.valueChanges, { initialValue: this.form.getRawValue() });

  protected readonly filas = computed(() => {
    const enEsta = new Set(this.rubros.config()?.lineas.map((l) => l.codigo) ?? []);
    return this.catalogo.rubros().map((r) => ({ ...r, usadoEn: this.rubros.usoEnEmergencias(r.codigo), enEsta: enEsta.has(r.codigo) }));
  });

  protected readonly evaluacion = computed<Evaluacion | null>(() => {
    const a = this.accion();
    const v = this.v();
    if (!a) return null;
    const datos = { codigo: v.codigo ?? '', nombre: v.nombre ?? '', descripcion: v.descripcion ?? '' };
    if (a.tipo === 'nuevo') return this.catalogo.evaluarNuevo(datos, v.motivo ?? '');
    if (a.tipo === 'editar') return this.catalogo.evaluarEdicion({ ...datos, codigo: a.codigo }, v.motivo ?? '');
    return this.catalogo.evaluarEstado(a.codigo, a.nuevo, this.rubros.usoEnEmergencias(a.codigo), v.motivo ?? '');
  });

  protected abrir(a: Accion): void {
    const r: RubroCatalogo | undefined = 'codigo' in a ? this.catalogo.rubros().find((x) => x.codigo === a.codigo) : undefined;
    this.form.reset({
      codigo: r ? r.codigo.replace(/^RUB-/, '') : '',
      nombre: r?.nombre ?? '',
      descripcion: r?.descripcion ?? '',
      motivo: '',
    });
    this.errorGuardar.set(null);
    this.accion.set(a);
  }

  protected cerrar(): void {
    if (!this.guardando()) this.accion.set(null);
  }

  protected async confirmar(): Promise<void> {
    const a = this.accion();
    if (!a || this.evaluacion()?.errores.length) return;
    const v = this.form.getRawValue();
    this.guardando.set(true);
    try {
      if (a.tipo === 'nuevo') await this.catalogo.crear({ codigo: normalizarId(v.codigo), nombre: v.nombre, descripcion: v.descripcion }, v.motivo);
      else if (a.tipo === 'editar') await this.catalogo.editar({ codigo: a.codigo, nombre: v.nombre, descripcion: v.descripcion }, v.motivo);
      else await this.catalogo.cambiarEstado(a.codigo, a.nuevo, this.rubros.usoEnEmergencias(a.codigo), v.motivo);
      this.accion.set(null);
    } catch (e) {
      this.errorGuardar.set(e instanceof ErrorDeValidacion ? e.message : 'No se pudo guardar. Intenta de nuevo.');
    } finally {
      this.guardando.set(false);
    }
  }
}
