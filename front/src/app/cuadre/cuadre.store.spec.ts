import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { AuthService } from '../auth/auth.service';
import { BitacoraFalsa, bitacoraEnMemoria } from '../bitacora/bitacora.testing';
import { DatosIniciales } from '../datos-iniciales';
import { EMERGENCIA_DEMO } from '../emergencias/emergencias.domain';
import { RubrosStore } from '../rubros/rubros.store';
import { Cuadre, RubroCuadreResumen } from './cuadre-api.service';
import { CuadreStore } from './cuadre.store';

function resumen(overrides: Partial<RubroCuadreResumen> = {}): RubroCuadreResumen {
  return {
    emergencia_id: EMERGENCIA_DEMO.id,
    rubro_codigo: 'RUB-AGUA',
    total_operaciones: 1,
    operaciones_en_regla: 1,
    operaciones_con_alerta: 0,
    operaciones_bloqueadas: 0,
    cuadres: [cuadre()],
    ...overrides,
  };
}

function cuadre(overrides: Partial<Cuadre> = {}): Cuadre {
  return {
    asignacion_id: 'ASG-0000000001',
    emergencia_id: EMERGENCIA_DEMO.id,
    rubro_codigo: 'RUB-AGUA',
    monto_asignado_cop: 50_000_000,
    monto_facturado_cop: 50_000_000,
    monto_recibido_cop: 50_000_000,
    condiciones: [],
    bloqueos_duros: [],
    alertas_preventivas: [],
    excepcion: null,
    autorizacion_giro_habilitada: true,
    ...overrides,
  };
}

async function prepararConUnRubro() {
  localStorage.clear();
  sessionStorage.clear();
  const bitacora = new BitacoraFalsa();
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({
    providers: [provideHttpClient(withInterceptors([bitacoraEnMemoria(bitacora)])), provideHttpClientTesting()],
  });
  TestBed.inject(AuthService).iniciarSesion({ nombre: 'Ana Gómez', correo: 'ana@ungrd.gov.co', organizacion: 'UNGRD', perfil: 'coordinador' });
  const datos = TestBed.inject(DatosIniciales);
  await datos.cargar();
  // Deja correr el effect() de RubrosStore que consulta sola la Bolsa Total al seleccionar la
  // emergencia de demo, antes de intentar responderlo.
  await new Promise((r) => setTimeout(r, 0));

  const http = TestBed.inject(HttpTestingController);
  http.match((r) => r.url === '/api/actores/bolsa-total').forEach((req) => req.flush({ emergencia_id: EMERGENCIA_DEMO.id, bolsa_total_cop: 0 }));

  return {
    store: TestBed.inject(CuadreStore),
    rubros: TestBed.inject(RubrosStore),
    http,
  };
}

describe('CuadreStore', () => {
  it('consulta el Cuadre de cada Rubro de la emergencia seleccionada y lo expone por su código', async () => {
    const { store, http } = await prepararConUnRubro();
    // La demo ya trae RUB-AGUA, RUB-ALOJ, RUB-SALUD, RUB-ALIM, RUB-PREV asociados (configDemo).
    const actualizando = store.actualizar();

    const peticiones = http.match((r) => r.url.startsWith('/api/cuadre/rubros/'));
    expect(peticiones.length).toBeGreaterThan(0);
    const aguaReq = peticiones.find((r) => r.request.url === '/api/cuadre/rubros/RUB-AGUA');
    expect(aguaReq?.request.params.get('emergencia_id')).toBe(EMERGENCIA_DEMO.id);
    for (const req of peticiones) {
      req.flush(resumen({ rubro_codigo: req.request.url.split('/').at(-1)! }));
    }
    await actualizando;

    expect(store.error()).toBeNull();
    expect(store.cargando()).toBe(false);
    const aguaResumen = store.resumenes().find((r) => r.rubro_codigo === 'RUB-AGUA');
    expect(aguaResumen).toMatchObject({ total_operaciones: 1, operaciones_en_regla: 1 });
  });

  it('si la consulta falla, expone el error y no rompe el tablero', async () => {
    const { store, http } = await prepararConUnRubro();
    const actualizando = store.actualizar();

    for (const req of http.match((r) => r.url.startsWith('/api/cuadre/rubros/'))) {
      req.flush('sin backend', { status: 503, statusText: 'Service Unavailable' });
    }
    await actualizando;

    expect(store.error()).toContain('No se pudo consultar el Cuadre');
    expect(store.cargando()).toBe(false);
  });

  it('registrar una excepción la anexa y vuelve a consultar el Cuadre', async () => {
    const { store, http } = await prepararConUnRubro();
    const primeraCarga = store.actualizar();
    for (const req of http.match((r) => r.url.startsWith('/api/cuadre/rubros/'))) {
      req.flush(resumen({ rubro_codigo: req.request.url.split('/').at(-1)! }));
    }
    await primeraCarga;

    const registrando = store.registrarExcepcion('ASG-0000000001', {
      justificacion: 'Entrega parcial verificada en terreno',
      actorResponsable: 'Secretaria de Hacienda',
      coordinadorResponsable: 'Coordinador de la Emergencia',
    });

    const reqExcepcion = http.expectOne('/api/cuadre/asignaciones/ASG-0000000001/excepcion');
    expect(reqExcepcion.request.body).toEqual({
      justificacion: 'Entrega parcial verificada en terreno',
      actor_responsable: 'Secretaria de Hacienda',
      coordinador_responsable: 'Coordinador de la Emergencia',
    });
    reqExcepcion.flush({
      asignacion_id: 'ASG-0000000001',
      justificacion: 'Entrega parcial verificada en terreno',
      actor_responsable: 'Secretaria de Hacienda',
      coordinador_responsable: 'Coordinador de la Emergencia',
      fecha: '2026-12-13',
    });
    // Deja correr el .then() que, tras la excepción, dispara el nuevo actualizar().
    await new Promise((r) => setTimeout(r, 0));

    for (const req of http.match((r) => r.url.startsWith('/api/cuadre/rubros/'))) {
      req.flush(resumen({ rubro_codigo: req.request.url.split('/').at(-1)! }));
    }
    await registrando;

    http.verify();
  });
});
