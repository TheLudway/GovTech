import { Injectable, computed, inject, signal } from '@angular/core';
import { AuthService } from '../auth/auth.service';
import { BitacoraService } from '../bitacora/bitacora.service';
import { ErrorDeValidacion, guardarJson, leerJson } from '../comun';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { RubrosStore } from '../rubros/rubros.store';
import { Evaluacion, EntradaRegistro, Prefactura, evaluarRegistro, normalizarNit, siguienteId, tieneCufe } from './prefactura.domain';
import { RespuestaProcesamiento } from './factura-api.service';

export const STORAGE_PREFACTURAS = 'govtech_prefacturas_v1';

/** Prefacturas cargadas, guardadas en el navegador. En producción deben ir al backend. */
@Injectable({ providedIn: 'root' })
export class PrefacturaStore {
  private readonly auth = inject(AuthService);
  private readonly bitacora = inject(BitacoraService);
  private readonly emergencias = inject(EmergenciasStore);
  private readonly rubros = inject(RubrosStore);

  private readonly _todas = signal<Prefactura[]>(leerJson(STORAGE_PREFACTURAS, []));

  /** El Proveedor carga la suya; el Coordinador puede cargarla en su nombre. */
  readonly puedeCargar = computed(() => {
    const perfil = this.auth.usuario()?.perfil;
    return perfil === 'proveedor' || perfil === 'coordinador';
  });

  /** ADR 0005: el Proveedor ve solo las propias; los demás perfiles ven todas. */
  readonly visibles = computed(() => {
    const u = this.auth.usuario();
    const todas = this._todas();
    return u?.perfil === 'proveedor' ? todas.filter((p) => p.cargadaPorCorreo === u.correo) : todas;
  });

  /** Prefacturas de la emergencia seleccionada que puede ver el usuario. */
  readonly deLaEmergencia = computed(() => {
    const id = this.emergencias.seleccionada()?.id;
    return this.visibles().filter((p) => p.emergenciaId === id);
  });

  /** Rubros asociados a la emergencia seleccionada, con su cupo. */
  readonly rubrosDisponibles = computed(() => this.rubros.rubros().map((r) => ({ codigo: r.codigo, nombre: r.nombre, cupo: r.cupo })));

  evaluar(e: Omit<EntradaRegistro, 'emergenciaId'>): Evaluacion {
    return evaluarRegistro({ ...e, emergenciaId: this.emergencias.seleccionada()?.id ?? '' }, this._todas(), this.rubrosDisponibles());
  }

  async registrar(e: Omit<EntradaRegistro, 'emergenciaId'>, respuesta: RespuestaProcesamiento): Promise<Prefactura> {
    if (!this.puedeCargar()) throw new ErrorDeValidacion(['Solo el Proveedor o el Coordinador pueden cargar prefacturas.']);
    const emergencia = this.emergencias.seleccionada();
    const evaluacion = this.evaluar(e);
    if (evaluacion.errores.length || !emergencia) throw new ErrorDeValidacion(evaluacion.errores.length ? evaluacion.errores : ['Selecciona la emergencia en Rubros y topes.']);

    const u = this.auth.usuario()!;
    const firma = this.auth.firma();
    const ahora = new Date().toISOString();
    const prefactura: Prefactura = {
      id: siguienteId(this._todas()),
      emergenciaId: emergencia.id,
      rubroCodigo: e.rubroCodigo,
      archivo: e.archivo,
      datos: e.datos,
      resultado: e.resultado,
      procesamiento: {
        segundos: respuesta.tiempo_procesamiento_segundos ?? null,
        metodo: respuesta.metodo_procesamiento ?? null,
        fuentesAdicionales: respuesta.fuentes_adicionales ?? [],
      },
      estado: 'PREFACTURA',
      tieneCufe: tieneCufe(e.datos.cufe),
      cargadaPor: u.nombre,
      cargadaPorCorreo: u.correo,
      cargadaEn: ahora,
    };

    // Primero la bitácora: si no se puede registrar, la prefactura no se guarda.
    await this.bitacora.anexar({
      fecha: ahora,
      ...firma,
      tipo: 'PREFACTURA_CARGADA',
      descripcion:
        `Cargó la prefactura ${prefactura.id} (${e.datos.numero_factura}) del NIT ${normalizarNit(e.datos.nit_emisor)} por ` +
        `${e.datos.monto_total.toLocaleString('es-CO')} COP. Decisión del servicio: ${e.resultado.decision_definitiva}.`,
      motivo: 'Carga de prefactura por el proveedor. El proveedor confirmó que los datos leídos coinciden con su factura.',
      datos: {
        emergenciaId: emergencia.id,
        prefacturaId: prefactura.id,
        rubroCodigo: e.rubroCodigo,
        archivo: e.archivo,
        nitEmisor: e.datos.nit_emisor,
        numeroFactura: e.datos.numero_factura,
        montoTotal: e.datos.monto_total,
        tieneCufe: prefactura.tieneCufe,
        decision: e.resultado.decision_definitiva,
        montoAprobado: e.resultado.monto_aprobado_cop,
        sobrecostoPct: e.resultado.sobrecosto_pct,
        advertencias: evaluacion.advertencias,
      },
    });
    this.guardar([...this._todas(), prefactura]);
    return prefactura;
  }

  /** Solo para reiniciar los datos de demostración. */
  reiniciar(): void {
    this.guardar([]);
  }

  private guardar(lista: Prefactura[]): void {
    this._todas.set(lista);
    guardarJson(STORAGE_PREFACTURAS, lista);
  }
}
