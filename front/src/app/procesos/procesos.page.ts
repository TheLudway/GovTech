import { DatePipe } from '@angular/common';
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';
import { AuthService } from '../auth/auth.service';
import { CopCortoPipe } from '../cop-corto.pipe';
import {
  DetalleProcesoBiddersResponse,
  EmergenciaApiService,
  ListadoProcesosEmergenciaResponse,
  NivelEmergencia,
  VeredictoBidder,
} from '../emergencias/emergencia-api.service';

const NIVELES: Record<NivelEmergencia, string> = {
  CONFIRMADO: 'bg-danger-subtle text-danger-emphasis',
  PROBABLE: 'bg-warning-subtle text-warning-emphasis',
  POR_CONFIRMAR: 'bg-secondary-subtle text-secondary-emphasis',
};

const VEREDICTOS: Record<VeredictoBidder, { etiqueta: string; clase: string }> = {
  VALIDADO: { etiqueta: 'Sin alertas', clase: 'bg-success-subtle text-success-emphasis' },
  ALERTA_PREVENTIVA: { etiqueta: 'Alerta preventiva', clase: 'bg-warning-subtle text-warning-emphasis' },
  BLOQUEO_DURO: { etiqueta: 'Bloqueo duro', clase: 'bg-danger-subtle text-danger-emphasis' },
  PENDIENTE_REVISION_HUMANA: { etiqueta: 'Revisión humana', clase: 'bg-info-subtle text-info-emphasis' },
};

/** Procesos de SECOP clasificados como emergencia y el control previo de cada oferente, desde la API. */
@Component({
  selector: 'app-procesos',
  imports: [ReactiveFormsModule, RouterLink, CopCortoPipe, DatePipe],
  template: `
    <form [formGroup]="filtros" (ngSubmit)="buscar()" class="card mb-3">
      <div class="card-body row g-2 align-items-end">
        <div class="col-12 col-md-5">
          <label class="form-label small" for="pr-busqueda">Buscar en SECOP</label>
          <input id="pr-busqueda" class="form-control form-control-sm" formControlName="busqueda" placeholder="Vacío: sismo, urgencia manifiesta, calamidad" />
        </div>
        <div class="col-6 col-md-2">
          <label class="form-label small" for="pr-nivel">Nivel</label>
          <select id="pr-nivel" class="form-select form-select-sm" formControlName="nivel">
            <option value="">Todos</option>
            <option value="CONFIRMADO">Confirmado</option>
            <option value="PROBABLE">Probable</option>
            <option value="POR_CONFIRMAR">Por confirmar</option>
          </select>
        </div>
        <div class="col-6 col-md-3">
          <label class="form-label small" for="pr-depto">Departamento</label>
          <input id="pr-depto" class="form-control form-control-sm" formControlName="departamento" />
        </div>
        <div class="col-12 col-md-2">
          <button type="submit" class="btn btn-sm btn-primary w-100" [disabled]="cargando()">
            @if (cargando()) {
              <span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>
            }
            Buscar
          </button>
        </div>
      </div>
    </form>

    @if (error(); as e) {
      <div class="alert alert-danger" role="alert">{{ e }}</div>
    }

    @if (listado(); as l) {
      <div class="barra-contexto">
        <span><small>Procesos</small> {{ l.resumen.total_procesos }}</span>
        <span><small>Confirmados</small> {{ l.resumen.confirmados }}</span>
        <span><small>Probables</small> {{ l.resumen.probables }}</span>
        <span><small>Por confirmar</small> {{ l.resumen.por_confirmar }}</span>
        <span><small>Monto estimado</small> {{ l.resumen.monto_estimado_total_cop | copCorto }}</span>
      </div>
      <p class="small text-body-secondary">El nivel lo calcula una heurística de la API sobre el texto del proceso; no es una confirmación oficial.</p>

      <section class="card">
        <ul class="list-group list-group-flush">
          @for (p of l.items; track p.id) {
            <li class="list-group-item" [attr.data-proceso]="p.id">
              <div class="d-flex flex-wrap gap-2 align-items-start">
                <div class="flex-grow-1">
                  <div class="fw-semibold">{{ p.objeto }}</div>
                  <div class="small text-body-secondary">
                    {{ p.entidad.nombre }} · {{ p.entidad.municipio || p.entidad.departamento || 'Sin ubicación' }} ·
                    {{ p.modalidad || 'Modalidad sin dato' }} · {{ p.estado_proceso || 'Sin estado' }}
                    @if (p.fecha_publicacion) {
                      · {{ p.fecha_publicacion | date: 'mediumDate' }}
                    }
                  </div>
                </div>
                <span class="badge rounded-pill {{ niveles[p.clasificacion_emergencia.nivel] }}">{{ p.clasificacion_emergencia.nivel }}</span>
                <strong class="small">{{ p.valor_base_cop | copCorto }}</strong>
              </div>
              <div class="d-flex flex-wrap gap-2 mt-2 small">
                <span class="text-body-secondary">Rubro sugerido: {{ p.clasificacion_emergencia.rubro_sugerido.nombre }}</span>
                <span class="text-body-secondary">· {{ p.bidders_resumen.proveedores_respondientes_reportados }} oferentes</span>
                @if (p.url_secop) {
                  <a [href]="p.url_secop" target="_blank" rel="noopener">Ver en SECOP <i class="bi bi-box-arrow-up-right"></i></a>
                }
                <button type="button" class="btn btn-sm btn-outline-primary ms-auto" (click)="verOferentes(p.id)" [disabled]="cargandoDetalle() === p.id">
                  @if (cargandoDetalle() === p.id) {
                    <span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span> Consultando oferentes…
                  } @else {
                    {{ detalle()?.proceso?.id === p.id ? 'Ocultar oferentes' : 'Control previo de oferentes' }}
                  }
                </button>
              </div>

              @if (detalle(); as d) {
                @if (d.proceso.id === p.id) {
                  <div class="mt-3" data-oferentes>
                    @if (d.mensaje_sobres) {
                      <div class="alert alert-light border small mb-2"><i class="bi bi-envelope"></i> {{ d.mensaje_sobres }}</div>
                    }
                    <div class="small mb-2">{{ d.bidders_total }} oferentes · {{ d.bidders_con_alertas }} con alertas</div>
                    <ul class="list-group">
                      @for (b of d.bidders; track b.id) {
                        <li class="list-group-item small" [attr.data-oferente]="b.documento_nit">
                          <div class="d-flex flex-wrap gap-2 align-items-center">
                            <strong class="me-auto">{{ b.razon_social }}</strong>
                            <span class="text-body-secondary">{{ b.tipo_documento || 'Doc.' }} {{ b.documento_nit || 'sin documento' }}</span>
                            <span class="badge rounded-pill {{ veredictos[b.control_previo.veredicto].clase }}">{{ veredictos[b.control_previo.veredicto].etiqueta }}</span>
                            @if (b.adjudicado) {
                              <span class="badge rounded-pill text-bg-light border">Adjudicado</span>
                            }
                          </div>
                          @if (b.control_previo.alertas.length) {
                            <ul class="mb-1 mt-1">
                              @for (a of b.control_previo.alertas; track a) {
                                <li>{{ a }}</li>
                              }
                            </ul>
                          }
                          @if (puedeValidar() && b.documento_nit) {
                            <a class="btn btn-sm btn-link px-0" routerLink="/proveedores" [queryParams]="{ nombre: b.razon_social, documento: b.documento_nit }">
                              Validar como proveedor <i class="bi bi-arrow-right"></i>
                            </a>
                          }
                        </li>
                      } @empty {
                        <li class="list-group-item small text-body-secondary">Sin oferentes visibles.</li>
                      }
                    </ul>
                  </div>
                }
              }
            </li>
          } @empty {
            <li class="list-group-item text-body-secondary text-center py-4">No hay procesos para esa búsqueda.</li>
          }
        </ul>
      </section>
    } @else if (cargando()) {
      <div class="text-center text-body-secondary py-5"><span class="spinner-border spinner-border-sm"></span> Consultando SECOP…</div>
    }
  `,
})
export class ProcesosPage {
  private readonly api = inject(EmergenciaApiService);
  private readonly auth = inject(AuthService);
  protected readonly niveles = NIVELES;
  protected readonly veredictos = VEREDICTOS;

  protected readonly filtros = inject(FormBuilder).nonNullable.group({
    busqueda: '',
    nivel: '' as NivelEmergencia | '',
    departamento: '',
  });
  protected readonly listado = signal<ListadoProcesosEmergenciaResponse | null>(null);
  protected readonly detalle = signal<DetalleProcesoBiddersResponse | null>(null);
  protected readonly cargando = signal(false);
  protected readonly cargandoDetalle = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);
  private consulta?: Subscription;
  private consultaDetalle?: Subscription;

  constructor() {
    inject(DestroyRef).onDestroy(() => {
      this.consulta?.unsubscribe();
      this.consultaDetalle?.unsubscribe();
    });
    this.buscar();
  }

  protected puedeValidar(): boolean {
    return ['coordinador', 'actor'].includes(this.auth.usuario()?.perfil ?? '');
  }

  protected buscar(): void {
    const f = this.filtros.getRawValue();
    this.consulta?.unsubscribe();
    this.cargando.set(true);
    this.error.set(null);
    this.detalle.set(null);
    this.consulta = this.api
      .buscarProcesos({ busqueda: f.busqueda, nivel: f.nivel || null, departamento: f.departamento, soloActivos: true, limit: 30 })
      .subscribe({
        next: (l) => {
          this.listado.set(l);
          this.cargando.set(false);
        },
        error: (e: Error) => {
          this.listado.set(null);
          this.error.set(e.message);
          this.cargando.set(false);
        },
      });
  }

  protected verOferentes(id: string): void {
    if (this.detalle()?.proceso.id === id) {
      this.detalle.set(null);
      return;
    }
    this.consultaDetalle?.unsubscribe();
    this.cargandoDetalle.set(id);
    this.error.set(null);
    this.consultaDetalle = this.api.detalleProceso(id).subscribe({
      next: (d) => {
        this.detalle.set(d);
        this.cargandoDetalle.set(null);
      },
      error: (e: Error) => {
        this.error.set(e.message);
        this.cargandoDetalle.set(null);
      },
    });
  }
}
