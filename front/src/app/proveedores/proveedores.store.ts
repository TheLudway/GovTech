import { Injectable, computed, inject, signal } from '@angular/core';
import { AuthService } from '../auth/auth.service';
import { ErrorDeValidacion, hoyISO } from '../comun';
import {
  DecisionRevision,
  PoliticaTope,
  ResolucionRegimen,
  SolicitudValidacion,
  ValidacionProveedor,
  validarDecision,
  validarSolicitud,
} from './control-previo';
import { ControlPrevioService } from './control-previo.service';

export type OpcionesVerificacion = Pick<SolicitudValidacion, 'tieneRup' | 'inscripcionTardia' | 'ciiuIncongruente' | 'posibleConflicto'>;

/** Resultado de validar: la validación como quedó y, si un paso falló, el mensaje. */
export interface ResultadoValidacion {
  validacion: ValidacionProveedor;
  error: string | null;
}

/**
 * Estado de la pantalla de Proveedores y de Revisión Humana. La fuente de verdad es el backend:
 * el store solo guarda la última lista leída y la reemplaza con lo que el servidor devuelve.
 */
@Injectable({ providedIn: 'root' })
export class ProveedoresStore {
  private readonly api = inject(ControlPrevioService);
  private readonly auth = inject(AuthService);

  private readonly _validaciones = signal<ValidacionProveedor[]>([]);
  private readonly _politicas = signal<PoliticaTope[]>([]);
  readonly validaciones = this._validaciones.asReadonly();
  readonly politicas = this._politicas.asReadonly();
  readonly pendientes = computed(() => this._validaciones().filter((v) => v.estado_validacion === 'PENDIENTE DE REVISIÓN HUMANA'));
  readonly esCoordinador = computed(() => this.auth.usuario()?.perfil === 'coordinador');
  readonly puedeValidar = computed(() => ['coordinador', 'actor'].includes(this.auth.usuario()?.perfil ?? ''));
  /** La política que el backend aplicaría hoy: la de vigencia más reciente ya iniciada. */
  readonly politicaVigente = computed(() => {
    const hoy = hoyISO();
    return this._politicas().filter((p) => p.vigente_desde <= hoy).at(-1) ?? null;
  });

  async cargar(emergenciaId?: string | null): Promise<void> {
    const [lista, politicas] = await Promise.all([this.api.listar({ emergenciaId }), this.api.listarPoliticas()]);
    this._validaciones.set(lista);
    this._politicas.set([...politicas].sort((a, b) => a.vigente_desde.localeCompare(b.vigente_desde)));
  }

  /**
   * Corre el control previo completo en el backend: inicio (régimen), verificación legal y trayectoria.
   * Se detiene si el régimen no queda definido o si hay bloqueo duro: esos casos pasan a Revisión Humana
   * o quedan rechazados según lo que diga el backend.
   */
  async validar(s: SolicitudValidacion): Promise<ResultadoValidacion> {
    const errores = validarSolicitud(s);
    if (errores.length) throw new ErrorDeValidacion(errores);

    let v = await this.api.iniciar(s);
    this.poner(v);
    try {
      if (v.estado_regimen === 'DEFINIDO') {
        v = await this.correrVerificaciones(v.validacion_id, s);
      }
      return { validacion: v, error: null };
    } catch (e) {
      // La validación existe en el backend aunque un paso falle; se muestra como quedó.
      const actual = await this.api.obtener(v.validacion_id).catch(() => v);
      this.poner(actual);
      return { validacion: actual, error: e instanceof Error ? e.message : 'Error inesperado.' };
    }
  }

  /** Repite verificación legal y trayectoria, por ejemplo tras resolver el régimen. */
  async reverificar(id: string, o: OpcionesVerificacion): Promise<ValidacionProveedor> {
    return this.correrVerificaciones(id, o);
  }

  async resolverRevision(id: string, d: DecisionRevision): Promise<ValidacionProveedor> {
    const errores = validarDecision(d);
    if (errores.length) throw new ErrorDeValidacion(errores);
    const v = await this.api.resolverRevision(id, d);
    this.poner(v);
    return v;
  }

  async resolverRegimen(id: string, r: ResolucionRegimen): Promise<ValidacionProveedor> {
    const errores: string[] = [];
    if (!r.fundamento.trim()) errores.push('Indica el fundamento normativo.');
    if (!r.motivo.trim()) errores.push('La resolución exige un motivo.');
    if (!r.evidenciaRef.trim()) errores.push('Indica la referencia de la evidencia.');
    if (errores.length) throw new ErrorDeValidacion(errores);
    const v = await this.api.resolverRegimen(id, r);
    this.poner(v);
    return v;
  }

  async registrarPolitica(p: Omit<PoliticaTope, 'responsable'>): Promise<PoliticaTope> {
    const errores: string[] = [];
    if (!p.version.trim()) errores.push('Escribe la versión de la política.');
    if (!p.motivo.trim()) errores.push('La política exige un motivo.');
    if (!(p.tope_inscripcion_tardia_cop > 0) || !(p.tope_trayectoria_limitada_cop > 0)) errores.push('Los topes deben ser mayores que cero.');
    if (errores.length) throw new ErrorDeValidacion(errores);
    const nueva = await this.api.registrarPolitica(p);
    this._politicas.update((l) => [...l, nueva].sort((a, b) => a.vigente_desde.localeCompare(b.vigente_desde)));
    return nueva;
  }

  private async correrVerificaciones(id: string, o: OpcionesVerificacion): Promise<ValidacionProveedor> {
    let v = await this.api.verificarLegal(id, o.tieneRup);
    this.poner(v);
    if (v.estado_validacion !== 'RECHAZADO' && v.verificacion_legal_limpia) {
      v = await this.api.evaluarTrayectoria(id, o);
      this.poner(v);
    }
    return v;
  }

  /** Reemplaza (o agrega al inicio) la validación con la versión del servidor. */
  private poner(v: ValidacionProveedor): void {
    this._validaciones.update((lista) =>
      lista.some((x) => x.validacion_id === v.validacion_id) ? lista.map((x) => (x.validacion_id === v.validacion_id ? v : x)) : [v, ...lista],
    );
  }
}
