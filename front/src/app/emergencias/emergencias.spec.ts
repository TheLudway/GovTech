import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';
import { EmergenciaApiService, mensajeErrorApi } from './emergencia-api.service';
import { EMERGENCIA_DEMO, inferirTipo, nombreSugerido, normalizarGuardada, registroDesdeApi, validarFiltros, validarVinculacion } from './emergencias.domain';
import { listadoInundacion, procesoInundacion } from './proceso.fixture';

const URL = '/api/emergencia/procesos';

describe('EmergenciaApiService', () => {
  let http: HttpTestingController;
  let api: EmergenciaApiService;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    http = TestBed.inject(HttpTestingController);
    api = TestBed.inject(EmergenciaApiService);
  });
  afterEach(() => http.verify());

  it('busca por descripción y fechas con los nombres de parámetro de la API', async () => {
    const r = firstValueFrom(
      api.buscarProcesos({ busqueda: ' inundación ', fechaDesde: '2026-11-01', fechaHasta: '2026-11-30', nivel: 'PROBABLE', departamento: '', soloActivos: false, limit: 20 }),
    );
    const req = http.expectOne((x) => x.url === URL);
    expect(req.request.method).toBe('GET');
    const p = req.request.params;
    expect(p.get('busqueda')).toBe('inundación');
    expect(p.get('fecha_desde')).toBe('2026-11-01');
    expect(p.get('fecha_hasta')).toBe('2026-11-30');
    expect(p.get('nivel')).toBe('PROBABLE');
    expect(p.has('departamento')).toBe(false);
    expect(p.get('solo_activos')).toBe('false');
    expect(p.get('limit')).toBe('20');
    req.flush(listadoInundacion());
    expect((await r).items[0].id).toBe('secop_ii:CO1.REQ.11430005');
  });

  it('no envía fechas vacías', () => {
    void firstValueFrom(api.buscarProcesos({ busqueda: 'sismo' })).catch(() => undefined);
    const req = http.expectOne((x) => x.url === URL);
    expect(req.request.params.has('fecha_desde')).toBe(false);
    expect(req.request.params.has('fecha_hasta')).toBe(false);
    req.flush(listadoInundacion([]));
  });

  it('traduce los errores 422, 502 y de conexión', async () => {
    const e422 = firstValueFrom(api.buscarProcesos({ busqueda: 'x' }));
    http.expectOne((x) => x.url === URL).flush(
      { detail: [{ loc: ['query', 'limit'], msg: 'Input should be less than or equal to 100' }] },
      { status: 422, statusText: 'Unprocessable' },
    );
    await expect(e422).rejects.toThrow('limit: Input should be less than or equal to 100');

    const e502 = firstValueFrom(api.buscarProcesos({ busqueda: 'x' }));
    http.expectOne((x) => x.url === URL).flush({ detail: 'x' }, { status: 502, statusText: 'Bad Gateway' });
    await expect(e502).rejects.toThrow('fuente externa');

    const e0 = firstValueFrom(api.buscarProcesos({ busqueda: 'x' }));
    http.expectOne((x) => x.url === URL).error(new ProgressEvent('error'));
    await expect(e0).rejects.toThrow('No se pudo conectar');
  });

  it('si llega HTML en vez de JSON (proxy /api inactivo) pide reiniciar npm start', () => {
    // Es el error que produce HttpClient cuando el servidor devuelve index.html con estado 200.
    const e = new HttpErrorResponse({
      status: 200,
      statusText: 'OK',
      url: URL,
      error: { error: new SyntaxError('Unexpected token <'), text: '<!doctype html><html lang="es"></html>' },
    });
    expect(mensajeErrorApi(e)).toContain('Reinicia "npm start"');
  });
});

describe('Reglas de búsqueda y vinculación', () => {
  it('valida los filtros antes de llamar a la API', () => {
    expect(validarFiltros({ texto: 'inundación', fechaDesde: '2026-11-01', fechaHasta: '2026-11-30', limit: 30 })).toEqual([]);
    expect(validarFiltros({ texto: 'in', fechaDesde: null, fechaHasta: null, limit: 30 })[0]).toContain('descripción');
    expect(validarFiltros({ texto: 'sismo', fechaDesde: '2026-12-01', fechaHasta: '2026-11-01', limit: 30 })[0]).toContain('posterior');
    expect(validarFiltros({ texto: 'sismo', fechaDesde: null, fechaHasta: null, limit: 101 })[0]).toContain('1 y 100');
  });

  it('copia del registro de la API su id original, enlace y clasificación', () => {
    const r = registroDesdeApi(procesoInundacion(), '2026-12-12T10:08:31.575Z');
    expect(r).toMatchObject({
      id: 'secop_ii:CO1.REQ.11430005',
      noticeUid: 'CO1.NTC.11281678',
      urlSecop: 'https://community.secop.gov.co/Public/Tendering/OpportunityDetail/Index?noticeUID=CO1.NTC.11281678',
      valorBaseCop: 19_864_779_545,
      clasificacion: { nivel: 'CONFIRMADO', puntaje: 90, rubroSugerido: { id: 'RUB-ALOJ' } },
      asOf: '2026-12-12T10:08:31.575Z',
    });
  });

  it('no deja vincular dos veces el mismo registro y exige nombre y justificación', () => {
    const ya = { ...EMERGENCIA_DEMO, id: 'secop_ii:CO1.REQ.11430005', nombre: 'Inundación Dosquebradas' };
    expect(validarVinculacion([ya], 'secop_ii:CO1.REQ.11430005', { nombre: 'Otra vez', tipo: 'INUNDACION', justificacion: 'Justificación válida' })[0]).toContain('ya está vinculado');
    const e = validarVinculacion([], 'secop_ii:CO1.REQ.1', { nombre: 'Ab', tipo: 'INUNDACION', justificacion: 'corta' });
    expect(e.join(' ')).toContain('Nombre');
    expect(e.join(' ')).toContain('Justifica');
  });

  it('sugiere tipo y nombre a partir del registro', () => {
    expect(inferirTipo('inundacion')).toBe('INUNDACION');
    expect(inferirTipo('Terremoto del 10 de agosto')).toBe('SISMO');
    expect(inferirTipo('MOVIMIENTOS EN MASA')).toBe('DESLIZAMIENTO');
    expect(inferirTipo('dotación escolar')).toBe('OTRO');
    const n = nombreSugerido(procesoInundacion());
    expect(n.length).toBeLessThanOrEqual(120);
    expect(n.endsWith('…')).toBe(true);
  });

  it('los registros guardados antes del cambio se leen como manuales', () => {
    const { origen: _, ...sinOrigen } = EMERGENCIA_DEMO;
    expect(normalizarGuardada(sinOrigen as typeof EMERGENCIA_DEMO).origen).toBe('MANUAL');
  });
});
