import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthService } from '../auth/auth.service';
import { ErrorDeValidacion } from '../comun';
import { EntradaBitacora, PaginaBitacora } from './bitacora';
import { BitacoraPage } from './bitacora.page';
import { BITACORA_URL, BitacoraService } from './bitacora.service';

const GENESIS = '0'.repeat(64);

/** Entrada tal como la emite hoy Control Previo en el backend. */
function entradaControlPrevio(seq: number, extra: Partial<EntradaBitacora> = {}): EntradaBitacora {
  return {
    seq,
    fecha: '2026-12-12',
    tipo_evento: 'INICIO_VALIDACION_REGIMEN',
    responsable: 'SISTEMA_CONTROL_PREVIO',
    validacion_id: 'VAL-0001',
    resumen: 'Inicio de validación del proveedor PROV-900101101 bajo LEY_80_ESTATUTO_GENERAL.',
    evidencia_ref: '',
    prev_hash: seq === 1 ? GENESIS : 'a'.repeat(64),
    hash: String(seq).repeat(64).slice(0, 64),
    origen: 'CONTROL_PREVIO',
    emergencia_id: null,
    motivo: null,
    datos: null,
    ...extra,
  };
}

function pagina(entradas: EntradaBitacora[], extra: Partial<PaginaBitacora> = {}): PaginaBitacora {
  return {
    total: entradas.length,
    offset: 0,
    limit: 50,
    orden: 'desc',
    integridad: { integra: true, total_entradas: entradas.length, seq_alterada: null, ultimo_hash: entradas[0]?.hash ?? GENESIS },
    entradas,
    ...extra,
  };
}

describe('BitacoraService (cliente del backend)', () => {
  let http: HttpTestingController;
  let bitacora: BitacoraService;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    http = TestBed.inject(HttpTestingController);
    bitacora = TestBed.inject(BitacoraService);
  });
  afterEach(() => http.verify());

  it('anexa en el servidor y devuelve la entrada que este registró', async () => {
    const r = bitacora.anexar({
      usuario: 'Ana Gómez <ana@ungrd.gov.co>',
      perfil: 'Coordinador',
      tipo: 'RUBRO_MODIFICADO',
      descripcion: 'Modificó RUB-AGUA: 25 % → 30 %',
      motivo: 'Ajuste aprobado en comité',
      datos: { emergenciaId: 'EMG-2026-001', codigo: 'RUB-AGUA' },
    });
    const req = http.expectOne(`${BITACORA_URL}/eventos`);
    expect(req.request.method).toBe('POST');
    // Sin fecha, seq ni huella: los pone el servidor.
    expect(req.request.body).toEqual({
      tipo_evento: 'RUBRO_MODIFICADO',
      responsable: 'Ana Gómez <ana@ungrd.gov.co> · Coordinador',
      resumen: 'Modificó RUB-AGUA: 25 % → 30 %',
      motivo: 'Ajuste aprobado en comité',
      emergencia_id: 'EMG-2026-001',
      datos: { emergenciaId: 'EMG-2026-001', codigo: 'RUB-AGUA' },
    });
    const registrada = { ...entradaControlPrevio(2), origen: 'PLATAFORMA' as const, tipo_evento: 'RUBRO_MODIFICADO' };
    req.flush(registrada, { status: 201, statusText: 'Created' });
    expect(await r).toEqual(registrada);
  });

  it('si el servidor no registra el evento, falla con un error que impide aplicar el cambio', async () => {
    const nueva = { usuario: 'Ana', perfil: 'Coordinador', tipo: 'RUBRO_MODIFICADO' as const, descripcion: 'x x x', motivo: 'm', datos: {} };

    const r422 = bitacora.anexar(nueva);
    http.expectOne(`${BITACORA_URL}/eventos`).flush({ detail: [{ loc: ['body', 'resumen'], msg: 'muy corto' }] }, { status: 422, statusText: 'Unprocessable' });
    const e = await r422.catch((x: unknown) => x);
    expect(e).toBeInstanceOf(ErrorDeValidacion);
    expect((e as Error).message).toContain('resumen: muy corto');
    expect((e as Error).message).toContain('El cambio no se aplicó');

    const r0 = bitacora.anexar(nueva);
    http.expectOne(`${BITACORA_URL}/eventos`).error(new ProgressEvent('error'));
    await expect(r0).rejects.toThrow('no hay conexión con la API');

    const r404 = bitacora.anexar(nueva);
    http.expectOne(`${BITACORA_URL}/eventos`).flush({ detail: 'Not Found' }, { status: 404, statusText: 'Not Found' });
    await expect(r404).rejects.toThrow('backend sin actualizar');
  });

  it('consulta con filtros y paginación usando los parámetros del backend', async () => {
    const r = bitacora.consultar({
      tipos: ['COMPROMISO_VERIFICADO', 'RUBRO_MODIFICADO'],
      origen: 'PLATAFORMA',
      emergenciaId: 'EMG-2026-001',
      desde: '2026-12-01',
      hasta: '2026-12-13',
      offset: 50,
      limit: 50,
      orden: 'desc',
    });
    const req = http.expectOne((x) => x.url === BITACORA_URL);
    const p = req.request.params;
    expect(req.request.method).toBe('GET');
    expect(p.getAll('tipo_evento')).toEqual(['COMPROMISO_VERIFICADO', 'RUBRO_MODIFICADO']);
    expect(p.get('origen')).toBe('PLATAFORMA');
    expect(p.get('emergencia_id')).toBe('EMG-2026-001');
    expect(p.get('desde')).toBe('2026-12-01');
    expect(p.get('hasta')).toBe('2026-12-13');
    expect([p.get('offset'), p.get('limit'), p.get('orden')]).toEqual(['50', '50', 'desc']);
    req.flush(pagina([entradaControlPrevio(1)]));
    expect((await r).entradas[0].tipo_evento).toBe('INICIO_VALIDACION_REGIMEN');
  });

  it('sin filtros no envía parámetros vacíos', () => {
    void bitacora.consultar();
    const req = http.expectOne((x) => x.url === BITACORA_URL);
    expect(req.request.params.keys()).toEqual([]);
    req.flush(pagina([]));
  });

  it('la integridad la calcula el servidor', async () => {
    const r = bitacora.integridad();
    http.expectOne(`${BITACORA_URL}/integridad`).flush({ integra: false, total_entradas: 3, seq_alterada: 2, ultimo_hash: 'f'.repeat(64) });
    expect(await r).toEqual({ integra: false, total_entradas: 3, seq_alterada: 2, ultimo_hash: 'f'.repeat(64) });
  });

  it('no guarda eventos propios: no expone estado ni usa localStorage', async () => {
    localStorage.clear();
    const r = bitacora.anexar({ usuario: 'Ana', perfil: 'Coordinador', tipo: 'RUBRO_MODIFICADO', descripcion: 'x x x', motivo: 'm', datos: {} });
    http.expectOne(`${BITACORA_URL}/eventos`).flush(entradaControlPrevio(1), { status: 201, statusText: 'Created' });
    await r;
    expect(localStorage.length).toBe(0);
    expect('entradas' in bitacora).toBe(false);
  });
});

describe('Pantalla Bitácora', () => {
  let http: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    TestBed.configureTestingModule({ providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()] });
    TestBed.inject(AuthService).iniciarSesion({ nombre: 'Laura', correo: 'laura@contraloria.gov.co', organizacion: 'Contraloría', perfil: 'auditor' });
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());

  it('muestra los eventos reales de Control Previo que devuelve el backend', async () => {
    const fixture = TestBed.createComponent(BitacoraPage);
    const req = http.expectOne((x) => x.url === BITACORA_URL);
    expect(req.request.params.get('limit')).toBe('50');
    expect(req.request.params.get('orden')).toBe('desc');
    req.flush(pagina([entradaControlPrevio(2, { tipo_evento: 'RESOLUCION_HUMANA_REGIMEN', resumen: 'Coordinador resolvió el régimen.' }), entradaControlPrevio(1)]));
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;

    expect(html.querySelectorAll('[data-seq]')).toHaveLength(2);
    const primera = html.querySelector('[data-seq="2"]')!;
    expect(primera.textContent).toContain('RESOLUCION_HUMANA_REGIMEN');
    expect(primera.textContent).toContain('Control previo');
    expect(primera.textContent).toContain('VAL-0001');
    expect(html.textContent).toContain('Íntegra (2 entradas)');
  });

  it('muestra la alteración que detecta el servidor', async () => {
    const fixture = TestBed.createComponent(BitacoraPage);
    http.expectOne((x) => x.url === BITACORA_URL).flush(
      pagina([entradaControlPrevio(1)], { integridad: { integra: false, total_entradas: 3, seq_alterada: 2, ultimo_hash: 'f'.repeat(64) } }),
    );
    await fixture.whenStable();
    expect((fixture.nativeElement as HTMLElement).querySelector('[role="alert"]')?.textContent).toContain('Alterada desde la entrada #2');
  });

  it('filtra por tipo y origen pidiendo al servidor, y pagina', async () => {
    const fixture = TestBed.createComponent(BitacoraPage);
    http.expectOne((x) => x.url === BITACORA_URL).flush(pagina([entradaControlPrevio(1)], { total: 120 }));
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;

    const tipo = html.querySelector<HTMLSelectElement>('#f-tipo')!;
    tipo.value = 'VERIFICACION_IDENTIDAD_Y_LEGAL';
    tipo.dispatchEvent(new Event('change'));
    const origen = html.querySelector<HTMLSelectElement>('#f-origen')!;
    origen.value = 'CONTROL_PREVIO';
    origen.dispatchEvent(new Event('change'));
    html.querySelector('form')!.dispatchEvent(new Event('submit'));
    const req = http.expectOne((x) => x.url === BITACORA_URL);
    expect(req.request.params.getAll('tipo_evento')).toEqual(['VERIFICACION_IDENTIDAD_Y_LEGAL']);
    expect(req.request.params.get('origen')).toBe('CONTROL_PREVIO');
    req.flush(pagina([entradaControlPrevio(5, { tipo_evento: 'VERIFICACION_IDENTIDAD_Y_LEGAL' })], { total: 120 }));
    await fixture.whenStable();

    [...html.querySelectorAll('button')].find((b) => b.textContent?.includes('Más antiguas'))!.click();
    const siguiente = http.expectOne((x) => x.url === BITACORA_URL);
    expect(siguiente.request.params.get('offset')).toBe('50');
    expect(siguiente.request.params.get('origen')).toBe('CONTROL_PREVIO');
    siguiente.flush(pagina([], { total: 120, offset: 50 }));
  });

  it('si la API falla lo dice y no muestra datos locales', async () => {
    localStorage.setItem('govtech_bitacora_v1', JSON.stringify([{ seq: 1, tipo: 'RUBRO_CREADO', descripcion: 'evento local viejo' }]));
    const fixture = TestBed.createComponent(BitacoraPage);
    http.expectOne((x) => x.url === BITACORA_URL).error(new ProgressEvent('error'));
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    expect(html.querySelector('[role="alert"]')?.textContent).toContain('No se pudo leer la Bitácora');
    expect(html.textContent).not.toContain('evento local viejo');
    expect(html.querySelectorAll('[data-seq]')).toHaveLength(0);
  });

  it('verificar integridad consulta al servidor', async () => {
    const fixture = TestBed.createComponent(BitacoraPage);
    http.expectOne((x) => x.url === BITACORA_URL).flush(pagina([entradaControlPrevio(1)]));
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    [...html.querySelectorAll('button')].find((b) => b.textContent?.includes('Verificar integridad'))!.click();
    http.expectOne(`${BITACORA_URL}/integridad`).flush({ integra: false, total_entradas: 1, seq_alterada: 1, ultimo_hash: GENESIS });
    await fixture.whenStable();
    expect(html.textContent).toContain('Alterada desde la entrada #1');
  });
});
