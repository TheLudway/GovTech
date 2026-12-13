import { Component, input } from '@angular/core';
import { CopCortoPipe } from '../cop-corto.pipe';
import { ESTADOS_VALIDACION, EstadoValidacion, MODALIDADES, REGIMENES, ValidacionProveedor } from './control-previo';

/** Etiqueta del Estado de Validación tal como lo devuelve el backend. */
@Component({
  selector: 'app-estado-validacion',
  template: `
    @let e = info(estado());
    <span class="badge rounded-pill {{ e.clase }}" [attr.data-estado]="estado()"><i class="bi {{ e.icono }}"></i> {{ e.etiqueta }}</span>
  `,
})
export class EstadoValidacionBadge {
  readonly estado = input.required<EstadoValidacion>();
  protected info(e: EstadoValidacion) {
    return ESTADOS_VALIDACION[e];
  }
}

/** Lo que el backend sabe de una validación: motivos, alertas, fuentes consultadas y decisiones. */
@Component({
  selector: 'app-detalle-validacion',
  imports: [CopCortoPipe, EstadoValidacionBadge],
  template: `
    @let v = validacion();
    <div class="d-flex flex-wrap align-items-center gap-2 mb-2">
      <app-estado-validacion [estado]="v.estado_validacion" />
      <span class="small text-body-secondary">
        {{ v.proveedor_documento }} · <code>{{ v.validacion_id }}</code>
      </span>
    </div>
    <dl class="row small mb-2">
      <dt class="col-5 col-md-4">Régimen</dt>
      <dd class="col-7 col-md-8">
        @if (v.estado_regimen === 'DEFINIDO') {
          {{ regimen(v.regimen_aplicable) }}
        } @else {
          <span class="text-warning-emphasis">{{ v.estado_regimen === 'CONTRADICTORIO' ? 'Contradictorio' : 'Sin resolver' }}</span>
        }
        · {{ modalidad(v.contexto.modalidad) }}
      </dd>
      <dt class="col-5 col-md-4">Tope individual</dt>
      <dd class="col-7 col-md-8">
        @if (v.tope_individual_cop !== null) {
          {{ v.tope_individual_cop | copCorto }} · usado {{ v.acumulado_proveedor_emergencia_cop | copCorto }} · margen
          {{ v.margen_individual_disponible_cop ?? 0 | copCorto }}
        } @else if (v.estado_validacion === 'VALIDADO') {
          Sin tope individual
        } @else {
          —
        }
      </dd>
      @if (v.politica_version_aplicada) {
        <dt class="col-5 col-md-4">Política aplicada</dt>
        <dd class="col-7 col-md-8"><code>{{ v.politica_version_aplicada }}</code></dd>
      }
    </dl>

    @if (v.motivos_pendientes.length) {
      <div class="small fw-semibold">{{ v.estado_validacion === 'RECHAZADO' ? 'Motivos' : 'Pendiente' }}</div>
      <ul class="small mb-2" data-motivos>
        @for (m of v.motivos_pendientes; track m) {
          <li>{{ m }}</li>
        }
      </ul>
    }
    @if (v.alertas_no_bloqueantes.length) {
      <div class="small fw-semibold">Alertas que no bloquean</div>
      <ul class="small mb-2">
        @for (a of v.alertas_no_bloqueantes; track a) {
          <li>{{ a }}</li>
        }
      </ul>
    }
    @if (v.consultas_legales.length) {
      <details class="small mb-2">
        <summary>Fuentes consultadas ({{ v.consultas_legales.length }})</summary>
        <ul class="mb-0 mt-1">
          @for (c of v.consultas_legales; track $index) {
            <li>
              <strong>{{ c.fuente }}</strong> · {{ c.resultado }} · {{ c.vigencia_estado }} · {{ c.fecha_consulta }}
              <code>{{ c.referencia_evidencia }}</code>
            </li>
          }
        </ul>
      </details>
    }
    @if (v.historial_resoluciones.length) {
      <div class="small fw-semibold">Decisiones de Revisión Humana</div>
      <ul class="small mb-2">
        @for (h of v.historial_resoluciones; track $index) {
          <li>
            {{ h.fecha }} · {{ h.estado_previo }} → <strong>{{ h.nuevo_estado }}</strong> · {{ h.responsable }}.
            Motivo: {{ h.motivo }} <code>{{ h.evidencia_ref }}</code>
          </li>
        }
      </ul>
    }
    <div class="small text-body-secondary"><i class="bi bi-journal-text"></i> Bitácora: entradas {{ seqs(v) }}</div>
  `,
})
export class DetalleValidacion {
  readonly validacion = input.required<ValidacionProveedor>();
  protected regimen(r: string): string {
    return REGIMENES[r as keyof typeof REGIMENES] ?? r;
  }
  protected modalidad(m: keyof typeof MODALIDADES): string {
    return MODALIDADES[m] ?? m;
  }
  protected seqs(v: ValidacionProveedor): string {
    return v.bitacora_seqs.map((s) => `#${s}`).join(', ');
  }
}
