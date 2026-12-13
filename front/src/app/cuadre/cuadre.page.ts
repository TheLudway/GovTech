import { Component, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { AuthService } from '../auth/auth.service';
import { ErrorDeValidacion } from '../comun';
import { CopCortoPipe } from '../cop-corto.pipe';
import { DatosIniciales } from '../datos-iniciales';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { Cuadre, EstadoCondicionCuadre } from './cuadre-api.service';
import { CuadreStore } from './cuadre.store';

const ETIQUETAS_CONDICION: Record<string, string> = {
  facturado_no_supera_asignado: 'Facturado ≤ asignado',
  asignado_respeta_tope_rubro: 'Asignado ≤ tope del rubro',
  recibido_coincide_con_facturado_dian: 'Recibido = facturado (DIAN)',
  autorizado_no_supera_recibido: 'Autorizado ≤ recibido en terreno',
};

const ESTILOS_ESTADO: Record<EstadoCondicionCuadre, string> = {
  CUMPLE: 'text-bg-success',
  ALERTA_PREVENTIVA: 'text-bg-warning',
  BLOQUEO_DURO: 'text-bg-danger',
};

/** Pieza 6: Cuadre Permanente y Autorización de Giro, calculado en vivo en el backend. */
@Component({
  selector: 'app-cuadre',
  imports: [ReactiveFormsModule, CopCortoPipe],
  template: `
    <div class="alert alert-demo d-flex align-items-start gap-2 mb-4" role="note">
      <i class="bi bi-info-circle"></i>
      <div>
        El backend evalúa, al instante y por Asignación, las 4 condiciones del Cuadre Permanente.
        Un <strong>Bloqueo Duro</strong> (aritmética o cupo) nunca se levanta con una excepción; una
        <strong>Alerta Preventiva</strong> sí, si la aprueban el Actor y el Coordinador.
      </div>
    </div>

    @if (store.cargando()) {
      <p class="text-muted"><i class="bi bi-hourglass-split"></i> Consultando el Cuadre…</p>
    }
    @if (store.error()) {
      <div class="alert alert-danger" role="alert">{{ store.error() }}</div>
    }

    @for (resumen of store.resumenes(); track resumen.rubro_codigo) {
      <section class="card mb-4" data-rubro-cuadre [attr.data-codigo]="resumen.rubro_codigo">
        <div class="card-header d-flex justify-content-between align-items-center flex-wrap gap-2">
          <strong>{{ resumen.rubro_codigo }}</strong>
          <div class="d-flex gap-2">
            <span class="badge text-bg-success">{{ resumen.operaciones_en_regla }} en regla</span>
            <span class="badge text-bg-warning">{{ resumen.operaciones_con_alerta }} con alerta</span>
            <span class="badge text-bg-danger">{{ resumen.operaciones_bloqueadas }} bloqueadas</span>
          </div>
        </div>
        @if (resumen.total_operaciones === 0) {
          <div class="card-body text-muted">Sin Asignaciones aprobadas todavía en este Rubro.</div>
        } @else {
          <ul class="list-group list-group-flush">
            @for (cuadre of resumen.cuadres; track cuadre.asignacion_id) {
              <li class="list-group-item" [attr.data-asignacion]="cuadre.asignacion_id">
                <div class="d-flex justify-content-between align-items-start flex-wrap gap-2">
                  <div>
                    <div><strong>{{ cuadre.asignacion_id }}</strong></div>
                    <div class="small text-muted">
                      Asignado {{ cuadre.monto_asignado_cop | copCorto }} · Facturado
                      {{ cuadre.monto_facturado_cop | copCorto }} · Recibido
                      {{ cuadre.monto_recibido_cop | copCorto }}
                    </div>
                  </div>
                  @if (cuadre.autorizacion_giro_habilitada) {
                    <span class="badge text-bg-success"><i class="bi bi-check-circle"></i> Autorización de Giro habilitada</span>
                  } @else if (cuadre.bloqueos_duros.length) {
                    <span class="badge text-bg-danger">Bloqueo Duro</span>
                  } @else {
                    <span class="badge text-bg-warning">Alerta Preventiva</span>
                  }
                </div>
                <ul class="list-inline mt-2 mb-0">
                  @for (condicion of cuadre.condiciones; track condicion.nombre) {
                    <li class="list-inline-item mb-1">
                      <span class="badge" [class]="estiloCondicion(condicion.estado)" [title]="condicion.detalle">
                        {{ etiquetaCondicion(condicion.nombre) }}
                      </span>
                    </li>
                  }
                </ul>
                @if (cuadre.excepcion) {
                  <p class="small text-muted mb-0 mt-1">
                    <i class="bi bi-shield-check"></i> Excepción registrada por el Actor ({{ cuadre.excepcion.actor_responsable }})
                    y el Coordinador ({{ cuadre.excepcion.coordinador_responsable }}): {{ cuadre.excepcion.justificacion }}
                  </p>
                } @else if (!cuadre.bloqueos_duros.length && cuadre.alertas_preventivas.length && puedeRegistrarExcepcion()) {
                  @if (asignacionExcepcion() === cuadre.asignacion_id) {
                    <form class="mt-2 d-flex flex-column gap-2" [formGroup]="formExcepcion" (ngSubmit)="confirmarExcepcion(cuadre)">
                      <textarea class="form-control form-control-sm" formControlName="justificacion" placeholder="Justificación auditable (mínimo 10 caracteres)"></textarea>
                      <div class="d-flex gap-2">
                        <button type="submit" class="btn btn-sm btn-warning" [disabled]="guardandoExcepcion()">Confirmar excepción</button>
                        <button type="button" class="btn btn-sm btn-outline-secondary" (click)="cancelarExcepcion()">Cancelar</button>
                      </div>
                      @if (errorExcepcion()) {
                        <div class="text-danger small">{{ errorExcepcion() }}</div>
                      }
                    </form>
                  } @else {
                    <button type="button" class="btn btn-sm btn-outline-warning mt-2" (click)="iniciarExcepcion(cuadre.asignacion_id)">
                      Registrar excepción
                    </button>
                  }
                }
              </li>
            }
          </ul>
        }
      </section>
    } @empty {
      @if (!store.cargando()) {
        <p class="text-muted">No hay Rubros asociados a esta Emergencia todavía.</p>
      }
    }
  `,
})
export class CuadrePage {
  protected readonly store = inject(CuadreStore);
  protected readonly emergencias = inject(EmergenciasStore);
  private readonly auth = inject(AuthService);
  private readonly datosIniciales = inject(DatosIniciales);
  private readonly fb = inject(FormBuilder).nonNullable;

  protected readonly asignacionExcepcion = signal<string | null>(null);
  protected readonly guardandoExcepcion = signal(false);
  protected readonly errorExcepcion = signal<string | null>(null);
  protected readonly puedeRegistrarExcepcion = computed(() => ['coordinador', 'actor'].includes(this.auth.usuario()?.perfil ?? ''));
  protected readonly formExcepcion = this.fb.group({ justificacion: this.fb.control('') });

  constructor() {
    void this.datosIniciales.cargar().then(() => this.store.actualizar());
  }

  protected etiquetaCondicion(nombre: string): string {
    return ETIQUETAS_CONDICION[nombre] ?? nombre;
  }

  protected estiloCondicion(estado: EstadoCondicionCuadre): string {
    return ESTILOS_ESTADO[estado];
  }

  protected iniciarExcepcion(asignacionId: string): void {
    this.errorExcepcion.set(null);
    this.formExcepcion.reset({ justificacion: '' });
    this.asignacionExcepcion.set(asignacionId);
  }

  protected cancelarExcepcion(): void {
    this.asignacionExcepcion.set(null);
  }

  protected async confirmarExcepcion(cuadre: Cuadre): Promise<void> {
    const usuario = this.auth.usuario();
    if (!usuario) return;
    this.errorExcepcion.set(null);
    this.guardandoExcepcion.set(true);
    try {
      await this.store.registrarExcepcion(cuadre.asignacion_id, {
        justificacion: this.formExcepcion.getRawValue().justificacion,
        actorResponsable: `${usuario.nombre} · Actor`,
        coordinadorResponsable: `${usuario.nombre} · Coordinador`,
      });
      this.asignacionExcepcion.set(null);
    } catch (e) {
      this.errorExcepcion.set(e instanceof ErrorDeValidacion ? e.errores.join(' ') : e instanceof Error ? e.message : 'Error inesperado.');
    } finally {
      this.guardandoExcepcion.set(false);
    }
  }
}
