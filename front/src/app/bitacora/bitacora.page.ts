import { DatePipe, JsonPipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { IntegridadBitacora, OrigenEvento, PaginaBitacora, TIPOS_CONTROL_PREVIO, TIPOS_PLATAFORMA } from './bitacora';
import { BitacoraService } from './bitacora.service';

export const TAMANO_PAGINA = 50;

/** Bitácora Auditable unificada, leída en vivo del backend. No usa datos locales. */
@Component({
  selector: 'app-bitacora',
  imports: [DatePipe, JsonPipe, ReactiveFormsModule],
  template: `
    <section class="card mb-4">
      <div class="card-body d-flex flex-wrap align-items-center gap-3">
        <span class="tarjeta-modulo-icono"><i class="bi bi-link-45deg"></i></span>
        <div class="flex-grow-1">
          <h2 class="h6 mb-1">Bitácora Auditable</h2>
          <p class="small text-body-secondary mb-0">
            Una sola Bitácora para toda la plataforma, guardada en el servidor. Cada entrada guarda la huella SHA-256 de la
            anterior: si alguien edita o borra una entrada pasada, la cadena se rompe en ese punto (ADR 0002). Las entradas
            no se pueden editar.
          </p>
        </div>
        @if (integridad(); as v) {
          @if (v.integra) {
            <span class="badge rounded-pill bg-success-subtle text-success-emphasis fs-6">
              <i class="bi bi-shield-fill-check"></i> Íntegra ({{ v.total_entradas }} entradas)
            </span>
          } @else {
            <span class="badge rounded-pill bg-danger fs-6" role="alert">
              <i class="bi bi-shield-exclamation"></i> Alterada desde la entrada #{{ v.seq_alterada }}
            </span>
          }
        }
        <button type="button" class="btn btn-outline-primary" (click)="verificar()" [disabled]="verificando()">
          @if (verificando()) {
            <span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>
          }
          Verificar integridad
        </button>
      </div>
    </section>

    <form [formGroup]="filtros" (ngSubmit)="buscar()" class="card mb-3">
      <div class="card-body row g-2 align-items-end">
        <div class="col-12 col-md-3">
          <label class="form-label small" for="f-tipo">Tipo de evento</label>
          <select id="f-tipo" class="form-select form-select-sm" formControlName="tipo">
            <option value="">Todos</option>
            <optgroup label="Control previo">
              @for (t of tiposControlPrevio; track t) {
                <option [value]="t">{{ t }}</option>
              }
            </optgroup>
            <optgroup label="Plataforma">
              @for (t of tiposPlataforma; track t) {
                <option [value]="t">{{ t }}</option>
              }
            </optgroup>
          </select>
        </div>
        <div class="col-6 col-md-2">
          <label class="form-label small" for="f-origen">Origen</label>
          <select id="f-origen" class="form-select form-select-sm" formControlName="origen">
            <option value="">Todos</option>
            <option value="CONTROL_PREVIO">Control previo</option>
            <option value="PLATAFORMA">Plataforma</option>
          </select>
        </div>
        <div class="col-6 col-md-3">
          <label class="form-label small" for="f-emergencia">Emergencia</label>
          <select id="f-emergencia" class="form-select form-select-sm" formControlName="emergencia">
            <option value="">Todas</option>
            @for (e of emergencias.emergencias(); track e.id) {
              <option [value]="e.id">{{ e.nombre }}</option>
            }
          </select>
        </div>
        <div class="col-6 col-md-2">
          <label class="form-label small" for="f-desde">Desde</label>
          <input id="f-desde" type="date" class="form-control form-control-sm" formControlName="desde" />
        </div>
        <div class="col-6 col-md-2">
          <label class="form-label small" for="f-hasta">Hasta</label>
          <input id="f-hasta" type="date" class="form-control form-control-sm" formControlName="hasta" />
        </div>
        <div class="col-12 d-flex gap-2 justify-content-end">
          <button type="button" class="btn btn-sm btn-light" (click)="limpiar()">Limpiar</button>
          <button type="submit" class="btn btn-sm btn-primary" [disabled]="cargando()">
            @if (cargando()) {
              <span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>
            }
            Filtrar
          </button>
        </div>
      </div>
    </form>

    @if (error(); as e) {
      <div class="alert alert-danger" role="alert">{{ e }}</div>
    }

    @if (pagina(); as p) {
      <div class="d-flex flex-wrap align-items-center gap-2 mb-2 small text-body-secondary">
        <span>{{ p.total }} {{ p.total === 1 ? 'entrada' : 'entradas' }} · más recientes primero</span>
        @if (p.total > 0) {
          <span class="ms-auto">Mostrando {{ p.offset + 1 }}–{{ p.offset + p.entradas.length }}</span>
        }
      </div>

      <section class="card">
        <ul class="list-group list-group-flush">
          @for (e of p.entradas; track e.seq) {
            <li class="list-group-item py-3" [attr.data-seq]="e.seq">
              <div class="d-flex flex-wrap gap-2 align-items-center">
                <span class="badge text-bg-light border font-monospace">#{{ e.seq }}</span>
                <code class="small">{{ e.tipo_evento }}</code>
                @if (e.origen === 'CONTROL_PREVIO') {
                  <span class="badge rounded-pill bg-info-subtle text-info-emphasis">Control previo</span>
                } @else {
                  <span class="badge rounded-pill bg-primary-subtle text-primary-emphasis">Plataforma</span>
                }
                <small class="text-body-secondary ms-auto">{{ e.fecha | date: 'medium' }}</small>
              </div>
              <div class="fw-semibold mt-1">{{ e.resumen }}</div>
              <div class="small text-body-secondary">{{ e.responsable }}</div>
              @if (e.motivo) {
                <div class="small mt-1"><strong>Motivo:</strong> {{ e.motivo }}</div>
              }
              <div class="small text-body-secondary mt-1 d-flex flex-wrap gap-3">
                @if (e.validacion_id) {
                  <span>Validación <code>{{ e.validacion_id }}</code></span>
                }
                @if (e.emergencia_id) {
                  <span>Emergencia <code>{{ e.emergencia_id }}</code></span>
                }
                @if (e.evidencia_ref) {
                  <span>Evidencia <code>{{ e.evidencia_ref }}</code></span>
                }
              </div>
              @if (e.datos) {
                <details class="small mt-1">
                  <summary>Detalle</summary>
                  <pre class="mb-0 mt-1 detalle-registro">{{ e.datos | json }}</pre>
                </details>
              }
              <div class="small font-monospace text-body-secondary text-truncate mt-1" [attr.title]="e.hash">
                <i class="bi bi-hash"></i>{{ e.hash.slice(0, 16) }}… ← {{ e.prev_hash.slice(0, 16) }}…
              </div>
            </li>
          } @empty {
            <li class="list-group-item text-body-secondary py-4 text-center">No hay entradas para esos filtros.</li>
          }
        </ul>
      </section>

      @if (p.total > p.limit) {
        <nav class="d-flex align-items-center gap-2 mt-3" aria-label="Paginación de la bitácora">
          <button type="button" class="btn btn-sm btn-light" (click)="irA(p.offset - p.limit)" [disabled]="p.offset === 0 || cargando()">
            <i class="bi bi-arrow-left"></i> Más recientes
          </button>
          <span class="small text-body-secondary mx-auto">Página {{ paginaActual() }} de {{ totalPaginas() }}</span>
          <button type="button" class="btn btn-sm btn-light" (click)="irA(p.offset + p.limit)" [disabled]="p.offset + p.limit >= p.total || cargando()">
            Más antiguas <i class="bi bi-arrow-right"></i>
          </button>
        </nav>
      }
    } @else if (cargando()) {
      <div class="text-center text-body-secondary py-5"><span class="spinner-border spinner-border-sm"></span> Leyendo la Bitácora…</div>
    }
  `,
})
export class BitacoraPage {
  private readonly bitacora = inject(BitacoraService);
  protected readonly emergencias = inject(EmergenciasStore);
  protected readonly tiposControlPrevio = TIPOS_CONTROL_PREVIO;
  protected readonly tiposPlataforma = TIPOS_PLATAFORMA;

  protected readonly filtros = inject(FormBuilder).nonNullable.group({
    tipo: '',
    origen: '' as OrigenEvento | '',
    emergencia: '',
    desde: '',
    hasta: '',
  });

  protected readonly pagina = signal<PaginaBitacora | null>(null);
  /** Lo último que reportó el servidor: la verificación explícita o la de la última página. */
  private readonly integridadVerificada = signal<IntegridadBitacora | null>(null);
  protected readonly integridad = computed(() => this.integridadVerificada() ?? this.pagina()?.integridad ?? null);
  protected readonly cargando = signal(false);
  protected readonly verificando = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly paginaActual = computed(() => {
    const p = this.pagina();
    return p ? Math.floor(p.offset / p.limit) + 1 : 1;
  });
  protected readonly totalPaginas = computed(() => {
    const p = this.pagina();
    return p ? Math.max(1, Math.ceil(p.total / p.limit)) : 1;
  });
  private consulta = 0;

  constructor() {
    void this.cargar(0);
  }

  protected buscar(): void {
    void this.cargar(0);
  }

  protected limpiar(): void {
    this.filtros.reset();
    void this.cargar(0);
  }

  protected irA(offset: number): void {
    void this.cargar(Math.max(0, offset));
  }

  protected async verificar(): Promise<void> {
    this.verificando.set(true);
    this.error.set(null);
    try {
      this.integridadVerificada.set(await this.bitacora.integridad());
    } catch (e) {
      this.error.set(e instanceof Error ? e.message : 'No se pudo verificar la Bitácora.');
    } finally {
      this.verificando.set(false);
    }
  }

  private async cargar(offset: number): Promise<void> {
    const v = this.filtros.getRawValue();
    if (v.desde && v.hasta && v.desde > v.hasta) {
      this.error.set('La fecha desde no puede ser posterior a la fecha hasta.');
      return;
    }
    const consulta = ++this.consulta; // descarta respuestas viejas si se filtra rápido
    this.cargando.set(true);
    this.error.set(null);
    try {
      const p = await this.bitacora.consultar({
        tipos: v.tipo ? [v.tipo] : [],
        origen: v.origen || null,
        emergenciaId: v.emergencia || null,
        desde: v.desde || null,
        hasta: v.hasta || null,
        offset,
        limit: TAMANO_PAGINA,
        orden: 'desc',
      });
      if (consulta !== this.consulta) return;
      this.pagina.set(p);
      this.integridadVerificada.set(null);
    } catch (e) {
      if (consulta !== this.consulta) return;
      this.pagina.set(null);
      this.error.set(e instanceof Error ? e.message : 'No se pudo leer la Bitácora.');
    } finally {
      if (consulta === this.consulta) this.cargando.set(false);
    }
  }
}
