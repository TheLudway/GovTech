import { Component, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ErrorDeValidacion } from '../comun';
import { DatosIniciales } from '../datos-iniciales';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { CatalogoStore } from '../rubros/catalogo.store';
import { RubrosStore } from '../rubros/rubros.store';
import {
  ACTORES,
  ActorTipo,
  ESTADOS_VALIDACION,
  EstadoValidacion,
  FONDOS,
  MODALIDADES,
  ModalidadContratacion,
  OrigenFondos,
  REGIMENES,
  RegimenContractual,
  ValidacionProveedor,
} from './control-previo';
import { DetalleValidacion, EstadoValidacionBadge } from './detalle-validacion';
import { ProveedoresStore } from './proveedores.store';

const FUNDAMENTO_1523 = 'Ley 1523 de 2012, art. 66 (régimen especial para situaciones de desastre)';

/** Validación de Proveedor contra el Control Previo del backend (pieza 3). */
@Component({
  selector: 'app-proveedores',
  imports: [ReactiveFormsModule, RouterLink, DetalleValidacion, EstadoValidacionBadge],
  template: `
    @let emergencia = emergencias.seleccionada();
    <div class="alert alert-demo d-flex align-items-start gap-2 mb-4" role="note">
      <i class="bi bi-info-circle"></i>
      <div>
        El backend valida al proveedor con RUES, SECOP, sanciones y PEP (vía Croma) y decide el
        <strong>Estado de Validación</strong>. Ese estado nunca autoriza un giro: solo dice si el proveedor puede recibir una
        asignación y con qué tope. Cada paso queda en la Bitácora.
      </div>
    </div>

    @if (!store.politicaVigente() && cargado()) {
      <div class="alert alert-warning small" role="alert" data-sin-politica>
        <i class="bi bi-exclamation-triangle"></i> No hay una política de tope vigente: toda validación quedará
        <strong>pendiente de revisión humana</strong>.
        @if (store.esCoordinador()) {
          <a routerLink="/revision">Registra la política en Revisión humana.</a>
        } @else {
          El Coordinador debe registrarla.
        }
      </div>
    }

    @if (error(); as e) {
      <div class="alert alert-danger" role="alert">
        @for (m of e; track m) {
          <div>{{ m }}</div>
        }
      </div>
    }

    @if (resultado(); as r) {
      <section class="card mb-4 border-2" [class.border-success]="r.estado_validacion === 'VALIDADO'" role="status" data-resultado>
        <div class="card-body">
          <div class="d-flex align-items-start gap-2 mb-2">
            <h2 class="h6 mb-0 flex-grow-1">Resultado para {{ r.proveedor_nombre || r.proveedor_id }}</h2>
            <button type="button" class="btn-close" aria-label="Cerrar" (click)="resultado.set(null)"></button>
          </div>
          <app-detalle-validacion [validacion]="r" />
          @if (r.estado_validacion === 'PENDIENTE DE REVISIÓN HUMANA') {
            <p class="small mt-2 mb-0">
              <i class="bi bi-signpost-2"></i> El Coordinador debe decidir este caso en
              @if (store.esCoordinador()) {
                <a routerLink="/revision">Revisión humana</a>.
              } @else {
                Revisión humana.
              }
            </p>
          }
        </div>
      </section>
    }

    @if (store.puedeValidar()) {
      <form [formGroup]="form" (ngSubmit)="validar()" class="card mb-4">
        <div class="card-body">
          <h2 class="h6 mb-3"><i class="bi bi-shield-check"></i> Validar proveedor</h2>
          @if (!emergencia) {
            <p class="text-body-secondary mb-0">
              Primero elige la emergencia en <a routerLink="/rubros">Rubros y topes</a>.
            </p>
          } @else {
            <p class="small text-body-secondary">Emergencia: <strong>{{ emergencia.nombre }}</strong></p>
            <div class="row g-3">
              <div class="col-12 col-md-7">
                <label class="form-label" for="p-nombre">Nombre o razón social</label>
                <input id="p-nombre" class="form-control" formControlName="nombre" autocomplete="off" />
              </div>
              <div class="col-12 col-md-5">
                <label class="form-label" for="p-doc">NIT o documento</label>
                <input id="p-doc" class="form-control" formControlName="documento" inputmode="numeric" autocomplete="off" />
              </div>
              <div class="col-12 col-md-5">
                <label class="form-label" for="p-rubro">Rubro del gasto</label>
                <select id="p-rubro" class="form-select" formControlName="rubro">
                  <option value="">Elige un rubro</option>
                  @for (r of rubros(); track r.codigo) {
                    <option [value]="r.codigo">{{ r.nombre }}</option>
                  }
                </select>
              </div>
              <div class="col-12 col-md-7">
                <label class="form-label" for="p-proposito">Propósito del gasto</label>
                <input id="p-proposito" class="form-control" formControlName="proposito" />
              </div>
              <div class="col-6 col-md-3">
                <label class="form-label" for="p-actor">Tipo de actor</label>
                <select id="p-actor" class="form-select" formControlName="actorTipo">
                  @for (o of actores; track o[0]) {
                    <option [value]="o[0]">{{ o[1] }}</option>
                  }
                </select>
              </div>
              <div class="col-6 col-md-3">
                <label class="form-label" for="p-fondos">Origen de fondos</label>
                <select id="p-fondos" class="form-select" formControlName="origenFondos">
                  @for (o of fondos; track o[0]) {
                    <option [value]="o[0]">{{ o[1] }}</option>
                  }
                </select>
              </div>
              <div class="col-12 col-md-6">
                <label class="form-label" for="p-modalidad">Modalidad</label>
                <select id="p-modalidad" class="form-select" formControlName="modalidad">
                  @for (o of modalidades; track o[0]) {
                    <option [value]="o[0]">{{ o[1] }}</option>
                  }
                </select>
              </div>
              <div class="col-12 col-md-5">
                <label class="form-label" for="p-regimen">Régimen contractual declarado</label>
                <select id="p-regimen" class="form-select" formControlName="regimen">
                  @for (o of regimenes; track o[0]) {
                    <option [value]="o[0]">{{ o[1] }}</option>
                  }
                  <option value="SIN_DETERMINAR">No lo sé (lo resuelve el Coordinador)</option>
                </select>
              </div>
              <div class="col-12 col-md-7">
                <label class="form-label" for="p-fundamento">Fundamento normativo</label>
                <input id="p-fundamento" class="form-control" formControlName="fundamento" />
              </div>
              <div class="col-12 col-md-4">
                <label class="form-label" for="p-rup">¿Tiene RUP vigente?</label>
                <select id="p-rup" class="form-select" formControlName="rup">
                  <option value="si">Sí</option>
                  <option value="no">No</option>
                  <option value="">No se sabe</option>
                </select>
              </div>
              <div class="col-12 col-md-8 d-flex flex-column justify-content-end gap-1 small">
                <label class="form-check mb-0"><input type="checkbox" class="form-check-input" formControlName="inscripcionTardia" /> Se inscribió después de la emergencia</label>
                <label class="form-check mb-0"><input type="checkbox" class="form-check-input" formControlName="ciiuIncongruente" /> Su actividad (CIIU) no coincide con el gasto</label>
                <label class="form-check mb-0"><input type="checkbox" class="form-check-input" formControlName="posibleConflicto" /> Hay un posible conflicto de interés</label>
              </div>
            </div>
            <div class="d-flex justify-content-end mt-3">
              <button type="submit" class="btn btn-primary" [disabled]="validando()">
                @if (validando()) {
                  <span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span> Consultando RUES, SECOP y PEP…
                } @else {
                  Validar
                }
              </button>
            </div>
          }
        </div>
      </form>
    }

    <section class="card">
      <div class="card-body pb-2 d-flex flex-wrap align-items-center gap-2">
        <h2 class="h6 mb-0 me-auto">Validaciones de esta emergencia</h2>
        <select class="form-select form-select-sm w-auto" aria-label="Filtrar por estado" [value]="filtro()" (change)="filtrar($event)">
          <option value="">Todos los estados</option>
          @for (e of estados; track e[0]) {
            <option [value]="e[0]">{{ e[1].etiqueta }}</option>
          }
        </select>
        <button type="button" class="btn btn-sm btn-light" (click)="recargar()" [disabled]="cargando()">
          <i class="bi bi-arrow-clockwise"></i> Actualizar
        </button>
      </div>
      <ul class="list-group list-group-flush">
        @for (v of visibles(); track v.validacion_id) {
          <li class="list-group-item" [attr.data-validacion]="v.validacion_id">
            <button type="button" class="btn btn-link p-0 text-start text-decoration-none w-100 d-flex flex-wrap gap-2 align-items-center"
              (click)="abrir(v)" [attr.aria-expanded]="abierta() === v.validacion_id">
              <strong class="me-auto">{{ v.proveedor_nombre || v.proveedor_id }}</strong>
              <app-estado-validacion [estado]="v.estado_validacion" />
            </button>
            @if (abierta() === v.validacion_id) {
              <div class="mt-2"><app-detalle-validacion [validacion]="v" /></div>
            }
          </li>
        } @empty {
          <li class="list-group-item text-body-secondary text-center py-4">
            {{ cargando() ? 'Leyendo validaciones…' : 'Aún no hay validaciones.' }}
          </li>
        }
      </ul>
    </section>
  `,
})
export class ProveedoresPage {
  protected readonly store = inject(ProveedoresStore);
  protected readonly emergencias = inject(EmergenciasStore);
  private readonly rubrosStore = inject(RubrosStore);
  private readonly catalogo = inject(CatalogoStore);

  protected readonly actores = Object.entries(ACTORES) as [ActorTipo, string][];
  protected readonly fondos = Object.entries(FONDOS) as [OrigenFondos, string][];
  protected readonly modalidades = Object.entries(MODALIDADES) as [ModalidadContratacion, string][];
  protected readonly regimenes = Object.entries(REGIMENES) as [RegimenContractual, string][];
  protected readonly estados = Object.entries(ESTADOS_VALIDACION) as [EstadoValidacion, (typeof ESTADOS_VALIDACION)[EstadoValidacion]][];

  /** Rubros de la emergencia; si aún no tiene, los activos del catálogo. */
  protected readonly rubros = computed(() => {
    const deEmergencia = this.rubrosStore.rubros().map((r) => ({ codigo: r.codigo, nombre: r.nombre }));
    return deEmergencia.length ? deEmergencia : this.catalogo.activos().map((r) => ({ codigo: r.codigo, nombre: r.nombre }));
  });

  protected readonly form = inject(FormBuilder).nonNullable.group({
    nombre: '',
    documento: '',
    rubro: '',
    proposito: '',
    actorTipo: 'PUBLICO' as ActorTipo,
    origenFondos: 'PUBLICO' as OrigenFondos,
    modalidad: 'CONTRATACION_DIRECTA' as ModalidadContratacion,
    regimen: 'LEY_1523_DERECHO_PRIVADO' as RegimenContractual,
    fundamento: FUNDAMENTO_1523,
    rup: '' as 'si' | 'no' | '',
    inscripcionTardia: false,
    ciiuIncongruente: false,
    posibleConflicto: false,
  });

  protected readonly validando = signal(false);
  protected readonly cargando = signal(false);
  protected readonly cargado = signal(false);
  protected readonly error = signal<string[] | null>(null);
  protected readonly resultado = signal<ValidacionProveedor | null>(null);
  protected readonly abierta = signal<string | null>(null);
  protected readonly filtro = signal<EstadoValidacion | ''>('');
  protected readonly visibles = computed(() => {
    const f = this.filtro();
    return f ? this.store.validaciones().filter((v) => v.estado_validacion === f) : this.store.validaciones();
  });

  constructor() {
    void inject(DatosIniciales).cargar();
    // Desde Procesos de emergencia se llega con el oferente ya elegido.
    const q = inject(ActivatedRoute).snapshot.queryParamMap;
    this.form.patchValue({ nombre: q.get('nombre') ?? '', documento: q.get('documento') ?? '' });
    void this.recargar();
  }

  protected async recargar(): Promise<void> {
    this.cargando.set(true);
    try {
      await this.store.cargar(this.emergencias.seleccionada()?.id ?? null);
      this.cargado.set(true);
    } catch (e) {
      this.error.set(mensajes(e));
    } finally {
      this.cargando.set(false);
    }
  }

  protected async validar(): Promise<void> {
    const emergencia = this.emergencias.seleccionada();
    if (!emergencia) return;
    const v = this.form.getRawValue();
    this.error.set(null);
    this.resultado.set(null);
    this.validando.set(true);
    try {
      const r = await this.store.validar({
        nombre: v.nombre,
        documento: v.documento,
        emergenciaId: emergencia.id,
        rubroId: v.rubro,
        proposito: v.proposito,
        actorTipo: v.actorTipo,
        origenFondos: v.origenFondos,
        modalidad: v.modalidad,
        regimen: v.regimen,
        fundamento: v.regimen === 'SIN_DETERMINAR' ? '' : v.fundamento,
        tieneRup: v.rup === 'si' ? true : v.rup === 'no' ? false : null,
        inscripcionTardia: v.inscripcionTardia,
        ciiuIncongruente: v.ciiuIncongruente,
        posibleConflicto: v.posibleConflicto,
      });
      this.resultado.set(r.validacion);
      if (r.error) this.error.set([r.error]);
      this.form.patchValue({ nombre: '', documento: '' });
    } catch (e) {
      this.error.set(mensajes(e));
    } finally {
      this.validando.set(false);
    }
  }

  protected abrir(v: ValidacionProveedor): void {
    this.abierta.update((id) => (id === v.validacion_id ? null : v.validacion_id));
  }

  protected filtrar(ev: Event): void {
    this.filtro.set((ev.target as HTMLSelectElement).value as EstadoValidacion | '');
  }
}

export function mensajes(e: unknown): string[] {
  if (e instanceof ErrorDeValidacion) return e.errores;
  return [e instanceof Error ? e.message : 'Error inesperado.'];
}
