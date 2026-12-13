import { HttpErrorResponse, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { flushBolsaTotal } from '../actores/actores.testing';
import { AuthService } from '../auth/auth.service';
import { Perfil } from '../auth/perfiles';
import { BitacoraFalsa, bitacoraEnMemoria } from '../bitacora/bitacora.testing';
import { DatosIniciales } from '../datos-iniciales';
import { FACTURA_URL, FacturaApiService, mensajeErrorFactura } from './factura-api.service';
import { respuestaEjemplo, pdfDePrueba } from './factura.fixture';
import { FacturasPage } from './facturas.page';
import { leerPdf } from './pdf';
import {
  ArchivoPdf,
  DECISIONES,
  Prefactura,
  buscarDuplicada,
  evaluarRegistro,
  normalizarNit,
  normalizarNumero,
  siguienteId,
  tieneCufe,
  validarArchivo,
} from './prefactura.domain';
import { PrefacturaStore, STORAGE_PREFACTURAS } from './prefactura.store';

const SHA = 'a'.repeat(64);
const CUFE = 'b'.repeat(96);
const archivo: ArchivoPdf = { nombre: 'FE-107.pdf', tamanoBytes: 2_000, sha256: SHA };
const rubros = [{ codigo: 'RUB-ALOJ', nombre: 'Alojamiento temporal', cupo: 50_000_000 }];

function entrada(extra: Partial<Parameters<typeof evaluarRegistro>[0]> = {}) {
  const r = respuestaEjemplo();
  return { emergenciaId: 'EMG-2026-001', rubroCodigo: 'RUB-ALOJ', archivo, datos: r.datos_ocr, resultado: r.resultado_validacion, confirmada: true, ...extra };
}

function prefactura(id: string, extra: Partial<Prefactura> = {}): Prefactura {
  const r = respuestaEjemplo();
  return {
    id,
    emergenciaId: 'EMG-2026-001',
    rubroCodigo: 'RUB-ALOJ',
    archivo,
    datos: r.datos_ocr,
    resultado: r.resultado_validacion,
    procesamiento: { segundos: 0.06, metodo: 'x', fuentesAdicionales: [] },
    estado: 'PREFACTURA',
    tieneCufe: false,
    cargadaPor: 'Pablo',
    cargadaPorCorreo: 'pablo@proveedor.co',
    cargadaEn: '2026-12-12T10:00:00.000Z',
    ...extra,
  };
}

describe('reglas de la prefactura', () => {
  it('normaliza NIT, número de factura y reconoce un CUFE', () => {
    expect(normalizarNit('800.045.276-1')).toBe('800045276');
    expect(normalizarNit('800045276')).toBe('800045276');
    expect(normalizarNumero('FE 107')).toBe(normalizarNumero('fe-107'));
    expect(tieneCufe('NO_APLICABLE')).toBe(false);
    expect(tieneCufe('')).toBe(false);
    expect(tieneCufe(CUFE)).toBe(true);
  });

  it('valida que sea un PDF de hasta 10 MB', () => {
    expect(validarArchivo({ nombre: 'f.pdf', tamanoBytes: 100 })).toEqual([]);
    expect(validarArchivo({ nombre: 'f.docx', tamanoBytes: 100 })[0]).toContain('PDF');
    expect(validarArchivo({ nombre: 'f.pdf', tamanoBytes: 0 })[0]).toContain('vacío');
    expect(validarArchivo({ nombre: 'f.pdf', tamanoBytes: 10 * 1024 * 1024 + 1 })[0]).toContain('10 MB');
  });

  it('una prefactura completa se puede guardar y avisa que no hay CUFE', () => {
    const ev = evaluarRegistro(entrada(), [], rubros);
    expect(ev.errores).toEqual([]);
    expect(ev.advertencias.join(' ')).toContain('Sin CUFE verificable');
  });

  it('exige rubro, confirmación y datos legibles', () => {
    expect(evaluarRegistro(entrada({ rubroCodigo: '' }), [], rubros).errores.join()).toContain('Elige el rubro');
    expect(evaluarRegistro(entrada({ confirmada: false }), [], rubros).errores.join()).toContain('Confirma');
    const sinNit = respuestaEjemplo({}, { nit_emisor: '' });
    expect(evaluarRegistro(entrada({ datos: sinNit.datos_ocr }), [], rubros).errores.join()).toContain('NIT');
    const sinMonto = respuestaEjemplo({}, { monto_total: 0 });
    expect(evaluarRegistro(entrada({ datos: sinMonto.datos_ocr }), [], rubros).errores.join()).toContain('monto');
  });

  it('detecta duplicados por archivo, por emisor y número, y por CUFE', () => {
    const base = prefactura('PRE-001');
    const mismoNumero = respuestaEjemplo({}, { nit_emisor: '800.045.276', numero_factura: 'fe-107' }).datos_ocr;
    expect(buscarDuplicada([base], mismoNumero, 'otro')?.motivo).toContain('emisor y número');
    expect(buscarDuplicada([base], respuestaEjemplo({}, { numero_factura: 'FE 999' }).datos_ocr, SHA)?.motivo).toContain('archivo');
    expect(buscarDuplicada([base], respuestaEjemplo({}, { numero_factura: 'FE 999' }).datos_ocr, 'otro')).toBeNull();

    const conCufe = prefactura('PRE-002', { tieneCufe: true, datos: { ...base.datos, cufe: CUFE, numero_factura: 'FE 1' } });
    const otroConMismoCufe = respuestaEjemplo({}, { cufe: CUFE.toUpperCase(), numero_factura: 'FE 2', nit_emisor: '900' }).datos_ocr;
    expect(buscarDuplicada([conCufe], otroConMismoCufe, 'x')?.motivo).toContain('CUFE');
    expect(evaluarRegistro(entrada(), [base], rubros).errores.join()).toContain('Ya está cargada como PRE-001');
  });

  it('avisa si supera el cupo del rubro o si el servicio no la aprobó sin alertas', () => {
    const grande = respuestaEjemplo({ decision_definitiva: 'SOLICITUD_COORDINADOR' }, { monto_total: 90_000_000 });
    const ev = evaluarRegistro(entrada({ datos: grande.datos_ocr, resultado: grande.resultado_validacion }), [], rubros);
    expect(ev.errores).toEqual([]);
    expect(ev.advertencias.join(' ')).toContain('supera el cupo disponible');
    expect(ev.advertencias.join(' ')).toContain('revisión humana');
  });

  it('presenta cada decisión del servicio con el vocabulario del glosario', () => {
    expect(DECISIONES.NO_APROBADO.etiqueta).toBe('Bloqueo duro');
    expect(DECISIONES.APROBADO_CON_TOPE.etiqueta).toBe('Alerta preventiva');
    expect(DECISIONES.SOLICITUD_COORDINADOR.etiqueta).toBe('Revisión humana');
    expect(DECISIONES.APROBADO.etiqueta).toBe('Sin alertas');
  });

  it('numera las prefacturas de forma correlativa', () => {
    expect(siguienteId([])).toBe('PRE-001');
    expect(siguienteId([prefactura('PRE-001'), prefactura('PRE-007')])).toBe('PRE-008');
  });
});

describe('lectura del PDF', () => {
  it('devuelve base64, tamaño y huella SHA-256', async () => {
    const pdf = await leerPdf(pdfDePrueba('f.pdf', '%PDF-1.4 hola'));
    expect(pdf.base64).toBe(btoa('%PDF-1.4 hola'));
    expect(pdf.tamanoBytes).toBe('%PDF-1.4 hola'.length);
    expect(pdf.sha256).toMatch(/^[0-9a-f]{64}$/);
  });

  it('rechaza un archivo que dice ser PDF pero no lo es', async () => {
    await expect(leerPdf(pdfDePrueba('falso.pdf', 'esto no es un pdf'))).rejects.toThrow('no es un PDF válido');
    await expect(leerPdf(pdfDePrueba('f.txt', '%PDF-1.4'))).rejects.toThrow('PDF');
  });
});

describe('FacturaApiService', () => {
  let http: HttpTestingController;
  let api: FacturaApiService;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    http = TestBed.inject(HttpTestingController);
    api = TestBed.inject(FacturaApiService);
  });
  afterEach(() => http.verify());

  it('envía solo el PDF en base64: la llave de Groq la agrega el proxy', async () => {
    const r = firstValueFrom(api.procesar('JVBERi0='));
    const req = http.expectOne(FACTURA_URL);
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({ pdf_base64: 'JVBERi0=' });
    expect(JSON.stringify(req.request.body)).not.toContain('groq');
    req.flush(respuestaEjemplo());
    expect((await r).resultado_validacion.decision_definitiva).toBe('APROBADO');
  });

  it('traduce los errores del servicio', async () => {
    const casos: [number, object, string][] = [
      [400, { detail: 'Falta el parámetro groq_api_key' }, 'GROQ_API_KEY'],
      [400, { detail: 'PDF Base64 inválido' }, 'no pudo leer el PDF'],
      [500, { detail: 'Error durante el procesamiento OCR: x' }, 'Error durante el procesamiento OCR'],
      [502, { detail: 'No se pudo conectar' }, 'No se pudo llegar'],
      [422, { detail: [{ loc: ['body', 'x'], msg: 'requerido' }] }, 'x: requerido'],
    ];
    for (const [status, cuerpo, esperado] of casos) {
      const r = firstValueFrom(api.procesar('x'));
      http.expectOne(FACTURA_URL).flush(cuerpo, { status, statusText: 'err' });
      await expect(r).rejects.toThrow(esperado);
    }
  });

  it('si llega HTML en vez de JSON pide reiniciar npm start', () => {
    const e = new HttpErrorResponse({ status: 200, statusText: 'OK', url: FACTURA_URL, error: { error: new SyntaxError('x'), text: '<!doctype html>' } });
    expect(mensajeErrorFactura(e)).toContain('Reinicia "npm start"');
  });
});

let bitacora: BitacoraFalsa;

async function preparar(perfil: Perfil, correo = 'pablo@proveedor.co') {
  localStorage.clear();
  sessionStorage.clear();
  bitacora = new BitacoraFalsa();
  TestBed.configureTestingModule({
    providers: [provideRouter([]), provideHttpClient(withInterceptors([bitacoraEnMemoria(bitacora)])), provideHttpClientTesting()],
  });
  TestBed.inject(AuthService).iniciarSesion({ nombre: 'Pablo Ruiz', correo, organizacion: 'Proveedor SAS', perfil });
  await TestBed.inject(DatosIniciales).cargar();
}

describe('PrefacturaStore', () => {
  it('guarda la prefactura, deja la bitácora y no almacena el PDF', async () => {
    await preparar('proveedor');
    const store = TestBed.inject(PrefacturaStore);
    const r = respuestaEjemplo();
    const p = await store.registrar({ rubroCodigo: 'RUB-ALOJ', archivo, datos: r.datos_ocr, resultado: r.resultado_validacion, confirmada: true }, r);

    expect(p).toMatchObject({ id: 'PRE-001', emergenciaId: 'EMG-2026-001', estado: 'PREFACTURA', tieneCufe: false, cargadaPorCorreo: 'pablo@proveedor.co' });
    const guardado = localStorage.getItem(STORAGE_PREFACTURAS)!;
    expect(JSON.parse(guardado)).toHaveLength(1);
    expect(guardado).not.toContain('pdf_base64');
    expect(bitacora.ultima()).toMatchObject({
      tipo_evento: 'PREFACTURA_CARGADA',
      emergencia_id: 'EMG-2026-001',
      datos: { emergenciaId: 'EMG-2026-001', prefacturaId: 'PRE-001', decision: 'APROBADO', rubroCodigo: 'RUB-ALOJ' },
    });
  });

  it('rechaza una duplicada y a quien no puede cargar', async () => {
    await preparar('proveedor');
    const store = TestBed.inject(PrefacturaStore);
    const r = respuestaEjemplo();
    const e = { rubroCodigo: 'RUB-ALOJ', archivo, datos: r.datos_ocr, resultado: r.resultado_validacion, confirmada: true };
    await store.registrar(e, r);
    await expect(store.registrar(e, r)).rejects.toThrow('Ya está cargada');
  });

  it('el Actor y el Auditor no cargan', async () => {
    await preparar('actor');
    const store = TestBed.inject(PrefacturaStore);
    expect(store.puedeCargar()).toBe(false);
    const r = respuestaEjemplo();
    await expect(store.registrar({ rubroCodigo: 'RUB-ALOJ', archivo, datos: r.datos_ocr, resultado: r.resultado_validacion, confirmada: true }, r)).rejects.toThrow('Solo el Proveedor');
  });

  it('el Proveedor ve solo las suyas y el Coordinador ve todas', async () => {
    await preparar('proveedor', 'pablo@proveedor.co');
    const store = TestBed.inject(PrefacturaStore);
    const auth = TestBed.inject(AuthService);
    const r = respuestaEjemplo();
    await store.registrar({ rubroCodigo: 'RUB-ALOJ', archivo, datos: r.datos_ocr, resultado: r.resultado_validacion, confirmada: true }, r);

    auth.iniciarSesion({ nombre: 'Otra Empresa', correo: 'otra@proveedor.co', organizacion: 'Otra SAS', perfil: 'proveedor' });
    expect(store.deLaEmergencia()).toHaveLength(0);
    auth.iniciarSesion({ nombre: 'Ana Gómez', correo: 'ana@ungrd.gov.co', organizacion: 'UNGRD', perfil: 'coordinador' });
    expect(store.deLaEmergencia()).toHaveLength(1);
  });
});

describe('Pantalla Prefacturas', () => {
  async function subir(fixture: ReturnType<typeof TestBed.createComponent<FacturasPage>>, file: File): Promise<void> {
    const input = (fixture.nativeElement as HTMLElement).querySelector<HTMLInputElement>('#f-pdf')!;
    Object.defineProperty(input, 'files', { value: [file], configurable: true });
    input.dispatchEvent(new Event('change'));
    await vi.waitFor(() => expect((fixture.nativeElement as HTMLElement).textContent).toContain(file.name));
  }

  function elegirRubro(html: HTMLElement, codigo: string): void {
    const s = html.querySelector<HTMLSelectElement>('#f-rubro')!;
    s.value = codigo;
    s.dispatchEvent(new Event('change'));
  }

  it('el proveedor sube el PDF, ve la decisión, confirma y guarda la prefactura', async () => {
    await preparar('proveedor');
    const fixture = TestBed.createComponent(FacturasPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    const http = TestBed.inject(HttpTestingController);

    expect(html.textContent).toContain('Esto es una prefactura, no una factura');
    expect(html.querySelector('.guia')?.textContent).toContain('Elige el PDF');
    const procesar = () => [...html.querySelectorAll('button')].find((b) => b.textContent?.includes('Procesar prefactura'))!;
    expect(procesar().disabled).toBe(true);

    await subir(fixture, pdfDePrueba());
    elegirRubro(html, 'RUB-ALOJ');
    await fixture.whenStable();
    expect(procesar().disabled).toBe(false);
    procesar().click();

    const req = http.expectOne(FACTURA_URL);
    expect(req.request.body.pdf_base64).toBe(btoa('%PDF-1.4 factura de prueba'));
    req.flush(respuestaEjemplo({ decision_definitiva: 'APROBADO_CON_TOPE', sobrecosto_pct: 12.5, monto_aprobado_cop: 7_000_000 }));
    await fixture.whenStable();

    expect(html.textContent).toContain('Lo que leyó el servicio');
    expect(html.textContent).toContain('Alerta preventiva');
    expect(html.textContent).toContain('800045276-1');
    expect(html.textContent).toContain('No trae CUFE');
    expect(html.textContent).toContain('12.5 %');
    const guardar = [...html.querySelectorAll('button')].find((b) => b.textContent?.includes('Guardar prefactura'))!;
    expect(guardar.disabled).toBe(true); // falta confirmar

    html.querySelector<HTMLInputElement>('#f-confirmada')!.click();
    await fixture.whenStable();
    expect(guardar.disabled).toBe(false);
    html.querySelector('.card form')!.dispatchEvent(new Event('submit'));

    const store = TestBed.inject(PrefacturaStore);
    await vi.waitFor(() => expect(store.deLaEmergencia()).toHaveLength(1));
    await fixture.whenStable();
    expect(html.querySelector('.resultado')?.textContent).toContain('PRE-001');
    expect(html.querySelector('[data-prefactura="PRE-001"]')?.textContent).toContain('Prefactura');
    expect(html.querySelector('[data-prefactura="PRE-001"]')?.textContent).toContain('FE 107');
    flushBolsaTotal(http);
    http.verify();
  });

  it('muestra el error del servicio y no deja avanzar', async () => {
    await preparar('proveedor');
    const fixture = TestBed.createComponent(FacturasPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    await subir(fixture, pdfDePrueba());
    elegirRubro(html, 'RUB-ALOJ');
    await fixture.whenStable();
    [...html.querySelectorAll('button')].find((b) => b.textContent?.includes('Procesar prefactura'))!.click();
    TestBed.inject(HttpTestingController).expectOne(FACTURA_URL).flush({ detail: 'Falta el parámetro groq_api_key' }, { status: 400, statusText: 'Bad Request' });
    await fixture.whenStable();
    expect(html.querySelector('[role="alert"]')?.textContent).toContain('GROQ_API_KEY');
    expect(html.textContent).not.toContain('Lo que leyó el servicio');
  });

  it('rechaza un archivo que no es PDF sin llamar al servicio', async () => {
    await preparar('proveedor');
    const fixture = TestBed.createComponent(FacturasPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    const input = html.querySelector<HTMLInputElement>('#f-pdf')!;
    Object.defineProperty(input, 'files', { value: [pdfDePrueba('nota.txt', 'hola')], configurable: true });
    input.dispatchEvent(new Event('change'));
    await vi.waitFor(() => expect(html.querySelector('[role="alert"]')).not.toBeNull());
    expect(html.querySelector('[role="alert"]')?.textContent).toContain('PDF');
    TestBed.inject(HttpTestingController).expectNone(FACTURA_URL);
  });

  it('el Auditor solo consulta', async () => {
    await preparar('auditor');
    const fixture = TestBed.createComponent(FacturasPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    expect(html.querySelector('#f-pdf')).toBeNull();
    expect(html.textContent).toContain('Solo el Proveedor o el Coordinador cargan prefacturas');
  });
});
