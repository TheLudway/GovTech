import { DatePipe, DecimalPipe, NgTemplateOutlet, PercentPipe } from '@angular/common';
import { Component, ElementRef, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { EntradaBitacora } from '../bitacora/bitacora';
import { BitacoraService } from '../bitacora/bitacora.service';
import { ErrorDeValidacion } from '../comun';
import { CopCortoPipe, copCompleto } from '../cop-corto.pipe';
import { DatosIniciales } from '../datos-iniciales';
import { BuscadorEmergencias } from '../emergencias/buscador-emergencias';
import { Emergencia } from '../emergencias/emergencias.domain';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { CambioCompromiso, CompromisosCard } from './compromisos-card';
import { Evaluacion, EvaluacionCambio, MAX_PB, RESERVA, SolicitudExcepcion, aPuntosBasicos, pct, tope } from './rubros.domain';
import { RubrosStore } from './rubros.store';

type Accion =
  | { tipo: 'asociar'; codigo?: string }
  | { tipo: 'modificar'; codigo: string }
  | { tipo: 'reasignar'; origen?: string }
  | { tipo: 'quitar'; codigo: string }
  | { tipo: 'reiniciar' };

export type Paso = 1 | 2 | 3 | 4;

/** Resultado de la última acción y qué conviene hacer después. */
export interface Aviso {
  texto: string;
  siguiente?: { etiqueta: string; paso: Paso };
  asociarOtro?: boolean;
}

export const PASOS: { n: Paso; titulo: string; detalle: string; icono: string }[] = [
  { n: 1, titulo: 'Registro', detalle: 'Elige el registro de la API', icono: 'bi-search' },
  { n: 2, titulo: 'Fondos', detalle: 'Registra y verifica compromisos', icono: 'bi-bank' },
  { n: 3, titulo: 'Rubros', detalle: 'Reparte la bolsa en rubros', icono: 'bi-pie-chart' },
  { n: 4, titulo: 'Revisión', detalle: 'Revisa topes y alertas', icono: 'bi-clipboard-check' },
];

export const COLORES = ['#0f766e', '#0891b2', '#7c3aed', '#d97706', '#db2777', '#4f46e5', '#65a30d', '#ea580c'];

@Component({
  selector: 'app-rubros',
  imports: [ReactiveFormsModule, DecimalPipe, PercentPipe, DatePipe, NgTemplateOutlet, RouterLink, CompromisosCard, BuscadorEmergencias, CopCortoPipe],
  templateUrl: './rubros.page.html',
})
export class RubrosPage {
  protected readonly store = inject(RubrosStore);
  protected readonly emergencias = inject(EmergenciasStore);
  private readonly datosIniciales = inject(DatosIniciales);
  private readonly fb = inject(FormBuilder).nonNullable;

  protected readonly RESERVA = RESERVA;
  protected readonly accion = signal<Accion | null>(null);
  protected readonly guardando = signal(false);
  protected readonly errorGuardar = signal<string | null>(null);
  protected readonly aviso = signal<Aviso | null>(null);
  /** El buscador se abre solo si todavía no hay registros. */
  protected readonly mostrarBuscador = signal(false);

  // ---------- Asistente paso a paso ----------
  protected readonly PASOS = PASOS;
  protected readonly paso = signal<Paso>(1);
  /** Rubro o compromiso que se acaba de cambiar, para resaltarlo. */
  protected readonly resaltado = signal<string | null>(null);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  protected readonly completos = computed<Record<Paso, boolean>>(() => {
    const uno = !!this.store.emergencia();
    const dos = (this.store.resumen()?.bolsaTotal ?? 0) > 0;
    const tres = this.store.rubros().length > 0;
    return { 1: uno, 2: dos, 3: tres, 4: uno && dos && tres };
  });

  /** Primer paso que falta completar. */
  protected readonly pasoSugerido = computed<Paso>(() => {
    const c = this.completos();
    return !c[1] ? 1 : !c[2] ? 2 : !c[3] ? 3 : 4;
  });

  /** Qué hacer ahora en el paso actual, en una frase. */
  protected readonly guia = computed<string>(() => {
    const r = this.store.resumen();
    const editar = this.store.puedeEditar();
    switch (this.paso()) {
      case 1:
        return this.store.emergencia()
          ? 'Confirma que este es el registro que quieres configurar y continúa. Si no, busca otro.'
          : 'Busca en la API por descripción y fechas, y vincula el registro que vas a configurar.';
      case 2:
        if (!editar) return 'Estos son los compromisos que forman la bolsa.';
        if (!r?.bolsaTotal) {
          return this.store.compromisos().some((c) => c.estado === 'PRESENTADO')
            ? 'Verifica un compromiso PRESENTADO para que sume a la bolsa.'
            : 'Registra un compromiso de financiación y luego verifícalo: solo los verificados suman a la bolsa.';
        }
        return 'La bolsa ya tiene fondos. Puedes registrar más compromisos o continuar al reparto por rubros.';
      case 3:
        if (!editar) return 'Así se reparte la bolsa entre los rubros.';
        if (!this.store.rubros().length) return 'Asocia un rubro del catálogo y dale un porcentaje de la bolsa.';
        if ((r?.reservaPb ?? 0) > 0 && this.store.disponibles().length) {
          return `Queda ${pct(r!.reservaPb)} de la bolsa sin repartir. Asocia otro rubro o continúa a la revisión.`;
        }
        return 'El reparto está listo. Continúa a la revisión.';
      case 4:
        if (r?.rubrosSobreTope) return 'Hay rubros sobre el tope: reduce lo asignado o sube su porcentaje en el paso 3.';
        return 'Revisa el resumen. Todo cambio queda en la bitácora.';
    }
  });

  protected readonly formLinea = this.fb.group({
    codigo: '',
    porcentaje: 0,
    asignado: 0,
    motivo: '',
    excUsar: false,
    excJustificacion: '',
    excConfirmada: false,
  });
  protected readonly formReasignar = this.fb.group({ origen: '', destino: '', puntos: 0, motivo: '' });
  protected readonly formQuitar = this.fb.group({ motivo: '' });

  private readonly vLinea = toSignal(this.formLinea.valueChanges, { initialValue: this.formLinea.getRawValue() });
  private readonly vReasignar = toSignal(this.formReasignar.valueChanges, { initialValue: this.formReasignar.getRawValue() });
  private readonly vQuitar = toSignal(this.formQuitar.valueChanges, { initialValue: this.formQuitar.getRawValue() });

  protected readonly filas = computed(() =>
    this.store.rubros().map((r, i) => ({
      ...r,
      color: COLORES[i % COLORES.length],
      nivel: r.estado === 'SOBRE_TOPE' ? 'sobre' : r.cercaDelTope ? 'cerca' : 'ok',
    })),
  );

  /** Si la suma pasa de 100 % (con excepción), la barra se escala a la suma. */
  protected readonly segmentos = computed(() => {
    const filas = this.filas();
    const r = this.store.resumen();
    if (!r) return [];
    const base = Math.max(MAX_PB, r.distribuidoPb);
    return [
      ...filas.map((f) => ({ id: f.codigo, nombre: f.nombre, pb: f.porcentajePb, color: f.color })),
      ...(r.reservaPb > 0 ? [{ id: RESERVA, nombre: 'Reserva sin distribuir', pb: r.reservaPb, color: '' }] : []),
    ]
      .filter((s) => s.pb > 0)
      .map((s) => ({ ...s, ancho: `${(s.pb / base) * 100}%` }));
  });

  protected readonly rubroAccion = computed(() => {
    const a = this.accion();
    return a && 'codigo' in a && a.codigo ? (this.store.rubros().find((r) => r.codigo === a.codigo) ?? null) : null;
  });

  protected readonly evaluacion = computed<(Evaluacion & Partial<EvaluacionCambio>) | null>(() => {
    const a = this.accion();
    if (!a) return null;
    switch (a.tipo) {
      case 'asociar': {
        const v = this.vLinea();
        return this.store.evaluarAsociar(
          { codigo: v.codigo ?? '', porcentajePb: pb(v.porcentaje), asignado: monto(v.asignado) },
          v.motivo ?? '',
          this.excepcion(),
        );
      }
      case 'modificar': {
        const v = this.vLinea();
        return this.store.evaluarModificar(a.codigo, { porcentajePb: pb(v.porcentaje), asignado: monto(v.asignado) }, v.motivo ?? '', this.excepcion());
      }
      case 'reasignar': {
        const v = this.vReasignar();
        return this.store.evaluarReasignar(v.origen ?? '', v.destino ?? '', pb(v.puntos), v.motivo ?? '');
      }
      case 'quitar':
        return this.store.evaluarQuitar(a.codigo, this.vQuitar().motivo ?? '');
      case 'reiniciar':
        return { errores: [], advertencias: ['Se borran emergencias, catálogo, configuraciones y prefacturas de este navegador. La Bitácora no se borra: queda registrado el reinicio.'] };
    }
  });

  /** Tope que tendría el rubro con el porcentaje escrito. */
  protected readonly topePrevisto = computed(() => {
    const bolsa = this.store.resumen()?.bolsaTotal ?? 0;
    const p = Math.min(MAX_PB, Math.max(0, pb(this.vLinea().porcentaje)));
    return tope(bolsa, Number.isInteger(p) ? p : 0);
  });

  // Últimos cambios: se leen de la Bitácora del servidor, filtrados por la emergencia.
  private readonly bitacora = inject(BitacoraService);
  protected readonly ultimosCambios = signal<EntradaBitacora[]>([]);
  protected readonly errorHistorial = signal<string | null>(null);
  private consultaHistorial = 0;

  constructor() {
    void this.datosIniciales.cargar().then(() => {
      if (!this.emergencias.emergencias().length) this.mostrarBuscador.set(true);
      this.paso.set(this.pasoSugerido());
      this.refrescarHistorialSiVisible();
    });
  }

  protected irA(p: Paso): void {
    if (p !== this.paso()) {
      this.aviso.set(null);
      this.resaltado.set(null);
    }
    this.paso.set(p);
    this.refrescarHistorialSiVisible();
    this.desplazar('.asistente');
  }

  /** El historial solo se muestra en la revisión: se pide al servidor al llegar ahí. */
  private refrescarHistorialSiVisible(): void {
    const id = this.store.emergencia()?.id;
    if (this.paso() !== 4 || !id) return;
    const consulta = ++this.consultaHistorial; // descarta respuestas de una emergencia anterior
    this.errorHistorial.set(null);
    this.bitacora.consultar({ emergenciaId: id, limit: 6, orden: 'desc' }).then(
      (p) => {
        if (consulta === this.consultaHistorial) this.ultimosCambios.set(p.entradas);
      },
      (e: Error) => {
        if (consulta !== this.consultaHistorial) return;
        this.ultimosCambios.set([]);
        this.errorHistorial.set(e.message);
      },
    );
  }

  protected siguiente(): void {
    if (this.paso() < 4) this.irA((this.paso() + 1) as Paso);
  }

  protected anterior(): void {
    if (this.paso() > 1) this.irA((this.paso() - 1) as Paso);
  }

  /** Tras una acción de la tarjeta de compromisos, indica el siguiente paso. */
  protected alCambiarCompromiso(c: CambioCompromiso): void {
    const r = this.store.resumen();
    this.resaltado.set(c.id);
    if (c.tipo === 'registrado') {
      this.aviso.set({ texto: `Compromiso ${c.id} registrado como PRESENTADO. Todavía no suma: verifícalo en la tabla de abajo.` });
    } else if (c.tipo === 'verificado') {
      this.aviso.set({
        texto: `${c.id} verificado. La bolsa ahora es ${copCompleto(r?.bolsaTotal ?? 0)}.`,
        siguiente: { etiqueta: 'Continuar a repartir en rubros', paso: 3 },
      });
    } else {
      const sobre = r?.rubrosSobreTope ?? 0;
      this.aviso.set({
        texto:
          `${c.id} anulado. La bolsa bajó a ${copCompleto(r?.bolsaTotal ?? 0)}.` +
          (sobre ? ` ${sobre} rubro(s) quedaron sobre el tope.` : ''),
        siguiente: sobre ? { etiqueta: 'Revisar rubros sobre el tope', paso: 3 } : undefined,
      });
    }
    this.desplazar(`[data-compromiso="${c.id}"]`);
  }

  /** Lleva la vista a un elemento tras el siguiente render. */
  private desplazar(selector: string): void {
    setTimeout(() => this.host.nativeElement.querySelector(selector)?.scrollIntoView?.({ behavior: 'smooth', block: 'center' }));
  }

  protected completo(n: number): string {
    return copCompleto(n);
  }

  /** Al vincular (o elegir) un registro desde el buscador, queda listo para configurar sus rubros. */
  protected alSeleccionarDesdeBuscador(e: Emergencia): void {
    this.accion.set(null);
    this.mostrarBuscador.set(false);
    this.paso.set(this.completos()[2] ? 3 : 2);
    this.aviso.set({ texto: `Trabajando sobre "${e.nombre}". ` + (this.completos()[2] ? 'Ya tiene fondos: reparte la bolsa en rubros.' : 'Ahora registra de dónde sale el dinero.') });
    this.desplazar('.asistente');
  }

  protected cambiarEmergencia(id: string): void {
    this.emergencias.seleccionar(id);
    this.aviso.set(null);
    this.resaltado.set(null);
    this.accion.set(null);
    this.refrescarHistorialSiVisible();
  }

  protected abrir(a: Accion): void {
    this.errorGuardar.set(null);
    switch (a.tipo) {
      case 'asociar':
        this.formLinea.reset({
          codigo: a.codigo ?? this.rubroSugeridoDisponible() ?? this.store.disponibles()[0]?.codigo ?? '',
          porcentaje: Math.max(0, this.store.resumen()?.reservaPb ?? 0) / 100,
          asignado: 0,
          motivo: '',
          excUsar: false,
          excJustificacion: '',
          excConfirmada: false,
        });
        break;
      case 'modificar': {
        const l = this.store.config()?.lineas.find((x) => x.codigo === a.codigo);
        this.formLinea.reset({
          codigo: a.codigo,
          porcentaje: (l?.porcentajePb ?? 0) / 100,
          asignado: l?.asignado ?? 0,
          motivo: '',
          excUsar: false,
          excJustificacion: '',
          excConfirmada: false,
        });
        break;
      }
      case 'reasignar':
        this.formReasignar.reset({ origen: a.origen ?? RESERVA, destino: '', puntos: 0, motivo: '' });
        break;
      case 'quitar':
        this.formQuitar.reset({ motivo: '' });
        break;
    }
    this.accion.set(a);
  }

  protected cerrar(): void {
    if (!this.guardando()) this.accion.set(null);
  }

  protected async confirmar(): Promise<void> {
    const a = this.accion();
    if (!a || this.evaluacion()?.errores.length) return;
    this.guardando.set(true);
    this.errorGuardar.set(null);
    try {
      switch (a.tipo) {
        case 'asociar': {
          const v = this.formLinea.getRawValue();
          await this.store.asociar({ codigo: v.codigo, porcentajePb: pb(v.porcentaje), asignado: monto(v.asignado) }, v.motivo, this.excepcion());
          this.despuesDeCambiarRubro(v.codigo, 'quedó asociado');
          break;
        }
        case 'modificar': {
          const v = this.formLinea.getRawValue();
          await this.store.modificar(a.codigo, { porcentajePb: pb(v.porcentaje), asignado: monto(v.asignado) }, v.motivo, this.excepcion());
          this.despuesDeCambiarRubro(a.codigo, 'quedó actualizado');
          break;
        }
        case 'reasignar': {
          const v = this.formReasignar.getRawValue();
          await this.store.reasignar(v.origen, v.destino, pb(v.puntos), v.motivo);
          this.despuesDeCambiarRubro(v.destino === RESERVA ? v.origen : v.destino, `recibió ${pct(pb(v.puntos))}`);
          break;
        }
        case 'quitar':
          await this.store.quitar(a.codigo, this.formQuitar.getRawValue().motivo);
          this.resaltado.set(null);
          this.aviso.set({
            texto: `${a.codigo} se quitó de este registro; su porcentaje volvió a la reserva.`,
            asociarOtro: this.store.disponibles().length > 0,
          });
          break;
        case 'reiniciar':
          await this.datosIniciales.reiniciar();
          this.paso.set(this.pasoSugerido());
          this.aviso.set({ texto: 'Datos de demostración restablecidos. La Bitácora conserva todo el historial.' });
          break;
      }
      this.accion.set(null);
      this.refrescarHistorialSiVisible();
    } catch (e) {
      this.errorGuardar.set(e instanceof ErrorDeValidacion ? e.message : 'No se pudo guardar el cambio. Intenta de nuevo.');
    } finally {
      this.guardando.set(false);
    }
  }

  /** Muestra el resultado en el paso 3, resalta el rubro y sugiere qué hacer después. */
  private despuesDeCambiarRubro(codigo: string, accion: string): void {
    const r = this.store.rubros().find((x) => x.codigo === codigo);
    const res = this.store.resumen();
    const partes = [
      r
        ? `${r.nombre} ${accion}: ${pct(r.porcentajePb)} de la bolsa, tope ${copCompleto(r.tope)}, disponible ${copCompleto(r.cupo)}.`
        : `${codigo} ${accion}.`,
      (res?.reservaPb ?? 0) > 0 ? `Queda ${pct(res!.reservaPb)} sin repartir.` : 'Ya se repartió toda la bolsa.',
    ];
    if (r?.estado === 'SOBRE_TOPE') partes.push('Sigue sobre el tope: los incrementos están bloqueados.');
    this.paso.set(3);
    this.resaltado.set(codigo);
    this.aviso.set({
      texto: partes.join(' '),
      asociarOtro: (res?.reservaPb ?? 0) > 0 && this.store.disponibles().length > 0,
      siguiente: { etiqueta: 'Ir a la revisión', paso: 4 },
    });
    this.desplazar(`[data-codigo="${codigo}"]`);
  }

  /** Rubro que sugiere la API para el registro vinculado, si está disponible en el catálogo. */
  protected rubroSugeridoDisponible(): string | undefined {
    const id = this.store.emergencia()?.registroApi?.clasificacion.rubroSugerido.id;
    return id && this.store.disponibles().some((r) => r.codigo === id) ? id : undefined;
  }

  protected usoBarra(uso: number): string {
    return `${Math.min(100, Number.isFinite(uso) ? uso * 100 : 100)}%`;
  }

  private excepcion(): SolicitudExcepcion {
    const v = this.vLinea();
    return { usar: !!v.excUsar, justificacion: v.excJustificacion ?? '', confirmada: !!v.excConfirmada };
  }
}

function pb(v: unknown): number {
  const n = aPuntosBasicos(Number(v ?? 0));
  return Number.isFinite(n) ? n : NaN;
}

function monto(v: unknown): number {
  const n = Number(v ?? 0);
  return Number.isFinite(n) ? n : NaN;
}
