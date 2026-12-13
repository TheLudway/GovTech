import { Injectable, computed, effect, inject, signal } from '@angular/core';
import { ActoresApiService } from '../actores/actores-api.service';
import { AuthService } from '../auth/auth.service';
import { TipoEvento } from '../bitacora/bitacora';
import { BitacoraService } from '../bitacora/bitacora.service';
import { ErrorDeValidacion, guardarJson, leerJson } from '../comun';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { RubroCatalogo } from './catalogo.domain';
import { CatalogoStore } from './catalogo.store';
import {
  Compromiso,
  ConfigPresupuestal,
  EstadoRubrosV1,
  Evaluacion,
  EvaluacionCambio,
  LineaRubro,
  MAX_PB,
  RESERVA,
  SolicitudExcepcion,
  aplicarAsociacion,
  aplicarCambioCompromiso,
  aplicarCompromiso,
  aplicarModificacion,
  aplicarQuitar,
  aplicarReasignacion,
  bolsaTotal,
  calcularLinea,
  cop,
  pct,
  rubrosQuePasanASobreTope,
  sumaPb,
  tope,
  validarAnulacion,
  validarAsociacion,
  validarModificacion,
  validarMotivo,
  validarNuevoCompromiso,
  validarQuitar,
  validarReasignacion,
  validarVerificacion,
} from './rubros.domain';

export const STORAGE_PRESUPUESTO = 'govtech_presupuesto_v1';
/** Modelo anterior (una sola Bolsa global). Se lee para migrar y no se borra. */
export const STORAGE_RUBROS_V1 = 'govtech_rubros_v1';

const DEMO_EN = '2026-08-20T00:00:00.000Z';
const SISTEMA = 'Sistema (datos de demostración)';

function compromisoDemo(id: string, aportante: string, monto: number, estado: 'VERIFICADO' | 'PRESENTADO'): Compromiso {
  return {
    id,
    aportante,
    monto,
    estado,
    registradoPor: SISTEMA,
    registradoEn: DEMO_EN,
    ...(estado === 'VERIFICADO' ? { verificadoPor: SISTEMA, verificadoEn: DEMO_EN } : {}),
    demo: true,
  };
}

/** Configuración SINTÉTICA de demostración: Bolsa de $500.000 millones y 5 rubros. */
export function configDemo(emergenciaId: string): ConfigPresupuestal {
  return {
    emergenciaId,
    compromisos: [
      compromisoDemo('COMP-001', 'Aporte nacional (demo)', 350_000_000_000, 'VERIFICADO'),
      compromisoDemo('COMP-002', 'Aporte departamental (demo)', 100_000_000_000, 'VERIFICADO'),
      compromisoDemo('COMP-003', 'Cooperación internacional (demo)', 50_000_000_000, 'VERIFICADO'),
      compromisoDemo('COMP-004', 'Donación privada (demo)', 30_000_000_000, 'PRESENTADO'),
    ],
    lineas: [
      { codigo: 'RUB-AGUA', porcentajePb: 2500, asignado: 118_000_000_000 },
      { codigo: 'RUB-ALOJ', porcentajePb: 2000, asignado: 46_000_000_000 },
      { codigo: 'RUB-SALUD', porcentajePb: 2000, asignado: 31_500_000_000 },
      { codigo: 'RUB-ALIM', porcentajePb: 1500, asignado: 75_000_000_000 },
      { codigo: 'RUB-PREV', porcentajePb: 1000, asignado: 12_000_000_000 },
    ],
    excepcion: null,
  };
}

function vacia(emergenciaId: string): ConfigPresupuestal {
  return { emergenciaId, compromisos: [], lineas: [], excepcion: null };
}

interface Evento {
  tipo: TipoEvento;
  descripcion: string;
  motivo: string;
  datos: Record<string, unknown>;
}

/** Configuración presupuestal de cada emergencia: compromisos, rubros asociados y topes. */
@Injectable({ providedIn: 'root' })
export class RubrosStore {
  private readonly auth = inject(AuthService);
  private readonly bitacora = inject(BitacoraService);
  private readonly emergencias = inject(EmergenciasStore);
  private readonly catalogo = inject(CatalogoStore);
  private readonly actoresApi = inject(ActoresApiService);

  private readonly _configs = signal<Record<string, ConfigPresupuestal>>(leerJson(STORAGE_PRESUPUESTO, {}));
  /**
   * Bolsa Total real del backend (#24), para la Emergencia seleccionada. `null` mientras no se ha
   * podido consultar (o todavía no hay Emergencia): en ese caso se usa la suma de los Compromisos
   * simulados localmente, igual que antes. Se actualiza sola al cambiar de Emergencia.
   */
  private readonly _bolsaTotalReal = signal<number | null>(null);

  readonly emergencia = this.emergencias.seleccionada;
  readonly config = computed(() => {
    const e = this.emergencia();
    return e ? (this._configs()[e.id] ?? vacia(e.id)) : null;
  });
  readonly rubros = computed(() => {
    const c = this.config();
    if (!c) return [];
    const bolsa = this.bolsaVigente(c);
    return c.lineas.map((l) => {
      const calc = calcularLinea(bolsa, l);
      const r = this.catalogo.rubros().find((x) => x.codigo === l.codigo);
      return { ...calc, nombre: r?.nombre ?? l.codigo, descripcion: r?.descripcion ?? '', inactivo: r?.estado === 'INACTIVO' };
    });
  });
  // Reimplementa resumen() de rubros.domain.ts sustituyendo la Bolsa Total local por la real del
  // backend cuando está disponible, sin tocar esa función pura ni sus pruebas (rubros.domain.spec.ts).
  readonly resumen = computed(() => {
    const c = this.config();
    if (!c) return null;
    const bolsa = this.bolsaVigente(c);
    const lineas = c.lineas.map((l) => calcularLinea(bolsa, l));
    const distribuidoPb = sumaPb(c.lineas);
    const reservaPb = MAX_PB - distribuidoPb;
    return {
      bolsaTotal: bolsa,
      presentado: c.compromisos.filter((x) => x.estado === 'PRESENTADO').reduce((s, x) => s + x.monto, 0),
      compromisosVerificados: c.compromisos.filter((x) => x.estado === 'VERIFICADO').length,
      distribuidoPb,
      reservaPb,
      reservaMonto: reservaPb > 0 ? tope(bolsa, reservaPb) : 0,
      totalTopes: lineas.reduce((s, l) => s + l.tope, 0),
      totalAsignado: lineas.reduce((s, l) => s + l.asignado, 0),
      totalCupo: lineas.reduce((s, l) => s + l.cupo, 0),
      rubrosSobreTope: lineas.filter((l) => l.estado === 'SOBRE_TOPE').length,
      rubrosCercaDelTope: lineas.filter((l) => l.cercaDelTope).length,
      superaCien: distribuidoPb > MAX_PB,
    };
  });
  readonly compromisos = computed(() => this.config()?.compromisos ?? []);
  /** Rubros activos del catálogo que aún no están en esta emergencia. */
  readonly disponibles = computed(() => {
    const usados = new Set(this.config()?.lineas.map((l) => l.codigo) ?? []);
    return this.catalogo.activos().filter((r) => !usados.has(r.codigo));
  });
  /** Solo el Coordinador define rubros y reasigna porcentajes (GLOSSARY.md). */
  readonly puedeEditar = computed(() => this.auth.usuario()?.perfil === 'coordinador');

  constructor() {
    // Al cambiar de Emergencia, consulta su Bolsa Total real. Si falla (sin backend, sin red, aún
    // no migrado), se queda en `null` y rubros()/resumen() siguen con la suma local de Compromisos.
    effect(() => {
      const id = this.emergencia()?.id;
      if (!id) {
        this._bolsaTotalReal.set(null);
        return;
      }
      this.actoresApi.bolsaTotal(id).then(
        (bolsa) => {
          if (this.emergencia()?.id === id) this._bolsaTotalReal.set(bolsa);
        },
        () => {
          if (this.emergencia()?.id === id) this._bolsaTotalReal.set(null);
        },
      );
    });
  }

  private bolsaVigente(c: ConfigPresupuestal): number {
    return this._bolsaTotalReal() ?? bolsaTotal(c.compromisos);
  }

  tieneConfig(emergenciaId: string): boolean {
    return emergenciaId in this._configs();
  }

  /** Nombres de las emergencias donde el rubro está asociado. */
  usoEnEmergencias(codigo: string): string[] {
    const configs = this._configs();
    return this.emergencias
      .emergencias()
      .filter((e) => configs[e.id]?.lineas.some((l) => l.codigo === codigo))
      .map((e) => e.nombre);
  }

  // ---------- Evaluaciones (para mostrar errores antes de confirmar) ----------

  evaluarAsociar(d: LineaRubro, motivo: string, exc?: SolicitudExcepcion): EvaluacionCambio {
    return conMotivo(validarAsociacion(this.actual(), this.catalogo.rubros(), d, exc), motivo);
  }

  evaluarModificar(codigo: string, d: { porcentajePb: number; asignado: number }, motivo: string, exc?: SolicitudExcepcion): EvaluacionCambio {
    return conMotivo(validarModificacion(this.actual(), codigo, d, exc), motivo);
  }

  evaluarReasignar(origen: string, destino: string, pb: number, motivo: string): Evaluacion {
    return conMotivo(validarReasignacion(this.actual(), origen, destino, pb), motivo);
  }

  evaluarQuitar(codigo: string, motivo: string): Evaluacion {
    return conMotivo(validarQuitar(this.actual(), codigo), motivo);
  }

  evaluarNuevoCompromiso(d: { aportante: string; monto: number }, motivo: string): Evaluacion {
    return conMotivo(validarNuevoCompromiso(d), motivo);
  }

  evaluarVerificar(id: string, motivo: string): Evaluacion {
    return conMotivo(validarVerificacion(this.actual(), id), motivo);
  }

  evaluarAnular(id: string, motivo: string): Evaluacion {
    return conMotivo(validarAnulacion(this.actual(), id), motivo);
  }

  // ---------- Cambios ----------

  asociar(d: LineaRubro, motivo: string, exc?: SolicitudExcepcion): Promise<void> {
    const c = this.actual();
    return this.cambiar(this.evaluarAsociar(d, motivo, exc), aplicarAsociacion(c, d), {
      tipo: 'RUBRO_ASOCIADO',
      descripcion: `Asoció ${d.codigo} con ${pct(d.porcentajePb)} y ${cop(d.asignado)} asignados.`,
      motivo,
      datos: { linea: d },
    }, exc);
  }

  modificar(codigo: string, d: { porcentajePb: number; asignado: number }, motivo: string, exc?: SolicitudExcepcion): Promise<void> {
    const c = this.actual();
    const antes = c.lineas.find((l) => l.codigo === codigo);
    const bolsa = bolsaTotal(c.compromisos);
    return this.cambiar(this.evaluarModificar(codigo, d, motivo, exc), aplicarModificacion(c, codigo, d), {
      tipo: 'RUBRO_MODIFICADO',
      descripcion:
        `Modificó ${codigo}: ${pct(antes?.porcentajePb ?? 0)} → ${pct(d.porcentajePb)}, ` +
        `asignado ${cop(antes?.asignado ?? 0)} → ${cop(d.asignado)}.`,
      motivo,
      datos: {
        codigo,
        antes: antes && { ...antes, tope: tope(bolsa, antes.porcentajePb) },
        despues: { codigo, ...d, tope: tope(bolsa, d.porcentajePb) },
      },
    }, exc);
  }

  reasignar(origen: string, destino: string, pb: number, motivo: string): Promise<void> {
    const nombre = (x: string) => (x === RESERVA ? 'la reserva' : x);
    return this.cambiar(this.evaluarReasignar(origen, destino, pb, motivo), aplicarReasignacion(this.actual(), origen, destino, pb), {
      tipo: 'RUBRO_REASIGNACION',
      descripcion: `Movió ${pct(pb)} de ${nombre(origen)} a ${nombre(destino)}.`,
      motivo,
      datos: { origen, destino, pb },
    });
  }

  quitar(codigo: string, motivo: string): Promise<void> {
    const l = this.actual().lineas.find((x) => x.codigo === codigo);
    return this.cambiar(this.evaluarQuitar(codigo, motivo), aplicarQuitar(this.actual(), codigo), {
      tipo: 'RUBRO_DESASOCIADO',
      descripcion: `Quitó ${codigo} de la emergencia; su ${pct(l?.porcentajePb ?? 0)} pasó a la reserva.`,
      motivo,
      datos: { linea: l },
    });
  }

  registrarCompromiso(d: { aportante: string; monto: number }, motivo: string): Promise<void> {
    const c = this.actual();
    const firma = this.auth.firma();
    const nuevo: Compromiso = {
      id: `COMP-${String(c.compromisos.length + 1).padStart(3, '0')}`,
      aportante: d.aportante.trim(),
      monto: d.monto,
      estado: 'PRESENTADO',
      registradoPor: firma.usuario,
      registradoEn: new Date().toISOString(),
    };
    return this.cambiar(this.evaluarNuevoCompromiso(d, motivo), aplicarCompromiso(c, nuevo), {
      tipo: 'COMPROMISO_REGISTRADO',
      descripcion: `Registró el compromiso ${nuevo.id} de "${nuevo.aportante}" por ${cop(nuevo.monto)} (PRESENTADO, no suma).`,
      motivo,
      datos: { compromiso: nuevo },
    });
  }

  verificar(id: string, motivo: string): Promise<void> {
    const c = this.actual();
    const x = c.compromisos.find((k) => k.id === id);
    const firma = this.auth.firma();
    const nueva = aplicarCambioCompromiso(c, id, { estado: 'VERIFICADO', verificadoPor: firma.usuario, verificadoEn: new Date().toISOString() });
    return this.cambiar(this.evaluarVerificar(id, motivo), nueva, {
      tipo: 'COMPROMISO_VERIFICADO',
      descripcion: `Verificó ${id} por ${cop(x?.monto ?? 0)}. Bolsa Total ${cop(bolsaTotal(c.compromisos))} → ${cop(bolsaTotal(nueva.compromisos))}.`,
      motivo,
      datos: { compromisoId: id, bolsaAntes: bolsaTotal(c.compromisos), bolsaDespues: bolsaTotal(nueva.compromisos) },
    });
  }

  anular(id: string, motivo: string): Promise<void> {
    const c = this.actual();
    const firma = this.auth.firma();
    const nueva = aplicarCambioCompromiso(c, id, {
      estado: 'ANULADO',
      anuladoPor: firma.usuario,
      anuladoEn: new Date().toISOString(),
      motivoAnulacion: motivo.trim(),
    });
    const bolsaDespues = bolsaTotal(nueva.compromisos);
    const sobreTope = rubrosQuePasanASobreTope(c, bolsaDespues).map((l) => ({ codigo: l.codigo, asignado: l.asignado, tope: l.tope }));
    return this.cambiar(this.evaluarAnular(id, motivo), nueva, {
      tipo: 'COMPROMISO_ANULADO',
      descripcion:
        `Anuló ${id}. Bolsa Total ${cop(bolsaTotal(c.compromisos))} → ${cop(bolsaDespues)}.` +
        (sobreTope.length ? ` Pasan a SOBRE TOPE: ${sobreTope.map((s) => s.codigo).join(', ')}.` : ''),
      motivo,
      datos: { compromisoId: id, bolsaAntes: bolsaTotal(c.compromisos), bolsaDespues, rubrosQuePasanASobreTope: sobreTope },
    });
  }

  // ---------- Datos iniciales y migración ----------

  sembrarDemo(emergenciaId: string): void {
    this.guardar({ ...this._configs(), [emergenciaId]: configDemo(emergenciaId) });
  }

  /** Pasa la configuración global anterior a la emergencia indicada. No toca la clave v1. */
  migrarDesdeV1(v1: EstadoRubrosV1, emergenciaId: string): { config: ConfigPresupuestal; rubrosCatalogo: RubroCatalogo[] } {
    const ahora = new Date().toISOString();
    const lineas = v1.rubros.map((r) => ({ codigo: r.id, porcentajePb: r.porcentajePb, asignado: r.asignado }));
    const suma = sumaPb(lineas);
    const config: ConfigPresupuestal = {
      emergenciaId,
      compromisos: [
        {
          id: 'COMP-001',
          aportante: 'Bolsa Total del modelo anterior (migrada)',
          monto: v1.bolsaTotal,
          estado: 'VERIFICADO',
          registradoPor: 'Migración',
          registradoEn: new Date().toISOString(),
          verificadoPor: 'Migración',
          verificadoEn: new Date().toISOString(),
        },
      ],
      lineas,
      // El modelo anterior no permitía pasar de 100 %; si llegara así, queda como excepción visible.
      excepcion: suma > MAX_PB
        ? { justificacion: 'Heredada del modelo anterior.', confirmadaPor: 'Migración', confirmadaEn: ahora, sumaPb: suma }
        : null,
    };
    const rubrosCatalogo: RubroCatalogo[] = v1.rubros.map((r) => ({
      codigo: r.id,
      nombre: r.nombre,
      descripcion: r.descripcion,
      estado: 'ACTIVO',
      creadoPor: 'Migración',
      creadoEn: new Date().toISOString(),
    }));
    this.guardar({ ...this._configs(), [emergenciaId]: config });
    return { config, rubrosCatalogo };
  }

  reemplazarTodo(configs: Record<string, ConfigPresupuestal>): void {
    this.guardar(configs);
  }

  // ---------- Interno ----------

  private actual(): ConfigPresupuestal {
    const c = this.config();
    if (!c) throw new ErrorDeValidacion(['Selecciona una emergencia.']);
    return c;
  }

  private async cambiar(evaluacion: Evaluacion, nueva: ConfigPresupuestal, evento: Evento, exc?: SolicitudExcepcion): Promise<void> {
    if (!this.puedeEditar()) throw new ErrorDeValidacion(['Solo el Coordinador puede cambiar rubros y topes.']);
    if (evaluacion.errores.length) throw new ErrorDeValidacion(evaluacion.errores);

    const anterior = this.actual();
    const emergenciaId = anterior.emergenciaId;
    const firma = this.auth.firma();
    const ahora = new Date().toISOString();
    const sumaAntes = sumaPb(anterior.lineas);
    const sumaDespues = sumaPb(nueva.lineas);

    // Primero la bitácora: si no se puede registrar, el cambio no se aplica.
    await this.bitacora.anexar({
      ...firma,
      tipo: evento.tipo,
      descripcion: evento.descripcion,
      motivo: evento.motivo.trim(),
      datos: { emergenciaId, ...evento.datos, advertencias: evaluacion.advertencias },
    });

    let excepcion = anterior.excepcion;
    const usaExcepcion = (evaluacion as EvaluacionCambio).requiereExcepcion && exc?.usar;
    if (usaExcepcion) {
      excepcion = { justificacion: exc!.justificacion.trim(), confirmadaPor: firma.usuario, confirmadaEn: ahora, sumaPb: sumaDespues };
      await this.bitacora.anexar({
        ...firma,
        tipo: 'EXCEPCION_100_REGISTRADA',
        descripcion: `Autorizó superar el 100 %: la suma de porcentajes pasa de ${pct(sumaAntes)} a ${pct(sumaDespues)}.`,
        motivo: exc!.justificacion.trim(),
        datos: { emergenciaId, sumaAntesPb: sumaAntes, sumaDespuesPb: sumaDespues, confirmada: true },
      });
    } else if (anterior.excepcion && sumaDespues <= MAX_PB) {
      excepcion = null;
      await this.bitacora.anexar({
        ...firma,
        tipo: 'EXCEPCION_100_CERRADA',
        descripcion: `La suma de porcentajes volvió a ${pct(sumaDespues)}; la excepción al 100 % deja de aplicar.`,
        motivo: evento.motivo.trim(),
        datos: { emergenciaId, excepcionAnterior: anterior.excepcion, sumaDespuesPb: sumaDespues },
      });
    } else if (excepcion) {
      excepcion = { ...excepcion, sumaPb: sumaDespues };
    }

    this.guardar({ ...this._configs(), [emergenciaId]: { ...nueva, excepcion } });
  }

  private guardar(configs: Record<string, ConfigPresupuestal>): void {
    this._configs.set(configs);
    guardarJson(STORAGE_PRESUPUESTO, configs);
  }
}

function conMotivo<T extends Evaluacion>(e: T, motivo: string): T {
  return { ...e, errores: [...e.errores, ...validarMotivo(motivo)] };
}
