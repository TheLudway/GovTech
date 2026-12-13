import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';
import { ErrorDeValidacion } from '../comun';
import { CopCortoPipe, copCompleto } from '../cop-corto.pipe';
import { DatosIniciales } from '../datos-iniciales';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { FacturaApiService, RespuestaProcesamiento } from './factura-api.service';
import { PdfLeido, leerPdf } from './pdf';
import { DECISIONES, PDF_MAX_BYTES, Prefactura } from './prefactura.domain';
import { PrefacturaStore } from './prefactura.store';

type Fase = 'elegir' | 'procesando' | 'resultado';

/** Carga de prefacturas: el proveedor sube el PDF, el servicio lo lee y valida, y el proveedor confirma. */
@Component({
  selector: 'app-facturas',
  imports: [ReactiveFormsModule, DatePipe, DecimalPipe, RouterLink, CopCortoPipe],
  templateUrl: './facturas.page.html',
})
export class FacturasPage {
  protected readonly store = inject(PrefacturaStore);
  protected readonly emergencias = inject(EmergenciasStore);
  private readonly api = inject(FacturaApiService);
  private readonly fb = inject(FormBuilder).nonNullable;
  private consulta?: Subscription;

  protected readonly DECISIONES = DECISIONES;
  protected readonly PDF_MAX_MB = PDF_MAX_BYTES / (1024 * 1024);
  protected readonly completo = copCompleto;

  protected readonly fase = signal<Fase>('elegir');
  protected readonly pdf = signal<PdfLeido | null>(null);
  protected readonly leyendo = signal(false);
  protected readonly respuesta = signal<RespuestaProcesamiento | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly guardando = signal(false);
  protected readonly guardada = signal<Prefactura | null>(null);

  protected readonly form = this.fb.group({ rubro: '', confirmada: false });
  private readonly valores = toSignal(this.form.valueChanges, { initialValue: this.form.getRawValue() });

  protected readonly rubros = this.store.rubrosDisponibles;
  protected readonly decision = computed(() => {
    const r = this.respuesta();
    return r ? DECISIONES[r.resultado_validacion.decision_definitiva] : null;
  });

  /** Reglas para guardar, calculadas en vivo con lo que el proveedor ya eligió. */
  protected readonly evaluacion = computed(() => {
    const r = this.respuesta();
    const p = this.pdf();
    const v = this.valores();
    if (!r || !p) return null;
    return this.store.evaluar({
      rubroCodigo: v.rubro ?? '',
      archivo: { nombre: p.nombre, tamanoBytes: p.tamanoBytes, sha256: p.sha256 },
      datos: r.datos_ocr,
      resultado: r.resultado_validacion,
      confirmada: !!v.confirmada,
    });
  });

  protected readonly puedeProcesar = computed(() => !!this.pdf() && !!this.valores().rubro && !this.leyendo());

  /** Qué hacer ahora, en una frase. */
  protected readonly guia = computed(() => {
    if (this.guardada()) return 'Prefactura guardada. Puedes cargar otra o revisar el listado.';
    switch (this.fase()) {
      case 'procesando':
        return 'Espera: el servicio lee el PDF y consulta RUES, DIAN y SECOP. Puede tardar unos segundos.';
      case 'resultado':
        return 'Revisa los datos que leyó el servicio. Si coinciden con tu factura, confírmalo y guarda; si no, descarta y sube un PDF más legible.';
      default:
        if (!this.pdf()) return 'Elige el PDF de tu factura (máximo 10 MB).';
        return !this.valores().rubro ? 'Elige el rubro al que corresponde y procesa la prefactura.' : 'Todo listo: procesa la prefactura.';
    }
  });

  constructor() {
    void inject(DatosIniciales).cargar();
    inject(DestroyRef).onDestroy(() => this.consulta?.unsubscribe());
  }

  protected async elegirPdf(evento: Event): Promise<void> {
    const input = evento.target as HTMLInputElement;
    const archivo = input.files?.[0];
    if (!archivo) return;
    this.error.set(null);
    this.guardada.set(null);
    this.leyendo.set(true);
    try {
      this.pdf.set(await leerPdf(archivo));
    } catch (e) {
      this.pdf.set(null);
      this.error.set(e instanceof Error ? e.message : 'No se pudo leer el PDF.');
    } finally {
      this.leyendo.set(false);
      input.value = '';
    }
  }

  protected procesar(): void {
    const p = this.pdf();
    if (!p || !this.puedeProcesar()) return;
    this.consulta?.unsubscribe();
    this.error.set(null);
    this.guardada.set(null);
    this.fase.set('procesando');
    this.consulta = this.api.procesar(p.base64).subscribe({
      next: (r) => {
        this.respuesta.set(r);
        this.form.controls.confirmada.setValue(false);
        this.fase.set('resultado');
      },
      error: (e: Error) => {
        this.error.set(e.message);
        this.fase.set('elegir');
      },
    });
  }

  protected descartar(): void {
    this.consulta?.unsubscribe();
    this.respuesta.set(null);
    this.pdf.set(null);
    this.error.set(null);
    this.form.reset({ rubro: this.form.controls.rubro.value, confirmada: false });
    this.fase.set('elegir');
  }

  protected async guardar(): Promise<void> {
    const r = this.respuesta();
    const p = this.pdf();
    if (!r || !p || this.evaluacion()?.errores.length) return;
    this.guardando.set(true);
    this.error.set(null);
    try {
      const v = this.form.getRawValue();
      const prefactura = await this.store.registrar(
        {
          rubroCodigo: v.rubro,
          archivo: { nombre: p.nombre, tamanoBytes: p.tamanoBytes, sha256: p.sha256 },
          datos: r.datos_ocr,
          resultado: r.resultado_validacion,
          confirmada: v.confirmada,
        },
        r,
      );
      this.guardada.set(prefactura);
      this.respuesta.set(null);
      this.pdf.set(null);
      this.form.reset({ rubro: v.rubro, confirmada: false });
      this.fase.set('elegir');
    } catch (e) {
      this.error.set(e instanceof ErrorDeValidacion ? e.message : 'No se pudo guardar la prefactura. Intenta de nuevo.');
    } finally {
      this.guardando.set(false);
    }
  }

  protected nombreRubro(codigo: string): string {
    return this.rubros().find((r) => r.codigo === codigo)?.nombre ?? codigo;
  }
}
