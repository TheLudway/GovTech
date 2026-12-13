import { Injectable, inject } from '@angular/core';
import { NuevaEntrada } from './bitacora/bitacora';
import { BitacoraService } from './bitacora/bitacora.service';
import { leerJson } from './comun';
import { EMERGENCIA_DEMO } from './emergencias/emergencias.domain';
import { EmergenciasStore } from './emergencias/emergencias.store';
import { PrefacturaStore } from './facturas/prefactura.store';
import { CatalogoStore } from './rubros/catalogo.store';
import { esEstadoV1 } from './rubros/rubros.domain';
import { RubrosStore, STORAGE_RUBROS_V1 } from './rubros/rubros.store';

/** Marca de que la migración desde govtech_rubros_v1 ya se ejecutó. */
export const MARCA_MIGRACION = 'govtech_migracion_rubros_v1';

/**
 * Carga los datos de demostración la primera vez y migra el modelo anterior.
 * Es idempotente: la migración se ejecuta una sola vez y nunca sobrescribe datos.
 */
@Injectable({ providedIn: 'root' })
export class DatosIniciales {
  private readonly emergencias = inject(EmergenciasStore);
  private readonly catalogo = inject(CatalogoStore);
  private readonly rubros = inject(RubrosStore);
  private readonly bitacora = inject(BitacoraService);
  private readonly prefacturas = inject(PrefacturaStore);
  private promesa?: Promise<void>;

  cargar(): Promise<void> {
    return (this.promesa ??= this.ejecutar());
  }

  /**
   * Solo para "Reiniciar datos de demostración": vuelve al estado inicial sin migrar de nuevo.
   * La Bitácora del servidor no se borra (es de solo anexado): se registra el reinicio.
   */
  async reiniciar(): Promise<void> {
    this.emergencias.reemplazarTodo([]);
    this.catalogo.reemplazarTodo([]);
    this.rubros.reemplazarTodo({});
    this.prefacturas.reiniciar();
    localStorage.setItem(MARCA_MIGRACION, JSON.stringify({ ejecutadaEn: new Date().toISOString(), origen: 'reinicio' }));
    this.promesa = undefined;
    await this.cargar();
    await this.registrarSinBloquear({
      usuario: 'Sistema',
      perfil: 'sistema',
      tipo: 'DATOS_DEMO_REINICIADOS',
      descripcion: 'Reinició los datos de demostración de este navegador (emergencias, catálogo, configuración y prefacturas).',
      motivo: 'Reinicio solicitado desde Rubros y topes.',
      datos: {},
    });
  }

  /**
   * Los datos de demostración no dependen de que la API esté disponible para que la app arranque:
   * si el evento no se puede registrar, se avisa en la consola y se sigue.
   */
  private async registrarSinBloquear(nueva: NuevaEntrada): Promise<void> {
    try {
      await this.bitacora.anexar(nueva);
    } catch (e) {
      console.warn('[datos-iniciales]', e instanceof Error ? e.message : e);
    }
  }

  private async ejecutar(): Promise<void> {
    const emergenciaSembrada = this.emergencias.sembrarSiVacio();
    const catalogoSembrado = this.catalogo.sembrarSiVacio();
    const demoId = EMERGENCIA_DEMO.id;

    if (!localStorage.getItem(MARCA_MIGRACION)) {
      const v1 = leerJson<unknown>(STORAGE_RUBROS_V1, null);
      let origen: 'v1' | 'sin-datos' | 'ya-existia' = 'sin-datos';

      if (this.rubros.tieneConfig(demoId)) {
        origen = 'ya-existia'; // nunca se sobrescribe una configuración existente
      } else if (esEstadoV1(v1)) {
        this.emergencias.asegurarDemo();
        const { config, rubrosCatalogo } = this.rubros.migrarDesdeV1(v1, demoId);
        const agregados = this.catalogo.agregarFaltantes(rubrosCatalogo);
        origen = 'v1';
        await this.registrarSinBloquear({
          usuario: 'Sistema',
          perfil: 'sistema',
          tipo: 'MIGRACION_RUBROS_V1',
          descripcion:
            `Migró ${config.lineas.length} rubros y la Bolsa Total del modelo anterior a la emergencia ${demoId}. ` +
            `La clave ${STORAGE_RUBROS_V1} se conserva sin cambios.`,
          motivo: 'Cambio a configuración presupuestal por emergencia.',
          datos: { emergenciaId: demoId, v1, rubrosAgregadosAlCatalogo: agregados.map((r) => r.codigo) },
        });
      } else if (this.emergencias.emergencias().some((e) => e.id === demoId)) {
        this.rubros.sembrarDemo(demoId);
      }
      localStorage.setItem(MARCA_MIGRACION, JSON.stringify({ ejecutadaEn: new Date().toISOString(), origen }));

      if (origen === 'sin-datos' && (emergenciaSembrada || catalogoSembrado)) {
        await this.registrarSinBloquear({
          usuario: 'Sistema',
          perfil: 'sistema',
          tipo: 'DATOS_DEMO_CARGADOS',
          descripcion: `Cargó datos de demostración: emergencia ${demoId}, catálogo de rubros y su configuración presupuestal.`,
          motivo: 'Datos sintéticos para la demostración.',
          datos: { emergenciaId: demoId },
        });
      }
    }
  }
}
