import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthService } from '../auth/auth.service';
import { Perfil } from '../auth/perfiles';
import { BitacoraFalsa, bitacoraEnMemoria } from '../bitacora/bitacora.testing';
import { DatosIniciales } from '../datos-iniciales';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { listadoInundacion, procesoInundacion } from '../emergencias/proceso.fixture';
import { flushBolsaTotal } from '../actores/actores.testing';
import { CatalogoPage } from './catalogo.page';
import { RubrosPage } from './rubros.page';
import { RubrosStore } from './rubros.store';

const MOTIVO = 'Ajuste aprobado en comité de emergencia';

let bitacora: BitacoraFalsa;

async function preparar(perfil: Perfil) {
  localStorage.clear();
  sessionStorage.clear();
  bitacora = new BitacoraFalsa();
  TestBed.configureTestingModule({
    providers: [
      provideRouter([{ path: 'rubros', component: RubrosPage }]),
      provideHttpClient(withInterceptors([bitacoraEnMemoria(bitacora)])),
      provideHttpClientTesting(),
    ],
  });
  TestBed.inject(AuthService).iniciarSesion({ nombre: 'Ana Gómez', correo: 'ana@ungrd.gov.co', organizacion: 'UNGRD', perfil });
  await TestBed.inject(DatosIniciales).cargar();
}

function boton(html: HTMLElement, texto: string): HTMLButtonElement {
  const b = [...html.querySelectorAll('button')].find((x) => x.textContent?.includes(texto));
  if (!b) throw new Error(`No hay botón "${texto}"`);
  return b;
}

function escribir(html: HTMLElement, selector: string, valor: string): void {
  const el = html.querySelector<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>(selector);
  if (!el) throw new Error(`No hay campo ${selector}`);
  el.value = valor;
  el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? 'change' : 'input'));
}

function marcar(html: HTMLElement, selector: string): void {
  html.querySelector<HTMLInputElement>(selector)!.click();
}

type Fixture = ReturnType<typeof TestBed.createComponent<RubrosPage>>;

async function irAPaso(fixture: Fixture, n: number): Promise<void> {
  (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>(`[aria-label^="Paso ${n}:"]`)!.click();
  await fixture.whenStable();
}

function pasoActual(html: HTMLElement): string | null {
  return html.querySelector('[aria-current="step"]')?.getAttribute('aria-label') ?? null;
}

const VINCULO = {
  nombre: 'Inundación Dosquebradas 2026',
  tipo: 'INUNDACION' as const,
  justificacion: 'Mitigación por inundación en el marco del PAE municipal',
};

describe('Asistente de Rubros y topes', () => {
  it('abre en el primer paso pendiente: con todo listo va a la revisión', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    expect(pasoActual(html)).toBe('Paso 4: Revisión');
    expect(html.querySelectorAll('.paso-boton.hecho')).toHaveLength(4);
    expect(html.querySelector('.barra-contexto')?.textContent).toContain('Sismo del 10 de agosto de 2026');
    expect(html.querySelector('.resumen-frase')?.textContent).toContain('$ 500.000 M');
    expect(html.querySelector('.resumen-frase')?.textContent).toContain('90 %');
  });

  it('guía de punta a punta: fondos, asociar un rubro y qué hacer después', async () => {
    await preparar('coordinador');
    await TestBed.inject(EmergenciasStore).vincular(procesoInundacion(), null, { texto: 'inundacion', fechaDesde: null, fechaHasta: null }, VINCULO);
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    const store = TestBed.inject(RubrosStore);

    // Sin fondos: abre en el paso 2 y dice qué hacer.
    expect(pasoActual(html)).toBe('Paso 2: Fondos');
    expect(html.querySelector('.guia')?.textContent).toContain('Registra un compromiso');

    boton(html, 'Registrar compromiso').click();
    await fixture.whenStable();
    escribir(html, '#c-aportante', 'Municipio de Dosquebradas (demo)');
    escribir(html, '#c-monto', '1000000000');
    escribir(html, '#c-motivo', 'Compromiso del municipio para la mitigación');
    await fixture.whenStable();
    boton(html, 'Confirmar').click();
    await vi.waitFor(() => expect(store.compromisos()).toHaveLength(1));
    await fixture.whenStable();
    expect(html.querySelector('.resultado')?.textContent).toContain('registrado como PRESENTADO');
    expect(html.querySelector('.guia')?.textContent).toContain('Verifica un compromiso PRESENTADO');
    expect(html.querySelector('tr.fila-resaltada')?.getAttribute('data-compromiso')).toBe('COMP-001');

    html.querySelector<HTMLButtonElement>('[aria-label="Verificar COMP-001"]')!.click();
    await fixture.whenStable();
    escribir(html, '#c-motivo', 'Certificado de disponibilidad revisado');
    await fixture.whenStable();
    boton(html, 'Confirmar').click();
    await vi.waitFor(() => expect(store.resumen()!.bolsaTotal).toBe(1_000_000_000));
    await fixture.whenStable();
    expect(html.querySelector('.resultado')?.textContent).toContain('La bolsa ahora es');

    // El resultado ofrece el siguiente paso.
    boton(html, 'Continuar a repartir en rubros').click();
    await fixture.whenStable();
    expect(pasoActual(html)).toBe('Paso 3: Rubros');
    expect(html.querySelector('.guia')?.textContent).toContain('Asocia un rubro');

    boton(html, 'Asociar rubro').click();
    await fixture.whenStable();
    expect(html.querySelector<HTMLSelectElement>('#l-codigo')!.value).toBe('RUB-ALOJ'); // el que sugiere la API
    escribir(html, '#l-pct', '50');
    escribir(html, '#l-motivo', MOTIVO);
    await fixture.whenStable();
    boton(html, 'Confirmar').click();
    await vi.waitFor(() => expect(store.rubros()).toHaveLength(1));
    await fixture.whenStable();

    // No queda perdido: sigue en el paso 3, con el resultado, el rubro resaltado y qué sigue.
    expect(pasoActual(html)).toBe('Paso 3: Rubros');
    const resultado = html.querySelector('.resultado')!.textContent!;
    expect(resultado).toContain('quedó asociado');
    expect(resultado).toContain('Queda 50 % sin repartir');
    expect(html.querySelector('.rubro-item.resaltado')?.getAttribute('data-codigo')).toBe('RUB-ALOJ');
    expect(boton(html, 'Asociar otro rubro')).toBeTruthy();
    boton(html, 'Ir a la revisión').click();
    await fixture.whenStable();
    expect(pasoActual(html)).toBe('Paso 4: Revisión');
    expect(html.querySelectorAll('.paso-boton.hecho').length).toBeGreaterThanOrEqual(3);
  });

  it('el Auditor revisa en solo lectura, con estados e indicador amarillo', async () => {
    await preparar('auditor');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;

    expect(pasoActual(html)).toBe('Paso 4: Revisión');
    // AGUA usa 94,4 % de su tope: amarillo, todavía DENTRO_DEL_TOPE.
    const agua = html.querySelector('.rubro-item[data-codigo="RUB-AGUA"]')!;
    expect(agua.classList).toContain('cerca');
    expect(agua.getAttribute('data-estado')).toBe('DENTRO_DEL_TOPE');
    expect(agua.querySelector('.barra-uso')!.getAttribute('data-nivel')).toBe('cerca');
    expect(agua.textContent).toContain('Cerca del tope');
    expect(html.querySelector('[aria-label^="Modificar"]')).toBeNull();

    await irAPaso(fixture, 3);
    expect(html.textContent).toContain('Solo lectura');
    expect(html.textContent).not.toContain('Asociar rubro');
  });

  it('anular un compromiso avisa los rubros sobre el tope y lleva a revisarlos', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    await irAPaso(fixture, 2);

    html.querySelector<HTMLButtonElement>('[aria-label="Anular COMP-003"]')!.click();
    await fixture.whenStable();
    escribir(html, '#c-motivo', 'El cooperante retiró su aporte');
    await fixture.whenStable();
    expect(html.querySelector('.modal .alert-warning')?.textContent).toContain('RUB-AGUA quedará SOBRE TOPE');
    boton(html, 'Confirmar').click();
    await vi.waitFor(() => expect(TestBed.inject(RubrosStore).resumen()!.rubrosSobreTope).toBe(2));
    await fixture.whenStable();

    expect(html.querySelector('.resultado')?.textContent).toContain('2 rubro(s) quedaron sobre el tope');
    expect(html.querySelector('.barra-contexto')?.textContent).toContain('2 sobre el tope');
    boton(html, 'Revisar rubros sobre el tope').click();
    await fixture.whenStable();
    expect(pasoActual(html)).toBe('Paso 3: Rubros');
    const agua = html.querySelector('.rubro-item[data-codigo="RUB-AGUA"]')!;
    expect(agua.classList).toContain('sobre');
    expect(agua.getAttribute('data-estado')).toBe('SOBRE_TOPE');
    expect(agua.textContent).toContain('Incrementos bloqueados');
  });

  it('pasar de 100 % muestra la excepción y exige justificación y confirmación', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    await irAPaso(fixture, 3);

    boton(html, 'Asociar rubro').click();
    await fixture.whenStable();
    escribir(html, '#l-codigo', 'RUB-GEN');
    escribir(html, '#l-pct', '20');
    escribir(html, '#l-motivo', MOTIVO);
    await fixture.whenStable();
    expect(html.querySelector('.excepcion')).not.toBeNull();
    expect(boton(html, 'Confirmar').disabled).toBe(true);

    marcar(html, '#l-exc');
    await fixture.whenStable();
    escribir(html, '#l-exc-just', 'Réplica del 20 de agosto amplía la demanda de albergues');
    await fixture.whenStable();
    expect(boton(html, 'Confirmar').disabled).toBe(true); // falta la confirmación
    marcar(html, '#l-exc-conf');
    await fixture.whenStable();
    expect(boton(html, 'Confirmar').disabled).toBe(false);
    boton(html, 'Confirmar').click();

    await vi.waitFor(() => expect(TestBed.inject(RubrosStore).resumen()!.superaCien).toBe(true));
    await fixture.whenStable();
    expect(html.textContent).toContain('Excepción vigente');
    expect(bitacora.ultima()!.tipo_evento).toBe('EXCEPCION_100_REGISTRADA');
  });
});

describe('Paso 1: buscar y vincular el registro de la API', () => {
  it('busca por descripción y fechas, vincula y pasa solo al paso 2', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    const http = TestBed.inject(HttpTestingController);

    await irAPaso(fixture, 1);
    boton(html, 'Buscar otro registro').click();
    await fixture.whenStable();
    escribir(html, '#b-texto', 'inundacion');
    escribir(html, '#b-desde', '2026-11-01');
    escribir(html, '#b-hasta', '2026-11-30');
    html.querySelector('app-buscador-emergencias form')!.dispatchEvent(new Event('submit'));
    const req = http.expectOne((r) => r.url === '/api/emergencia/procesos');
    expect(req.request.params.get('busqueda')).toBe('inundacion');
    expect(req.request.params.get('fecha_desde')).toBe('2026-11-01');
    expect(req.request.params.get('fecha_hasta')).toBe('2026-11-30');
    req.flush(listadoInundacion());
    await fixture.whenStable();

    expect(html.textContent).toContain('1 registros encontrados');
    expect(html.textContent).toContain('no es una confirmación oficial');

    html.querySelector<HTMLButtonElement>('[aria-label="Vincular secop_ii:CO1.REQ.11430005"]')!.click();
    await fixture.whenStable();
    expect(html.querySelector<HTMLSelectElement>('#v-tipo')!.value).toBe('INUNDACION');
    escribir(html, '#v-just', 'Mitigación por inundación en el marco del PAE municipal');
    await fixture.whenStable();
    html.querySelector<HTMLFormElement>('.modal form')!.dispatchEvent(new Event('submit'));

    const store = TestBed.inject(EmergenciasStore);
    await vi.waitFor(() => expect(store.vinculada('secop_ii:CO1.REQ.11430005')).toBeTruthy());
    await fixture.whenStable();
    const e = store.vinculada('secop_ii:CO1.REQ.11430005')!;
    expect(e).toMatchObject({ origen: 'API_PROCESOS', criterios: { texto: 'inundacion', fechaDesde: '2026-11-01', fechaHasta: '2026-11-30' } });
    expect(e.registroApi?.asOf).toBe('2026-12-12T10:08:31.575Z');
    expect(store.seleccionada()!.id).toBe(e.id);
    expect(pasoActual(html)).toBe('Paso 2: Fondos');
    expect(html.querySelector('.resultado')?.textContent).toContain('Trabajando sobre');
    expect(html.querySelector('.barra-contexto')?.textContent).toContain(e.nombre.slice(0, 20));
    flushBolsaTotal(http);
    http.verify();
  });

  it('un registro ya vinculado aparece marcado y se puede usar sin vincularlo otra vez', async () => {
    await preparar('coordinador');
    const store = TestBed.inject(EmergenciasStore);
    await store.vincular(procesoInundacion(), null, { texto: 'inundacion', fechaDesde: null, fechaHasta: null }, VINCULO);
    store.seleccionar('EMG-2026-001');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;

    await irAPaso(fixture, 1);
    boton(html, 'Buscar otro registro').click();
    await fixture.whenStable();
    escribir(html, '#b-texto', 'inundacion');
    html.querySelector('app-buscador-emergencias form')!.dispatchEvent(new Event('submit'));
    TestBed.inject(HttpTestingController).expectOne((r) => r.url === '/api/emergencia/procesos').flush(listadoInundacion());
    await fixture.whenStable();

    expect(html.querySelector('[aria-label="Vincular secop_ii:CO1.REQ.11430005"]')).toBeNull();
    html.querySelector<HTMLButtonElement>('[aria-label="Usar secop_ii:CO1.REQ.11430005"]')!.click();
    await fixture.whenStable();
    expect(store.seleccionada()!.id).toBe('secop_ii:CO1.REQ.11430005');
    expect(store.emergencias()).toHaveLength(2);
    expect(pasoActual(html)).toBe('Paso 2: Fondos');
  });

  it('no llama a la API si la descripción es muy corta', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    await irAPaso(fixture, 1);
    boton(html, 'Buscar otro registro').click();
    await fixture.whenStable();
    escribir(html, '#b-texto', 'in');
    html.querySelector('app-buscador-emergencias form')!.dispatchEvent(new Event('submit'));
    await fixture.whenStable();
    TestBed.inject(HttpTestingController).expectNone((r) => r.url === '/api/emergencia/procesos');
    expect(html.querySelector('app-buscador-emergencias .lista-errores')?.textContent).toContain('descripción');
  });

  it('el Auditor no ve el buscador', async () => {
    await preparar('auditor');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    await irAPaso(fixture, 1);
    expect((fixture.nativeElement as HTMLElement).querySelector('#b-texto')).toBeNull();
  });

  it('muestra el registro de la API con el rubro sugerido', async () => {
    await preparar('coordinador');
    await TestBed.inject(EmergenciasStore).vincular(procesoInundacion(), null, { texto: 'inundacion', fechaDesde: null, fechaHasta: null }, VINCULO);
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    await irAPaso(fixture, 1);
    expect(html.textContent).toContain('secop_ii:CO1.REQ.11430005');
    expect(html.textContent).toContain('La API sugiere');
  });
});

describe('Sección Catálogo de rubros', () => {
  it('muestra el catálogo global en su propia página, sin botón de asociar', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(CatalogoPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    expect(html.textContent).toContain('Catálogo de rubros');
    expect(html.textContent).toContain('RUB-AGUA');
    expect(html.textContent).toContain('Nuevo rubro');
    expect(html.querySelector('[aria-label^="Asociar "]')).toBeNull();
  });

  it('Rubros y topes ya no incluye el catálogo y enlaza a su sección', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    await irAPaso(fixture, 3);
    expect(html.querySelector('app-catalogo-card')).toBeNull();
    expect(html.querySelector('a[href="/catalogo-rubros"]')).not.toBeNull();
  });
});
describe('Historial de Rubros y topes desde la Bitácora del servidor', () => {
  it('la revisión muestra los últimos cambios de la emergencia leídos del servidor', async () => {
    await preparar('coordinador');
    bitacora.anexar({ tipo_evento: 'RUBRO_MODIFICADO', responsable: 'Otra persona · Coordinador', resumen: 'Cambio de otra emergencia', emergencia_id: 'OTRA' });
    const fixture = TestBed.createComponent(RubrosPage);
    const html = fixture.nativeElement as HTMLElement;
    await vi.waitFor(async () => {
      await fixture.whenStable();
      expect(html.textContent).toContain('Cargó datos de demostración');
    });
    expect(html.textContent).not.toContain('Cambio de otra emergencia');
    expect(html.textContent).toContain('Sistema · sistema');
  });
});
