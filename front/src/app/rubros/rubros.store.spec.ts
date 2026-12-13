import { HttpErrorResponse, HttpInterceptorFn, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { throwError } from 'rxjs';
import { AuthService } from '../auth/auth.service';
import { Perfil } from '../auth/perfiles';
import { BitacoraFalsa, bitacoraEnMemoria } from '../bitacora/bitacora.testing';
import { DatosIniciales, MARCA_MIGRACION } from '../datos-iniciales';
import { EMERGENCIA_DEMO } from '../emergencias/emergencias.domain';
import { procesoInundacion } from '../emergencias/proceso.fixture';
import { EmergenciasStore, STORAGE_EMERGENCIAS } from '../emergencias/emergencias.store';
import { CatalogoStore } from './catalogo.store';
import { EstadoRubrosV1 } from './rubros.domain';
import { RubrosStore, STORAGE_PRESUPUESTO, STORAGE_RUBROS_V1 } from './rubros.store';

const MOTIVO = 'Ajuste aprobado en comité de emergencia';
const JUSTIFICACION = 'Réplica del 20 de agosto amplía la demanda de albergues';

const V1: EstadoRubrosV1 = {
  bolsaTotal: 800_000,
  rubros: [
    { id: 'RUB-AGUA', nombre: 'Agua y saneamiento', descripcion: '', porcentajePb: 5000, asignado: 350_000 },
    { id: 'RUB-EDU', nombre: 'Educación en emergencia', descripcion: 'Aulas temporales', porcentajePb: 2000, asignado: 0 },
  ],
};

function preparar(perfil: Perfil = 'coordinador', antesDeIniciar?: () => void) {
  localStorage.clear();
  sessionStorage.clear();
  antesDeIniciar?.();
  const bitacora = new BitacoraFalsa();
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({ providers: [provideHttpClient(withInterceptors([bitacoraEnMemoria(bitacora)]))] });
  TestBed.inject(AuthService).iniciarSesion({ nombre: 'Ana Gómez', correo: 'ana@ungrd.gov.co', organizacion: 'UNGRD', perfil });
  return {
    datos: TestBed.inject(DatosIniciales),
    store: TestBed.inject(RubrosStore),
    emergencias: TestBed.inject(EmergenciasStore),
    catalogo: TestBed.inject(CatalogoStore),
    bitacora,
  };
}

const CRITERIOS = { texto: 'inundacion', fechaDesde: '2026-11-01', fechaHasta: '2026-11-30' };
const VINCULO = { nombre: 'Inundación Dosquebradas 2026', tipo: 'INUNDACION' as const, justificacion: 'Mitigación por inundación en el marco del PAE municipal' };

describe('Datos iniciales y migración desde govtech_rubros_v1', () => {
  it('sin datos anteriores carga la emergencia y la configuración de demostración', async () => {
    const { datos, store, emergencias, catalogo, bitacora } = preparar();
    await datos.cargar();
    expect(emergencias.emergencias().map((e) => e.id)).toEqual([EMERGENCIA_DEMO.id]);
    expect(catalogo.rubros()).toHaveLength(6);
    expect(store.resumen()).toMatchObject({ bolsaTotal: 500_000_000_000, presentado: 30_000_000_000 });
    expect(bitacora.tipos()).toEqual(['DATOS_DEMO_CARGADOS']);
    expect(JSON.parse(localStorage.getItem(MARCA_MIGRACION)!).origen).toBe('sin-datos');
  });

  it('migra v1 una sola vez, conserva los datos y no borra la clave v1', async () => {
    const { datos, store, catalogo, bitacora } = preparar('coordinador', () =>
      localStorage.setItem(STORAGE_RUBROS_V1, JSON.stringify(V1)),
    );
    await datos.cargar();

    expect(store.resumen()!.bolsaTotal).toBe(800_000);
    expect(store.rubros().map((r) => [r.codigo, r.porcentajePb, r.asignado])).toEqual([
      ['RUB-AGUA', 5000, 350_000],
      ['RUB-EDU', 2000, 0],
    ]);
    expect(catalogo.rubros().find((r) => r.codigo === 'RUB-EDU')?.nombre).toBe('Educación en emergencia');
    expect(JSON.parse(localStorage.getItem(STORAGE_RUBROS_V1)!)).toEqual(V1);
    expect(bitacora.tipos().filter((t) => t === 'MIGRACION_RUBROS_V1')).toHaveLength(1);

    // Segunda carga en una sesión nueva: no vuelve a migrar ni duplica nada.
    const guardado = localStorage.getItem(STORAGE_PRESUPUESTO);
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({ providers: [provideHttpClient(withInterceptors([bitacoraEnMemoria(bitacora)]))] });
    const otra = TestBed.inject(DatosIniciales);
    await otra.cargar();
    expect(localStorage.getItem(STORAGE_PRESUPUESTO)).toBe(guardado);
    expect(bitacora.tipos().filter((t) => t === 'MIGRACION_RUBROS_V1')).toHaveLength(1);
  });

  it('nunca sobrescribe una configuración existente aunque falte la marca', async () => {
    const { datos, store } = preparar('coordinador', () => {
      localStorage.setItem(STORAGE_RUBROS_V1, JSON.stringify(V1));
      localStorage.setItem(STORAGE_EMERGENCIAS, JSON.stringify([EMERGENCIA_DEMO]));
      localStorage.setItem(
        STORAGE_PRESUPUESTO,
        JSON.stringify({ [EMERGENCIA_DEMO.id]: { emergenciaId: EMERGENCIA_DEMO.id, compromisos: [], lineas: [], excepcion: null } }),
      );
    });
    await datos.cargar();
    expect(store.rubros()).toEqual([]);
    expect(JSON.parse(localStorage.getItem(MARCA_MIGRACION)!).origen).toBe('ya-existia');
  });
});

describe('Configuración presupuestal por emergencia', () => {
  it('verificar y anular compromisos recalcula topes; la anulación deja rubros SOBRE_TOPE y lo registra', async () => {
    const { datos, store, bitacora } = preparar();
    await datos.cargar();

    await store.verificar('COMP-004', 'CDP 2026-0815 revisado');
    expect(store.resumen()!.bolsaTotal).toBe(530_000_000_000);

    await store.anular('COMP-003', 'El cooperante retiró su aporte');
    await store.anular('COMP-004', 'Se revierte la verificación por error');
    expect(store.resumen()!.bolsaTotal).toBe(450_000_000_000);
    const agua = store.rubros().find((r) => r.codigo === 'RUB-AGUA')!;
    expect(agua).toMatchObject({ tope: 112_500_000_000, asignado: 118_000_000_000, cupo: 0, estado: 'SOBRE_TOPE' });

    const entrada = bitacora.entradas.filter((e) => e.tipo_evento === 'COMPROMISO_ANULADO')[0];
    expect(entrada.emergencia_id).toBe(EMERGENCIA_DEMO.id);
    expect(entrada.datos).toMatchObject({ emergenciaId: EMERGENCIA_DEMO.id, bolsaAntes: 530_000_000_000, bolsaDespues: 480_000_000_000 });
  });

  it('en SOBRE_TOPE no deja aumentar lo asignado, pero sí reducirlo con motivo', async () => {
    const { datos, store, bitacora } = preparar();
    await datos.cargar();
    await store.anular('COMP-003', 'El cooperante retiró su aporte');

    await expect(store.modificar('RUB-AGUA', { porcentajePb: 2500, asignado: 119_000_000_000 }, MOTIVO)).rejects.toThrow('no se puede aumentar');
    await expect(store.modificar('RUB-AGUA', { porcentajePb: 2500, asignado: 110_000_000_000 }, '')).rejects.toThrow('motivo');
    await store.modificar('RUB-AGUA', { porcentajePb: 2500, asignado: 110_000_000_000 }, MOTIVO);

    expect(store.rubros().find((r) => r.codigo === 'RUB-AGUA')!.estado).toBe('DENTRO_DEL_TOPE');
    expect(bitacora.ultima()!.datos).toMatchObject({
      codigo: 'RUB-AGUA',
      antes: { porcentajePb: 2500, asignado: 118_000_000_000, tope: 112_500_000_000 },
      despues: { porcentajePb: 2500, asignado: 110_000_000_000, tope: 112_500_000_000 },
    });
  });

  it('la excepción al 100 % exige justificación y confirmación y queda en la bitácora', async () => {
    const { datos, store, bitacora } = preparar();
    await datos.cargar();
    const nuevo = { codigo: 'RUB-GEN', porcentajePb: 2000, asignado: 0 }; // 90 % + 20 % = 110 %

    await expect(store.asociar(nuevo, MOTIVO)).rejects.toThrow('100 %');
    await expect(store.asociar(nuevo, MOTIVO, { usar: true, justificacion: JUSTIFICACION, confirmada: false })).rejects.toThrow('Confirma');
    await store.asociar(nuevo, MOTIVO, { usar: true, justificacion: JUSTIFICACION, confirmada: true });

    expect(store.resumen()).toMatchObject({ distribuidoPb: 11_000, superaCien: true });
    expect(store.config()!.excepcion).toMatchObject({ justificacion: JUSTIFICACION, confirmadaPor: 'Ana Gómez <ana@ungrd.gov.co>', sumaPb: 11_000 });
    const tipos = bitacora.tipos();
    expect(tipos.slice(-2)).toEqual(['RUBRO_ASOCIADO', 'EXCEPCION_100_REGISTRADA']);

    // Al volver a ≤ 100 % la excepción deja de aplicar, y queda registrado. La entrada original permanece.
    await store.modificar('RUB-GEN', { porcentajePb: 1000, asignado: 0 }, MOTIVO);
    expect(store.config()!.excepcion).toBeNull();
    expect(bitacora.ultima()!.tipo_evento).toBe('EXCEPCION_100_CERRADA');
    expect(bitacora.tipos()).toContain('EXCEPCION_100_REGISTRADA');
  });

  it('cada emergencia tiene su propia configuración', async () => {
    const { datos, store, emergencias } = preparar();
    await datos.cargar();
    const nueva = await emergencias.vincular(procesoInundacion(), '2026-12-12T10:08:31.575Z', CRITERIOS, VINCULO);
    expect(emergencias.seleccionada()!.id).toBe(nueva.id);
    expect(store.resumen()).toMatchObject({ bolsaTotal: 0, distribuidoPb: 0 });

    await store.registrarCompromiso({ aportante: 'Gobernación de Sucre (demo)', monto: 1_000_000 }, MOTIVO);
    expect(store.resumen()!.bolsaTotal).toBe(0); // PRESENTADO no suma
    await store.verificar('COMP-001', 'Certificado de disponibilidad revisado');
    await store.asociar({ codigo: 'RUB-AGUA', porcentajePb: 5000, asignado: 400_000 }, MOTIVO);
    expect(store.rubros()[0]).toMatchObject({ tope: 500_000, cupo: 100_000 });

    emergencias.seleccionar(EMERGENCIA_DEMO.id);
    expect(store.resumen()!.bolsaTotal).toBe(500_000_000_000);
    expect(store.usoEnEmergencias('RUB-AGUA')).toHaveLength(2);
  });

  it('si la Bitácora no registra el evento, el cambio no se aplica', async () => {
    localStorage.clear();
    sessionStorage.clear();
    TestBed.resetTestingModule();
    const caida: HttpInterceptorFn = (req, next) =>
      req.url.startsWith('/api/bitacora') ? throwError(() => new HttpErrorResponse({ status: 503, statusText: 'Service Unavailable' })) : next(req);
    TestBed.configureTestingModule({ providers: [provideHttpClient(withInterceptors([caida]))] });
    TestBed.inject(AuthService).iniciarSesion({ nombre: 'Ana Gómez', correo: 'ana@ungrd.gov.co', organizacion: 'UNGRD', perfil: 'coordinador' });
    const store = TestBed.inject(RubrosStore);
    await TestBed.inject(DatosIniciales).cargar(); // los datos de demostración cargan aunque la Bitácora no responda

    await expect(store.modificar('RUB-PREV', { porcentajePb: 1100, asignado: 0 }, MOTIVO)).rejects.toThrow('No se pudo registrar en la Bitácora');
    expect(store.rubros().find((r) => r.codigo === 'RUB-PREV')!.porcentajePb).toBe(1000);
  });

  it('solo el Coordinador cambia rubros y topes', async () => {
    const { datos, store } = preparar('auditor');
    await datos.cargar();
    expect(store.puedeEditar()).toBe(false);
    await expect(store.modificar('RUB-PREV', { porcentajePb: 1100, asignado: 0 }, MOTIVO)).rejects.toThrow('Solo el Coordinador');
  });
});

describe('EmergenciasStore: vinculación con la API', () => {
  it('guarda el registro de la API vinculado, con su id original, criterios y bitácora', async () => {
    const { datos, emergencias, store, bitacora } = preparar();
    await datos.cargar();
    const e = await emergencias.vincular(procesoInundacion(), '2026-12-12T10:08:31.575Z', CRITERIOS, VINCULO);

    expect(e).toMatchObject({
      id: 'secop_ii:CO1.REQ.11430005',
      origen: 'API_PROCESOS',
      nombre: 'Inundación Dosquebradas 2026',
      criterios: CRITERIOS,
      registroApi: { id: 'secop_ii:CO1.REQ.11430005', urlSecop: expect.stringContaining('CO1.NTC.11281678'), asOf: '2026-12-12T10:08:31.575Z' },
      registradaPor: 'Ana Gómez <ana@ungrd.gov.co>',
    });
    expect(JSON.parse(localStorage.getItem(STORAGE_EMERGENCIAS)!).some((x: { id: string }) => x.id === e.id)).toBe(true);
    expect(bitacora.ultima()).toMatchObject({
      tipo_evento: 'EMERGENCIA_VINCULADA_API',
      motivo: VINCULO.justificacion,
      emergencia_id: e.id,
      responsable: 'Ana Gómez <ana@ungrd.gov.co> · Coordinador',
      datos: { emergenciaId: e.id },
    });

    // Queda seleccionada: su configuración de rubros se guarda con el id del registro de la API.
    await store.registrarCompromiso({ aportante: 'Municipio de Dosquebradas (demo)', monto: 1_000_000 }, 'Compromiso municipal');
    expect(JSON.parse(localStorage.getItem(STORAGE_PRESUPUESTO)!)['secop_ii:CO1.REQ.11430005'].compromisos).toHaveLength(1);
  });

  it('no deja vincular dos veces el mismo registro ni tiene eliminación', async () => {
    const { datos, emergencias } = preparar();
    await datos.cargar();
    await emergencias.vincular(procesoInundacion(), null, CRITERIOS, VINCULO);
    await expect(emergencias.vincular(procesoInundacion(), null, CRITERIOS, VINCULO)).rejects.toThrow('ya está vinculado');
    expect(emergencias.emergencias()).toHaveLength(2);
    expect('eliminar' in emergencias).toBe(false);
  });

  it('solo el Coordinador vincula registros', async () => {
    const { emergencias } = preparar('actor');
    await expect(emergencias.vincular(procesoInundacion(), null, CRITERIOS, VINCULO)).rejects.toThrow('Solo el Coordinador');
  });
});

describe('Bolsa Total real de Actores (#24, #26): ya no se simula en el store', () => {
  /** Deja correr el `effect()` de RubrosStore (y el `.then()` de su fetch) tras un cambio de señal. */
  function esperarEfectos(): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, 0));
  }

  function prepararConHttpTesting() {
    localStorage.clear();
    sessionStorage.clear();
    const bitacora = new BitacoraFalsa();
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(withInterceptors([bitacoraEnMemoria(bitacora)])), provideHttpClientTesting()],
    });
    TestBed.inject(AuthService).iniciarSesion({ nombre: 'Ana Gómez', correo: 'ana@ungrd.gov.co', organizacion: 'UNGRD', perfil: 'coordinador' });
    return {
      datos: TestBed.inject(DatosIniciales),
      store: TestBed.inject(RubrosStore),
      http: TestBed.inject(HttpTestingController),
    };
  }

  it('al seleccionar una emergencia, consulta /api/actores/bolsa-total y la usa en vez de sumar Compromisos locales', async () => {
    const { datos, store, http } = prepararConHttpTesting();
    await datos.cargar(); // siembra la demo: localmente sumaría 500.000.000.000 de Compromisos
    await esperarEfectos();

    const req = http.expectOne((r) => r.url === '/api/actores/bolsa-total');
    expect(req.request.params.get('emergencia_id')).toBe(EMERGENCIA_DEMO.id);
    req.flush({ emergencia_id: EMERGENCIA_DEMO.id, bolsa_total_cop: 999_000_000_000 });
    await esperarEfectos();

    expect(store.resumen()!.bolsaTotal).toBe(999_000_000_000);
    const agua = store.rubros().find((r) => r.codigo === 'RUB-AGUA')!;
    expect(agua.tope).toBe(249_750_000_000); // 25 % de 999.000M, ya no de los 500.000M locales
    http.verify();
  });

  it('si la consulta falla, sigue mostrando la suma local de Compromisos (sin romper la demo)', async () => {
    const { datos, store, http } = prepararConHttpTesting();
    await datos.cargar();
    await esperarEfectos();

    const req = http.expectOne((r) => r.url === '/api/actores/bolsa-total');
    req.flush('sin backend', { status: 503, statusText: 'Service Unavailable' });
    await Promise.resolve();

    expect(store.resumen()!.bolsaTotal).toBe(500_000_000_000);
    http.verify();
  });
});