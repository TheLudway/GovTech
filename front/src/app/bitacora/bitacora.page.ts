import { DatePipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { ResultadoVerificacion } from './bitacora';
import { BitacoraService } from './bitacora.service';

const SIN_EMERGENCIA = '__ninguna__';

@Component({
  selector: 'app-bitacora',
  imports: [DatePipe],
  template: `
    <section class="card mb-4">
      <div class="card-body d-flex flex-wrap align-items-center gap-3">
        <span class="tarjeta-modulo-icono"><i class="bi bi-link-45deg"></i></span>
        <div class="flex-grow-1">
          <h2 class="h6 mb-1">Cadena de integridad</h2>
          <p class="small text-body-secondary mb-0">
            Cada entrada guarda el hash SHA-256 de la anterior. Si alguien edita o borra una entrada
            pasada, la cadena se rompe en ese punto (ADR 0002). Las entradas no se pueden editar.
          </p>
        </div>
        @if (verificacion(); as v) {
          @if (v.integra) {
            <span class="badge rounded-pill bg-success-subtle text-success-emphasis fs-6">
              <i class="bi bi-shield-fill-check"></i> Íntegra ({{ entradas().length }} entradas)
            </span>
          } @else {
            <span class="badge rounded-pill bg-danger fs-6">
              <i class="bi bi-shield-exclamation"></i> Alterada desde la entrada #{{ v.seqAlterada }}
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

    <div class="d-flex flex-wrap align-items-center gap-2 mb-3">
      <label class="small text-body-secondary" for="f-emergencia">Emergencia</label>
      <select id="f-emergencia" class="form-select form-select-sm w-auto" (change)="filtro.set($any($event.target).value)">
        <option value="">Todas</option>
        @for (e of emergencias.emergencias(); track e.id) {
          <option [value]="e.id">{{ e.nombre }}</option>
        }
        <option [value]="SIN_EMERGENCIA">Sin emergencia (catálogo, sistema)</option>
      </select>
      <span class="small text-body-secondary ms-auto">{{ entradasFiltradas().length }} entradas</span>
    </div>

    <section class="card">
      <ul class="list-group list-group-flush">
        @for (e of entradasFiltradas(); track e.seq) {
          <li class="list-group-item py-3">
            <div class="d-flex flex-wrap gap-2 align-items-center">
              <span class="badge text-bg-light border font-monospace">#{{ e.seq }}</span>
              <code class="small">{{ e.tipo }}</code>
              <small class="text-body-secondary ms-auto">{{ e.fecha | date: 'medium' }}</small>
            </div>
            <div class="fw-semibold mt-1">{{ e.descripcion }}</div>
            <div class="small text-body-secondary">{{ e.usuario }} · {{ e.perfil }}</div>
            <div class="small mt-1"><strong>Motivo:</strong> {{ e.motivo }}</div>
            <div class="small font-monospace text-body-secondary text-truncate mt-1" [attr.title]="e.hash">
              <i class="bi bi-hash"></i>{{ e.hash.slice(0, 16) }}… ← {{ e.hashPrevio.slice(0, 16) }}…
            </div>
          </li>
        } @empty {
          <li class="list-group-item text-body-secondary py-4 text-center">No hay entradas.</li>
        }
      </ul>
    </section>
  `,
})
export class BitacoraPage {
  private readonly bitacora = inject(BitacoraService);
  protected readonly emergencias = inject(EmergenciasStore);
  protected readonly SIN_EMERGENCIA = SIN_EMERGENCIA;
  protected readonly entradas = this.bitacora.entradas;
  protected readonly filtro = signal('');
  protected readonly entradasFiltradas = computed(() => {
    const f = this.filtro();
    return [...this.entradas()]
      .filter((e) => {
        const id = (e.datos as { emergenciaId?: string })?.emergenciaId;
        return !f || (f === SIN_EMERGENCIA ? !id : id === f);
      })
      .reverse();
  });
  protected readonly verificacion = signal<ResultadoVerificacion | null>(null);
  protected readonly verificando = signal(false);

  constructor() {
    void this.verificar();
  }

  protected async verificar(): Promise<void> {
    this.verificando.set(true);
    try {
      this.verificacion.set(await this.bitacora.verificar());
    } finally {
      this.verificando.set(false);
    }
  }
}
