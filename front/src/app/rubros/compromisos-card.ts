import { DatePipe } from '@angular/common';
import { Component, computed, inject, input, output, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { ErrorDeValidacion } from '../comun';
import { CopCortoPipe, copCompleto } from '../cop-corto.pipe';
import { EstadoCompromiso, Evaluacion } from './rubros.domain';
import { RubrosStore } from './rubros.store';

type Accion = { tipo: 'nuevo' } | { tipo: 'verificar'; id: string } | { tipo: 'anular'; id: string };

export interface CambioCompromiso {
  tipo: 'registrado' | 'verificado' | 'anulado';
  id: string;
}

const ESTADO: Record<EstadoCompromiso, { clase: string; icono: string; nota: string }> = {
  PRESENTADO: { clase: 'bg-warning-subtle text-warning-emphasis', icono: 'bi-hourglass-split', nota: 'No suma' },
  VERIFICADO: { clase: 'bg-success-subtle text-success-emphasis', icono: 'bi-check-circle', nota: 'Suma a la Bolsa' },
  ANULADO: { clase: 'bg-secondary-subtle text-secondary-emphasis', icono: 'bi-x-circle', nota: 'Dejó de sumar' },
};

/** Compromisos de financiación SIMULADOS de la emergencia seleccionada. Alimentan la Bolsa Total. */
@Component({
  selector: 'app-compromisos-card',
  imports: [ReactiveFormsModule, DatePipe, CopCortoPipe],
  template: `
    <section class="card">
      <div class="card-header d-flex flex-wrap align-items-center gap-2 py-3">
        <div class="me-auto">
          <h2 class="h6 mb-0">Compromisos de financiación</h2>
          <small class="text-body-secondary">PRESENTADO no suma · VERIFICADO suma a la bolsa · ANULADO deja de sumar.</small>
        </div>
        @if (store.puedeEditar()) {
          <button type="button" class="btn btn-sm btn-primary" (click)="abrir({ tipo: 'nuevo' })">
            <i class="bi bi-plus-lg"></i> Registrar compromiso
          </button>
        }
      </div>
      <div class="table-responsive">
        <table class="table align-middle mb-0 tabla-rubros">
          <thead>
            <tr>
              <th>Compromiso</th>
              <th class="text-end">Monto</th>
              <th>Estado</th>
              <th>Trazabilidad</th>
              @if (store.puedeEditar()) {
                <th class="text-end">Acciones</th>
              }
            </tr>
          </thead>
          <tbody>
            @for (c of store.compromisos(); track c.id) {
              <tr [class.text-body-secondary]="c.estado === 'ANULADO'" [class.fila-resaltada]="resaltado() === c.id" [attr.data-compromiso]="c.id">
                <td>
                  <div class="fw-semibold">{{ c.aportante }}</div>
                  <code class="small">{{ c.id }}</code>
                </td>
                <td class="text-end text-nowrap" [class.text-decoration-line-through]="c.estado === 'ANULADO'" [attr.title]="completo(c.monto)">{{ c.monto | copCorto }}</td>
                <td>
                  <span class="badge rounded-pill {{ ESTADO[c.estado].clase }}"><i class="bi {{ ESTADO[c.estado].icono }}"></i> {{ c.estado }}</span>
                  <div class="small text-body-secondary">{{ ESTADO[c.estado].nota }}</div>
                </td>
                <td class="small text-body-secondary">
                  <div>Registró {{ c.registradoPor }} · {{ c.registradoEn | date: 'short' }}</div>
                  @if (c.verificadoPor) {
                    <div>Verificó {{ c.verificadoPor }} · {{ c.verificadoEn | date: 'short' }}</div>
                  }
                  @if (c.anuladoPor) {
                    <div>Anuló {{ c.anuladoPor }} · {{ c.anuladoEn | date: 'short' }} · {{ c.motivoAnulacion }}</div>
                  }
                </td>
                @if (store.puedeEditar()) {
                  <td class="text-end text-nowrap">
                    @if (c.estado === 'PRESENTADO') {
                      <button type="button" class="btn btn-sm btn-outline-success" (click)="abrir({ tipo: 'verificar', id: c.id })" [attr.aria-label]="'Verificar ' + c.id">
                        <i class="bi bi-check2"></i> Verificar
                      </button>
                    }
                    @if (c.estado !== 'ANULADO') {
                      <button type="button" class="btn btn-sm btn-light text-danger ms-1" (click)="abrir({ tipo: 'anular', id: c.id })" [attr.aria-label]="'Anular ' + c.id">
                        <i class="bi bi-x-octagon"></i> Anular
                      </button>
                    }
                  </td>
                }
              </tr>
            } @empty {
              <tr><td colspan="5" class="text-center text-body-secondary py-4">Sin compromisos. La Bolsa Total es $ 0.</td></tr>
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
                  @case ('nuevo') { Registrar compromiso }
                  @case ('verificar') { Verificar {{ a.id }} }
                  @case ('anular') { Anular {{ a.id }} }
                }
              </h2>
              <button type="button" class="btn-close" aria-label="Cerrar" (click)="cerrar()"></button>
            </div>
            <form [formGroup]="form" (ngSubmit)="confirmar()">
              <div class="modal-body">
                @if (a.tipo === 'nuevo') {
                  <div class="mb-3">
                    <label class="form-label" for="c-aportante">Aportante</label>
                    <input id="c-aportante" class="form-control" formControlName="aportante" placeholder="Ej. Gobernación de Caldas (demo)" />
                  </div>
                  <div class="mb-3">
                    <label class="form-label" for="c-monto">Monto</label>
                    <div class="input-group">
                      <span class="input-group-text">$</span>
                      <input id="c-monto" type="number" step="1" min="1" class="form-control" formControlName="monto" />
                    </div>
                  </div>
                }
                <label class="form-label" for="c-motivo">
                  {{ a.tipo === 'verificar' ? 'Soporte de la verificación (simulada)' : 'Motivo' }}
                </label>
                <textarea id="c-motivo" class="form-control" rows="2" formControlName="motivo"
                  [placeholder]="a.tipo === 'verificar' ? 'Ej. CDP 2026-0815 revisado contra el documento original' : ''"></textarea>

                @if (evaluacion(); as ev) {
                  @if (ev.advertencias.length) {
                    <div class="alert alert-warning mt-3 mb-0">
                      @for (w of ev.advertencias; track w) {
                        <div class="d-flex gap-2"><i class="bi bi-exclamation-triangle-fill"></i><span>{{ w }}</span></div>
                      }
                    </div>
                  }
                  @if (ev.errores.length) {
                    <ul class="lista-errores mt-3 mb-0">
                      @for (er of ev.errores; track er) {
                        <li><i class="bi bi-x-circle-fill"></i> {{ er }}</li>
                      }
                    </ul>
                  }
                }
                @if (errorGuardar(); as eg) {
                  <div class="alert alert-danger mt-3 mb-0" role="alert">{{ eg }}</div>
                }
              </div>
              <div class="modal-footer">
                <button type="button" class="btn btn-light" (click)="cerrar()" [disabled]="guardando()">Cancelar</button>
                <button type="submit" class="btn" [class.btn-primary]="a.tipo !== 'anular'" [class.btn-danger]="a.tipo === 'anular'"
                  [disabled]="guardando() || !!evaluacion()?.errores?.length">Confirmar</button>
              </div>
            </form>
          </div>
        </div>
      </div>
      <div class="modal-backdrop show"></div>
    }
  `,
})
export class CompromisosCard {
  protected readonly store = inject(RubrosStore);
  /** Avisa a la pantalla qué se hizo, para guiar el siguiente paso. */
  readonly cambio = output<CambioCompromiso>();
  /** Compromiso a resaltar (el último que se cambió). */
  readonly resaltado = input<string | null>(null);
  protected readonly ESTADO = ESTADO;
  protected readonly completo = copCompleto;
  protected readonly accion = signal<Accion | null>(null);
  protected readonly guardando = signal(false);
  protected readonly errorGuardar = signal<string | null>(null);

  protected readonly form = inject(FormBuilder).nonNullable.group({ aportante: '', monto: 0, motivo: '' });
  private readonly v = toSignal(this.form.valueChanges, { initialValue: this.form.getRawValue() });

  protected readonly evaluacion = computed<Evaluacion | null>(() => {
    const a = this.accion();
    const v = this.v();
    if (!a) return null;
    if (a.tipo === 'nuevo') return this.store.evaluarNuevoCompromiso({ aportante: v.aportante ?? '', monto: Number(v.monto ?? 0) }, v.motivo ?? '');
    if (a.tipo === 'verificar') return this.store.evaluarVerificar(a.id, v.motivo ?? '');
    return this.store.evaluarAnular(a.id, v.motivo ?? '');
  });

  protected abrir(a: Accion): void {
    this.form.reset({ aportante: '', monto: 0, motivo: '' });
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
      if (a.tipo === 'nuevo') {
        await this.store.registrarCompromiso({ aportante: v.aportante, monto: Number(v.monto) }, v.motivo);
        this.cambio.emit({ tipo: 'registrado', id: this.store.compromisos().at(-1)!.id });
      } else if (a.tipo === 'verificar') {
        await this.store.verificar(a.id, v.motivo);
        this.cambio.emit({ tipo: 'verificado', id: a.id });
      } else {
        await this.store.anular(a.id, v.motivo);
        this.cambio.emit({ tipo: 'anulado', id: a.id });
      }
      this.accion.set(null);
    } catch (e) {
      this.errorGuardar.set(e instanceof ErrorDeValidacion ? e.message : 'No se pudo guardar. Intenta de nuevo.');
    } finally {
      this.guardando.set(false);
    }
  }
}
