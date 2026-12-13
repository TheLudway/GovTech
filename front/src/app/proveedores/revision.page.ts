import { Component, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { hoyISO } from '../comun';
import { CopCortoPipe } from '../cop-corto.pipe';
import { CriterioTopeReducido, DecisionHumana, REGIMENES, ResolucionRegimen, ValidacionProveedor } from './control-previo';
import { DetalleValidacion } from './detalle-validacion';
import { mensajes } from './proveedores.page';
import { ProveedoresStore } from './proveedores.store';

/**
 * Revisión Humana (ADR 0007): el Coordinador decide los casos que el control automático no
 * puede cerrar. Cada decisión exige motivo y evidencia, la aplica el backend y queda en la Bitácora.
 */
@Component({
  selector: 'app-revision',
  imports: [ReactiveFormsModule, CopCortoPipe, DetalleValidacion],
  template: `
    <div class="guia" role="note">
      <i class="bi bi-signpost-2"></i>
      <div>
        <strong>Qué hacer ahora</strong>
        <p class="mb-0">{{ guia() }}</p>
      </div>
    </div>

    @if (error(); as e) {
      <div class="alert alert-danger" role="alert">
        @for (m of e; track m) {
          <div>{{ m }}</div>
        }
      </div>
    }
    @if (aviso(); as a) {
      <div class="alert alert-success resultado" role="status">
        <i class="bi bi-check2-circle"></i>
        <div class="flex-grow-1">{{ a }}</div>
        <button type="button" class="btn-close" aria-label="Cerrar" (click)="aviso.set(null)"></button>
      </div>
    }

    <section class="card mb-4" data-politica>
      <div class="card-body">
        <div class="d-flex flex-wrap align-items-center gap-2 mb-2">
          <h2 class="h6 mb-0 me-auto"><i class="bi bi-sliders"></i> Política de tope individual</h2>
          @if (store.politicaVigente(); as p) {
            <span class="badge rounded-pill bg-success-subtle text-success-emphasis">Vigente: {{ p.version }} desde {{ p.vigente_desde }}</span>
          } @else {
            <span class="badge rounded-pill bg-warning-subtle text-warning-emphasis">Sin política vigente</span>
          }
          <button type="button" class="btn btn-sm btn-outline-primary" (click)="mostrarPolitica.set(!mostrarPolitica())">
            {{ mostrarPolitica() ? 'Cancelar' : 'Nueva versión' }}
          </button>
        </div>
        @if (store.politicaVigente(); as p) {
          <p class="small mb-0 text-body-secondary">
            Empresa reciente: menos de {{ p.umbral_antiguedad_dias }} días. Trayectoria mínima: {{ p.minimo_contratos_acreditados }} contratos.
            Tope por inscripción tardía {{ p.tope_inscripcion_tardia_cop | copCorto }}; por trayectoria limitada {{ p.tope_trayectoria_limitada_cop | copCorto }}.
          </p>
        } @else {
          <p class="small mb-0">Sin política, el backend deja a todo proveedor pendiente de revisión humana. Las versiones rigen desde hoy en adelante, nunca hacia atrás.</p>
        }
        @if (mostrarPolitica()) {
          <form [formGroup]="politica" (ngSubmit)="registrarPolitica()" class="row g-2 mt-2">
            <div class="col-6 col-md-2">
              <label class="form-label small" for="pol-version">Versión</label>
              <input id="pol-version" class="form-control form-control-sm" formControlName="version" />
            </div>
            <div class="col-6 col-md-2">
              <label class="form-label small" for="pol-desde">Vigente desde</label>
              <input id="pol-desde" type="date" class="form-control form-control-sm" formControlName="vigente_desde" [min]="hoy" />
            </div>
            <div class="col-6 col-md-2">
              <label class="form-label small" for="pol-dias">Días de antigüedad</label>
              <input id="pol-dias" type="number" min="0" class="form-control form-control-sm" formControlName="umbral_antiguedad_dias" />
            </div>
            <div class="col-6 col-md-2">
              <label class="form-label small" for="pol-contratos">Contratos mínimos</label>
              <input id="pol-contratos" type="number" min="0" class="form-control form-control-sm" formControlName="minimo_contratos_acreditados" />
            </div>
            <div class="col-6 col-md-2">
              <label class="form-label small" for="pol-tardia">Tope inscripción tardía</label>
              <input id="pol-tardia" type="number" min="1" class="form-control form-control-sm" formControlName="tope_inscripcion_tardia_cop" />
            </div>
            <div class="col-6 col-md-2">
              <label class="form-label small" for="pol-limitada">Tope trayectoria limitada</label>
              <input id="pol-limitada" type="number" min="1" class="form-control form-control-sm" formControlName="tope_trayectoria_limitada_cop" />
            </div>
            <div class="col-12 col-md-10">
              <label class="form-label small" for="pol-motivo">Motivo</label>
              <input id="pol-motivo" class="form-control form-control-sm" formControlName="motivo" />
            </div>
            <div class="col-12 col-md-2 d-flex align-items-end">
              <button type="submit" class="btn btn-sm btn-primary w-100" [disabled]="enviando()">Registrar</button>
            </div>
          </form>
        }
      </div>
    </section>

    <h2 class="h6 mb-2">Casos pendientes ({{ store.pendientes().length }})</h2>
    @for (v of store.pendientes(); track v.validacion_id) {
      <section class="card mb-3" [attr.data-caso]="v.validacion_id">
        <div class="card-body">
          <div class="d-flex flex-wrap align-items-center gap-2 mb-2">
            <h3 class="h6 mb-0 me-auto">{{ v.proveedor_nombre || v.proveedor_id }}</h3>
            <span class="small text-body-secondary">Emergencia <code>{{ v.contexto.emergencia_id }}</code> · rubro <code>{{ v.contexto.rubro_id }}</code></span>
          </div>
          <app-detalle-validacion [validacion]="v" />

          @if (caso() === v.validacion_id) {
            <hr />
            @if (v.estado_regimen !== 'DEFINIDO') {
              <form [formGroup]="regimen" (ngSubmit)="resolverRegimen(v)" class="row g-2" data-form-regimen>
                <p class="small mb-1 col-12">Primero define el régimen contractual. Después vuelve a correr las verificaciones.</p>
                <div class="col-12 col-md-5">
                  <label class="form-label small" for="r-regimen">Régimen aplicable</label>
                  <select id="r-regimen" class="form-select form-select-sm" formControlName="regimen">
                    @for (o of regimenes; track o[0]) {
                      <option [value]="o[0]">{{ o[1] }}</option>
                    }
                  </select>
                </div>
                <div class="col-12 col-md-7">
                  <label class="form-label small" for="r-fundamento">Fundamento normativo</label>
                  <input id="r-fundamento" class="form-control form-control-sm" formControlName="fundamento" />
                </div>
                <div class="col-12 col-md-7">
                  <label class="form-label small" for="r-motivo">Motivo</label>
                  <input id="r-motivo" class="form-control form-control-sm" formControlName="motivo" />
                </div>
                <div class="col-12 col-md-5">
                  <label class="form-label small" for="r-evidencia">Referencia de la evidencia</label>
                  <input id="r-evidencia" class="form-control form-control-sm" formControlName="evidenciaRef" />
                </div>
                <div class="col-12 d-flex justify-content-end gap-2">
                  <button type="button" class="btn btn-sm btn-light" (click)="caso.set(null)">Cancelar</button>
                  <button type="submit" class="btn btn-sm btn-primary" [disabled]="enviando()">Definir régimen</button>
                </div>
              </form>
            } @else {
              <form [formGroup]="decision" (ngSubmit)="decidir(v)" class="row g-2" data-form-decision>
                <div class="col-12 col-md-4">
                  <label class="form-label small" for="d-decision">Decisión</label>
                  <select id="d-decision" class="form-select form-select-sm" formControlName="decision">
                    <option value="VALIDADO">Validar</option>
                    <option value="VALIDADO CON TOPE REDUCIDO">Validar con tope reducido</option>
                    <option value="RECHAZADO">Rechazar</option>
                  </select>
                </div>
                @if (decision.controls.decision.value === 'VALIDADO CON TOPE REDUCIDO') {
                  <div class="col-12 col-md-4">
                    <label class="form-label small" for="d-criterio">Criterio del tope</label>
                    <select id="d-criterio" class="form-select form-select-sm" formControlName="criterio">
                      <option value="INSCRIPCION_TARDIA">Inscripción tardía</option>
                      <option value="TRAYECTORIA_LIMITADA">Trayectoria limitada</option>
                    </select>
                  </div>
                }
                <div class="col-12 col-md-4">
                  <label class="form-label small" for="d-evidencia">Referencia de la evidencia</label>
                  <input id="d-evidencia" class="form-control form-control-sm" formControlName="evidenciaRef" placeholder="Acta, oficio o consulta" />
                </div>
                <div class="col-12">
                  <label class="form-label small" for="d-motivo">Motivo de la decisión</label>
                  <textarea id="d-motivo" rows="2" class="form-control form-control-sm" formControlName="motivo"></textarea>
                </div>
                @if (decision.controls.decision.value === 'RECHAZADO') {
                  <label class="form-check small col-12 ms-2">
                    <input type="checkbox" class="form-check-input" formControlName="confirmar" />
                    Confirmo que hay inhabilidad legal o falsedad documental (ADR 0007: solo esto justifica un rechazo).
                  </label>
                }
                <div class="col-12 d-flex flex-wrap justify-content-end gap-2">
                  <button type="button" class="btn btn-sm btn-light" (click)="caso.set(null)">Cancelar</button>
                  <button type="submit" class="btn btn-sm btn-primary" [disabled]="enviando()">Registrar decisión</button>
                </div>
              </form>
            }
          } @else {
            <div class="d-flex flex-wrap justify-content-end gap-2 mt-2">
              @if (v.estado_regimen === 'DEFINIDO' && !v.verificacion_legal_limpia) {
                <button type="button" class="btn btn-sm btn-outline-secondary" (click)="reverificar(v)" [disabled]="enviando()">
                  <i class="bi bi-arrow-repeat"></i> Volver a verificar
                </button>
              }
              <button type="button" class="btn btn-sm btn-primary" (click)="abrir(v)">Resolver</button>
            </div>
          }
        </div>
      </section>
    } @empty {
      <div class="card"><div class="card-body text-center text-body-secondary py-4">
        {{ cargando() ? 'Leyendo casos…' : 'No hay casos pendientes de revisión humana.' }}
      </div></div>
    }
  `,
})
export class RevisionPage {
  protected readonly store = inject(ProveedoresStore);
  private readonly fb = inject(FormBuilder).nonNullable;
  protected readonly hoy = hoyISO();
  protected readonly regimenes = Object.entries(REGIMENES) as [ResolucionRegimen['regimen'], string][];

  protected readonly caso = signal<string | null>(null);
  protected readonly enviando = signal(false);
  protected readonly cargando = signal(false);
  protected readonly mostrarPolitica = signal(false);
  protected readonly error = signal<string[] | null>(null);
  protected readonly aviso = signal<string | null>(null);
  protected readonly guia = computed(() => {
    if (!this.store.politicaVigente()) return 'Registra la política de tope individual. Sin ella ningún proveedor puede quedar validado.';
    const n = this.store.pendientes().length;
    if (!n) return 'No hay nada pendiente. Los casos aparecen aquí cuando el control automático no puede decidir.';
    return `Hay ${n} ${n === 1 ? 'caso' : 'casos'} por decidir. Revisa los motivos, elige la decisión y escribe por qué.`;
  });

  protected readonly decision = this.fb.group({
    decision: 'VALIDADO' as DecisionHumana,
    criterio: 'INSCRIPCION_TARDIA' as CriterioTopeReducido,
    motivo: '',
    evidenciaRef: '',
    confirmar: false,
  });
  protected readonly regimen = this.fb.group({
    regimen: 'LEY_1523_DERECHO_PRIVADO' as ResolucionRegimen['regimen'],
    fundamento: '',
    motivo: '',
    evidenciaRef: '',
  });
  protected readonly politica = this.fb.group({
    version: '',
    vigente_desde: this.hoy,
    umbral_antiguedad_dias: 365,
    minimo_contratos_acreditados: 3,
    tope_inscripcion_tardia_cop: 80_000_000,
    tope_trayectoria_limitada_cop: 120_000_000,
    motivo: '',
  });

  constructor() {
    void this.cargar();
  }

  protected abrir(v: ValidacionProveedor): void {
    this.decision.reset();
    this.regimen.reset();
    this.error.set(null);
    this.caso.set(v.validacion_id);
  }

  protected async decidir(v: ValidacionProveedor): Promise<void> {
    const d = this.decision.getRawValue();
    await this.enviar(async () => {
      const r = await this.store.resolverRevision(v.validacion_id, {
        decision: d.decision,
        motivo: d.motivo,
        evidenciaRef: d.evidenciaRef,
        criterioTopeReducido: d.decision === 'VALIDADO CON TOPE REDUCIDO' ? d.criterio : null,
        confirmarInhabilidad: d.confirmar,
      });
      this.caso.set(null);
      this.aviso.set(`${r.proveedor_nombre || r.proveedor_id}: ${r.estado_validacion}. La decisión quedó en la Bitácora (#${r.bitacora_seqs.at(-1)}).`);
    });
  }

  protected async resolverRegimen(v: ValidacionProveedor): Promise<void> {
    const r = this.regimen.getRawValue();
    await this.enviar(async () => {
      await this.store.resolverRegimen(v.validacion_id, r);
      this.caso.set(null);
      this.aviso.set('Régimen definido. Ahora vuelve a correr las verificaciones del proveedor.');
    });
  }

  protected async reverificar(v: ValidacionProveedor): Promise<void> {
    await this.enviar(async () => {
      const r = await this.store.reverificar(v.validacion_id, {
        tieneRup: null,
        inscripcionTardia: false,
        ciiuIncongruente: false,
        posibleConflicto: false,
      });
      this.aviso.set(`Verificación repetida: ${r.estado_validacion}.`);
    });
  }

  protected async registrarPolitica(): Promise<void> {
    const p = this.politica.getRawValue();
    await this.enviar(async () => {
      const nueva = await this.store.registrarPolitica(p);
      this.mostrarPolitica.set(false);
      this.politica.reset();
      this.aviso.set(`Política ${nueva.version} registrada desde ${nueva.vigente_desde}.`);
    });
  }

  private async cargar(): Promise<void> {
    this.cargando.set(true);
    try {
      await this.store.cargar(null);
    } catch (e) {
      this.error.set(mensajes(e));
    } finally {
      this.cargando.set(false);
    }
  }

  private async enviar(accion: () => Promise<void>): Promise<void> {
    this.enviando.set(true);
    this.error.set(null);
    this.aviso.set(null);
    try {
      await accion();
    } catch (e) {
      this.error.set(mensajes(e));
    } finally {
      this.enviando.set(false);
    }
  }
}
