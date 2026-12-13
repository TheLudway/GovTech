import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, TestRequest, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthService } from '../auth/auth.service';
import { Perfil } from '../auth/perfiles';
import { BitacoraFalsa, bitacoraEnMemoria } from '../bitacora/bitacora.testing';
import { ErrorDeValidacion, hoyISO } from '../comun';
import { DatosIniciales } from '../datos-iniciales';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { ProcesosPage } from '../procesos/procesos.page';
import { listadoInundacion } from '../emergencias/proceso.fixture';
import { PoliticaTope, SolicitudValidacion, ValidacionProveedor } from './control-previo';
import { CONTROL_PREVIO_URL } from './control-previo.service';
import { ProveedoresPage } from './proveedores.page';
import { ProveedoresStore } from './proveedores.store';
import { RevisionPage } from './revision.page';

const URL_VAL = `${CONTROL_PREVIO_URL}/validaciones`;
const URL_POL = `${CONTROL_PREVIO_URL}/politicas-tope`;

function validacion(extra: Partial<ValidacionProveedor> = {}): ValidacionProveedor {
  return {
    validacion_id: 'VAL-1',
    proveedor_id: 'PROV-900123456',
    proveedor_nombre: 'Aguas del Pacífico S.A.S.',
    proveedor_documento: '900123456',
    contexto: {
      emergencia_id: 'EMG-1',
      actor_id: 'UNGRD',
      actor_tipo: 'PUBLICO',
      origen_fondos: 'PUBLICO',
      proposito_gasto: 'Agua potable',
      rubro_id: 'RUB-AGUA',
      modalidad: 'CONTRATACION_DIRECTA',
      regimen_declarado: 'LEY_1523_DERECHO_PRIVADO',
      fundamento_regimen: 'Ley 1523 art. 66',
    },
    estado_regimen: 'DEFINIDO',
    regimen_aplicable: 'LEY_1523_DERECHO_PRIVADO',
    exento_rup: true,
    estado_validacion: 'PENDIENTE DE REVISIÓN HUMANA',
    bloquea_asignacion: true,
    motivos_pendientes: ['Pendiente verificación legal y de trayectoria del proveedor.'],
    alertas_no_bloqueantes: [],
    historial_resoluciones: [],
    consultas_legales: [],
    verificacion_legal_completada: false,
    verificacion_legal_limpia: false,
    bloqueo_duro_legal: false,
    politica_version_aplicada: null,
    tope_individual_cop: null,
    acumulado_proveedor_emergencia_cop: 0,
    margen_individual_disponible_cop: null,
    senales_riesgo_pendientes: [],
    bitacora_seqs: [1],
    ...extra,
  };
}

const POLITICA: PoliticaTope = {
  version: 'v1',
  vigente_desde: '2026-01-01',
  umbral_antiguedad_dias: 365,
  minimo_contratos_acreditados: 3,
  tope_inscripcion_tardia_cop: 80_000_000,
  tope_trayectoria_limitada_cop: 120_000_000,
  responsable: 'Ana',
  motivo: 'Calibración inicial',
};

function solicitud(extra: Partial<SolicitudValidacion> = {}): SolicitudValidacion {
  return {
    nombre: 'Aguas del Pacífico S.A.S.',
    documento: '900.123.456-1',
    emergenciaId: 'EMG-1',
    rubroId: 'RUB-AGUA',
    proposito: 'Agua potable',
    actorTipo: 'PUBLICO',
    origenFondos: 'PUBLICO',
    modalidad: 'CONTRATACION_DIRECTA',
    regimen: 'LEY_1523_DERECHO_PRIVADO',
    fundamento: 'Ley 1523 art. 66',
    tieneRup: false,
    inscripcionTardia: true,
    ciiuIncongruente: false,
    posibleConflicto: false,
    ...extra,
  };
}

let http: HttpTestingController;

async function preparar(perfil: Perfil = 'coordinador') {
  localStorage.clear();
  sessionStorage.clear();
  TestBed.configureTestingModule({
    providers: [provideRouter([]), provideHttpClient(withInterceptors([bitacoraEnMemoria(new BitacoraFalsa())])), provideHttpClientTesting()],
  });
  TestBed.inject(AuthService).iniciarSesion({ nombre: 'Ana Gómez', correo: 'ana@ungrd.gov.co', organizacion: 'UNGRD', perfil });
  await TestBed.inject(DatosIniciales).cargar();
  http = TestBed.inject(HttpTestingController);
}

/** Espera a que el código bajo prueba emita la petición y la devuelve. */
async function peticion(metodo: string, url: string): Promise<TestRequest> {
  for (let i = 0; i < 50; i++) {
    const r = http.match((q) => q.method === metodo && q.url === url);
    if (r.length) return r[0];
    await new Promise((ok) => setTimeout(ok));
  }
  throw new Error(`No llegó ${metodo} ${url}`);
}

async function flushCarga(lista: ValidacionProveedor[], politicas: PoliticaTope[] = [POLITICA]): Promise<void> {
  (await peticion('GET', URL_VAL)).flush(lista);
  (await peticion('GET', URL_POL)).flush(politicas);
}

afterEach(() => http?.verify());

describe('ProveedoresStore contra /api/control-previo', () => {
  beforeEach(() => preparar());

  it('corre inicio, verificación legal y trayectoria en orden y guarda el estado que decide el backend', async () => {
    const store = TestBed.inject(ProveedoresStore);
    const promesa = store.validar(solicitud());

    const inicio = await peticion('POST', URL_VAL);
    expect(inicio.request.body).toEqual(
      expect.objectContaining({
        proveedor_id: 'PROV-9001234561',
        proveedor_documento: '9001234561',
        proveedor_nombre: 'Aguas del Pacífico S.A.S.',
        responsable: 'Ana Gómez <ana@ungrd.gov.co> · Coordinador',
      }),
    );
    expect(inicio.request.body.contexto).toEqual(
      expect.objectContaining({ emergencia_id: 'EMG-1', regimen_declarado: 'LEY_1523_DERECHO_PRIVADO', fundamento_regimen: 'Ley 1523 art. 66' }),
    );
    inicio.flush(validacion());

    const legal = await peticion('POST', `${URL_VAL}/VAL-1/verificar-legal`);
    expect(legal.request.body).toEqual(expect.objectContaining({ tiene_rup: false }));
    legal.flush(validacion({ verificacion_legal_limpia: true, bitacora_seqs: [1, 2] }));

    const trayectoria = await peticion('POST', `${URL_VAL}/VAL-1/evaluar-trayectoria`);
    expect(trayectoria.request.body).toEqual(expect.objectContaining({ inscripcion_tardia: true, ciiu_incongruente: false }));
    trayectoria.flush(
      validacion({
        estado_validacion: 'VALIDADO CON TOPE REDUCIDO',
        bloquea_asignacion: false,
        tope_individual_cop: 80_000_000,
        politica_version_aplicada: 'v1',
        bitacora_seqs: [1, 2, 3],
      }),
    );

    const r = await promesa;
    expect(r.error).toBeNull();
    expect(r.validacion.estado_validacion).toBe('VALIDADO CON TOPE REDUCIDO');
    expect(store.validaciones().map((v) => v.estado_validacion)).toEqual(['VALIDADO CON TOPE REDUCIDO']);
  });

  it('si el régimen no queda definido no verifica: el caso pasa a Revisión Humana', async () => {
    const store = TestBed.inject(ProveedoresStore);
    const promesa = store.validar(solicitud({ regimen: 'SIN_DETERMINAR', fundamento: '' }));
    (await peticion('POST', URL_VAL)).flush(validacion({ estado_regimen: 'SIN_RESOLVER', regimen_aplicable: 'SIN_DETERMINAR' }));

    const r = await promesa;
    expect(r.validacion.estado_regimen).toBe('SIN_RESOLVER');
    expect(store.pendientes().length).toBe(1);
    http.expectNone((q) => q.url.endsWith('/verificar-legal'));
  });

  it('con datos incompletos no llama al backend', async () => {
    const store = TestBed.inject(ProveedoresStore);
    await expect(store.validar(solicitud({ nombre: ' ', documento: '12' }))).rejects.toBeInstanceOf(ErrorDeValidacion);
    http.expectNone(URL_VAL);
  });

  it('si un paso falla, muestra la validación como quedó en el backend y el motivo', async () => {
    const store = TestBed.inject(ProveedoresStore);
    const promesa = store.validar(solicitud());
    (await peticion('POST', URL_VAL)).flush(validacion());
    (await peticion('POST', `${URL_VAL}/VAL-1/verificar-legal`)).flush({ detail: 'Croma no responde' }, { status: 502, statusText: 'Bad Gateway' });
    (await peticion('GET', `${URL_VAL}/VAL-1`)).flush(validacion({ bitacora_seqs: [1] }));

    const r = await promesa;
    expect(r.error).toContain('Croma no responde');
    expect(r.validacion.estado_validacion).toBe('PENDIENTE DE REVISIÓN HUMANA');
  });

  it('la decisión de Revisión Humana va como Coordinador y reemplaza el estado del proveedor', async () => {
    const store = TestBed.inject(ProveedoresStore);
    const carga = store.cargar(null);
    await flushCarga([validacion()]);
    await carga;
    expect(store.pendientes().length).toBe(1);

    const promesa = store.resolverRevision('VAL-1', {
      decision: 'VALIDADO CON TOPE REDUCIDO',
      motivo: 'Único proveedor de agua en la zona',
      evidenciaRef: 'ACTA-7',
      criterioTopeReducido: 'INSCRIPCION_TARDIA',
      confirmarInhabilidad: false,
    });
    const req = await peticion('POST', `${URL_VAL}/VAL-1/resolver-revision-humana`);
    expect(req.request.headers.get('X-Usuario-Rol')).toBe('COORDINADOR');
    expect(req.request.body).toEqual({
      responsable: 'Ana Gómez <ana@ungrd.gov.co> · Coordinador',
      decision: 'VALIDADO CON TOPE REDUCIDO',
      motivo: 'Único proveedor de agua en la zona',
      evidencia_ref: 'ACTA-7',
      criterio_tope_reducido: 'INSCRIPCION_TARDIA',
      confirmar_inhabilidad_o_falsedad: false,
    });
    req.flush(validacion({ estado_validacion: 'VALIDADO CON TOPE REDUCIDO', tope_individual_cop: 80_000_000, bitacora_seqs: [1, 2, 3, 4] }));
    await promesa;

    expect(store.pendientes()).toEqual([]);
    expect(store.validaciones()[0].estado_validacion).toBe('VALIDADO CON TOPE REDUCIDO');
  });

  it('rechazar sin confirmar inhabilidad o falsedad no llega al backend', async () => {
    const store = TestBed.inject(ProveedoresStore);
    await expect(
      store.resolverRevision('VAL-1', { decision: 'RECHAZADO', motivo: 'x', evidenciaRef: 'y', criterioTopeReducido: null, confirmarInhabilidad: false }),
    ).rejects.toBeInstanceOf(ErrorDeValidacion);
    http.expectNone((q) => q.url.endsWith('/resolver-revision-humana'));
  });
});

describe('Pantalla de Proveedores', () => {
  it('muestra el Estado de Validación real del backend, no "en construcción"', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(ProveedoresPage);
    const emergencia = TestBed.inject(EmergenciasStore).seleccionada()!.id;
    (await peticion('GET', URL_VAL)).flush([
      validacion({ validacion_id: 'VAL-2', proveedor_nombre: 'Logística Andina', estado_validacion: 'RECHAZADO', motivos_pendientes: ['Inhabilidad legal en firme'] }),
      validacion({ estado_validacion: 'VALIDADO CON TOPE REDUCIDO', tope_individual_cop: 80_000_000 }),
    ]);
    (await peticion('GET', URL_POL)).flush([POLITICA]);
    await fixture.whenStable();

    const html = fixture.nativeElement as HTMLElement;
    expect(html.textContent).not.toContain('En construcción');
    const estados = [...html.querySelectorAll('[data-validacion] [data-estado]')].map((e) => e.getAttribute('data-estado'));
    expect(estados).toEqual(['RECHAZADO', 'VALIDADO CON TOPE REDUCIDO']);
    expect(html.textContent).toContain('Logística Andina');
    expect(html.querySelector('[data-sin-politica]')).toBeNull();
    expect(emergencia).toBeTruthy();
  });

  it('el formulario valida al proveedor en el backend y muestra el resultado', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(ProveedoresPage);
    await flushCarga([], []);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    expect(html.querySelector('[data-sin-politica]')).not.toBeNull();

    const escribir = (sel: string, valor: string) => {
      const el = html.querySelector<HTMLInputElement | HTMLSelectElement>(sel)!;
      el.value = valor;
      el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? 'change' : 'input'));
    };
    escribir('#p-nombre', 'Aguas del Pacífico S.A.S.');
    escribir('#p-doc', '900123456');
    const rubro = html.querySelector<HTMLSelectElement>('#p-rubro')!;
    escribir('#p-rubro', rubro.options[1].value);
    escribir('#p-proposito', 'Agua potable');
    html.querySelector<HTMLFormElement>('form')!.dispatchEvent(new Event('submit'));

    (await peticion('POST', URL_VAL)).flush(validacion());
    (await peticion('POST', `${URL_VAL}/VAL-1/verificar-legal`)).flush(validacion({ verificacion_legal_limpia: true }));
    (await peticion('POST', `${URL_VAL}/VAL-1/evaluar-trayectoria`)).flush(validacion({ estado_validacion: 'VALIDADO', bloquea_asignacion: false }));
    await fixture.whenStable();

    expect(html.querySelector('[data-resultado] [data-estado]')?.getAttribute('data-estado')).toBe('VALIDADO');
  });
});

describe('Pantalla de Revisión Humana', () => {
  it('lista los pendientes y registra una decisión motivada', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(RevisionPage);
    await flushCarga([validacion(), validacion({ validacion_id: 'VAL-9', estado_validacion: 'VALIDADO' })]);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;

    expect(html.querySelectorAll('[data-caso]').length).toBe(1);
    [...html.querySelectorAll<HTMLButtonElement>('[data-caso="VAL-1"] button')].find((b) => b.textContent?.includes('Resolver'))!.click();
    await fixture.whenStable();

    const motivo = html.querySelector<HTMLTextAreaElement>('#d-motivo')!;
    motivo.value = 'Verifiqué la matrícula en la Cámara de Comercio';
    motivo.dispatchEvent(new Event('input'));
    const evidencia = html.querySelector<HTMLInputElement>('#d-evidencia')!;
    evidencia.value = 'CCB-2026-1';
    evidencia.dispatchEvent(new Event('input'));
    html.querySelector<HTMLFormElement>('[data-form-decision]')!.dispatchEvent(new Event('submit'));

    const req = await peticion('POST', `${URL_VAL}/VAL-1/resolver-revision-humana`);
    expect(req.request.body.decision).toBe('VALIDADO');
    expect(req.request.body.motivo).toBe('Verifiqué la matrícula en la Cámara de Comercio');
    req.flush(validacion({ estado_validacion: 'VALIDADO', bitacora_seqs: [1, 2, 3, 4] }));
    await fixture.whenStable();

    expect(html.querySelectorAll('[data-caso]').length).toBe(0);
    expect(html.textContent).toContain('quedó en la Bitácora (#4)');
  });

  it('registra la política de tope como Coordinador', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(RevisionPage);
    await flushCarga([], []);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    expect(html.textContent).toContain('Sin política vigente');

    [...html.querySelectorAll<HTMLButtonElement>('[data-politica] button')].find((b) => b.textContent?.includes('Nueva versión'))!.click();
    await fixture.whenStable();
    for (const [sel, valor] of [['#pol-version', 'v1'], ['#pol-motivo', 'Calibración inicial']]) {
      const el = html.querySelector<HTMLInputElement>(sel)!;
      el.value = valor;
      el.dispatchEvent(new Event('input'));
    }
    html.querySelector<HTMLFormElement>('[data-politica] form')!.dispatchEvent(new Event('submit'));

    const req = await peticion('POST', URL_POL);
    expect(req.request.headers.get('X-Usuario-Rol')).toBe('COORDINADOR');
    expect(req.request.body).toEqual(expect.objectContaining({ version: 'v1', vigente_desde: hoyISO(), motivo: 'Calibración inicial' }));
    req.flush({ ...POLITICA, vigente_desde: hoyISO() });
    await fixture.whenStable();
    expect(html.textContent).toContain('Vigente: v1');
  });
});

describe('Pantalla de Procesos de emergencia', () => {
  it('lista los procesos de la API y muestra el control previo de sus oferentes', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(ProcesosPage);
    const listado = listadoInundacion();
    (await peticion('GET', '/api/emergencia/procesos')).flush(listado);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    expect(html.querySelectorAll('[data-proceso]').length).toBe(listado.items.length);

    const id = listado.items[0].id;
    [...html.querySelectorAll<HTMLButtonElement>(`[data-proceso="${id}"] button`)].find((b) => b.textContent?.includes('oferentes'))!.click();
    (await peticion('GET', `/api/emergencia/procesos/${encodeURIComponent(id)}`)).flush({
      as_of: null,
      proceso: listado.items[0],
      estado_sobres: 'OFERTAS_ABIERTAS',
      mensaje_sobres: null,
      bidders_total: 1,
      bidders_con_alertas: 1,
      bidders: [
        {
          id: 'B1',
          razon_social: 'Constructora Nueva S.A.S.',
          documento_nit: '901999888',
          tipo_documento: 'NIT',
          puntaje_oferta: null,
          adjudicado: false,
          numero_contrato: null,
          control_previo: {
            veredicto: 'ALERTA_PREVENTIVA',
            estado_fuentes: 'VERIFICADA',
            estado_matricula_rues: 'ACTIVA',
            fecha_constitucion_rues: '2026-11-20',
            creada_post_sismo: true,
            contratos_previos_secop: 0,
            sanciones_secop: 0,
            es_pep_o_vinculado: false,
            alertas: ['Empresa creada después del sismo'],
          },
        },
      ],
    });
    await fixture.whenStable();

    const oferente = html.querySelector('[data-oferente="901999888"]')!;
    expect(oferente.textContent).toContain('Alerta preventiva');
    expect(oferente.textContent).toContain('Empresa creada después del sismo');
    expect(oferente.querySelector('a')?.getAttribute('href')).toContain('/proveedores?nombre=');
  });
});
