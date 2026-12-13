import { DatePipe, DecimalPipe, NgTemplateOutlet, PercentPipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ErrorDeValidacion } from '../comun';
import { DatosIniciales } from '../datos-iniciales';
import { BuscadorEmergencias } from '../emergencias/buscador-emergencias';
import { Emergencia } from '../emergencias/emergencias.domain';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { CatalogoCard } from './catalogo-card';
import { CompromisosCard } from './compromisos-card';
import { Evaluacion, EvaluacionCambio, MAX_PB, RESERVA, SolicitudExcepcion, aPuntosBasicos, tope } from './rubros.domain';
import { RubrosStore } from './rubros.store';

type Accion =
  | { tipo: 'asociar'; codigo?: string }
  | { tipo: 'modificar'; codigo: string }
  | { tipo: 'reasignar'; origen?: string }
  | { tipo: 'quitar'; codigo: string }
  | { tipo: 'reiniciar' };

export const COLORES = ['#0f766e', '#0891b2', '#7c3aed', '#d97706', '#db2777', '#4f46e5', '#65a30d', '#ea580c'];

@Component({
  selector: 'app-rubros',
  imports: [ReactiveFormsModule, DecimalPipe, PercentPipe, DatePipe, NgTemplateOutlet, RouterLink, CompromisosCard, CatalogoCard, BuscadorEmergencias],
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
  protected readonly aviso = signal<string | null>(null);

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
        return { errores: [], advertencias: ['Se borran emergencias, catálogo, configuraciones y bitácora, y se vuelve a los datos de demostración.'] };
    }
  });

  /** Tope que tendría el rubro con el porcentaje escrito. */
  protected readonly topePrevisto = computed(() => {
    const bolsa = this.store.resumen()?.bolsaTotal ?? 0;
    const p = Math.min(MAX_PB, Math.max(0, pb(this.vLinea().porcentaje)));
    return tope(bolsa, Number.isInteger(p) ? p : 0);
  });

  protected readonly ultimosCambios = computed(() => [...this.store.entradasEmergencia()].reverse().slice(0, 6));

  constructor() {
    void this.datosIniciales.cargar();
  }

  /** Al vincular (o elegir) un registro desde el buscador, queda listo para configurar sus rubros. */
  protected alSeleccionarDesdeBuscador(e: Emergencia): void {
    this.accion.set(null);
    this.aviso.set(`Trabajando sobre "${e.nombre}". Configura sus compromisos, rubros y topes.`);
  }

  protected cambiarEmergencia(id: string): void {
    this.emergencias.seleccionar(id);
    this.aviso.set(null);
    this.accion.set(null);
  }

  protected abrir(a: Accion): void {
    this.errorGuardar.set(null);
    this.aviso.set(null);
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
          this.aviso.set(`${v.codigo} asociado a la emergencia.`);
          break;
        }
        case 'modificar': {
          const v = this.formLinea.getRawValue();
          await this.store.modificar(a.codigo, { porcentajePb: pb(v.porcentaje), asignado: monto(v.asignado) }, v.motivo, this.excepcion());
          this.aviso.set(`${a.codigo} actualizado.`);
          break;
        }
        case 'reasignar': {
          const v = this.formReasignar.getRawValue();
          await this.store.reasignar(v.origen, v.destino, pb(v.puntos), v.motivo);
          this.aviso.set('Reasignación aplicada.');
          break;
        }
        case 'quitar':
          await this.store.quitar(a.codigo, this.formQuitar.getRawValue().motivo);
          this.aviso.set(`${a.codigo} quitado de la emergencia.`);
          break;
        case 'reiniciar':
          await this.datosIniciales.reiniciar();
          this.aviso.set('Datos de demostración restablecidos.');
          break;
      }
      this.accion.set(null);
    } catch (e) {
      this.errorGuardar.set(e instanceof ErrorDeValidacion ? e.message : 'No se pudo guardar el cambio. Intenta de nuevo.');
    } finally {
      this.guardando.set(false);
    }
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
