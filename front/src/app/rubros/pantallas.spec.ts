import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthService } from '../auth/auth.service';
import { Perfil } from '../auth/perfiles';
import { BitacoraService } from '../bitacora/bitacora.service';
import { DatosIniciales } from '../datos-iniciales';
import { EmergenciasPage } from '../emergencias/emergencias.page';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { listadoInundacion, procesoInundacion } from '../emergencias/proceso.fixture';
import { RubrosPage } from './rubros.page';
import { RubrosStore } from './rubros.store';

const MOTIVO = 'Ajuste aprobado en comité de emergencia';

async function preparar(perfil: Perfil) {
  localStorage.clear();
  sessionStorage.clear();
  TestBed.configureTestingModule({
    providers: [provideRouter([{ path: 'rubros', component: RubrosPage }]), provideHttpClient(), provideHttpClientTesting()],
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

describe('Pantalla Rubros y topes', () => {
  it('el Auditor ve la configuración en solo lectura con estados e indicador amarillo', async () => {
    await preparar('auditor');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;

    expect(html.textContent).toContain('Agua y saneamiento');
    expect(html.textContent).toContain('Solo lectura');
    expect(html.textContent).not.toContain('Asociar rubro');
    // AGUA usa 94,4 % de su tope: amarillo, todavía DENTRO_DEL_TOPE.
    const filaAgua = [...html.querySelectorAll('tbody tr')].find((tr) => tr.textContent?.includes('RUB-AGUA'))!;
    expect(filaAgua.classList).toContain('fila-cerca');
    expect(filaAgua.querySelector('.barra-uso')!.getAttribute('data-nivel')).toBe('cerca');
    expect(filaAgua.textContent).toContain('DENTRO_DEL_TOPE');
  });

  it('el Coordinador anula un compromiso y los rubros pasan a SOBRE_TOPE con incrementos bloqueados', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;

    html.querySelector<HTMLButtonElement>('[aria-label="Anular COMP-003"]')!.click();
    await fixture.whenStable();
    escribir(html, '#c-motivo', 'El cooperante retiró su aporte');
    await fixture.whenStable();
    expect(html.querySelector('.alert-warning')?.textContent).toContain('RUB-AGUA quedará SOBRE TOPE');
    boton(html, 'Confirmar').click();
    await vi.waitFor(() => expect(TestBed.inject(RubrosStore).resumen()!.rubrosSobreTope).toBe(2));
    await fixture.whenStable();

    const filaAgua = [...html.querySelectorAll('tbody tr')].find((tr) => tr.textContent?.includes('RUB-AGUA'))!;
    expect(filaAgua.classList).toContain('fila-sobre-tope');
    expect(filaAgua.textContent).toContain('SOBRE_TOPE');
    expect(filaAgua.textContent).toContain('Incrementos bloqueados');
  });

  it('pasar de 100 % muestra la excepción y exige justificación y confirmación', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;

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
    expect(TestBed.inject(BitacoraService).entradas().at(-1)!.tipo).toBe('EXCEPCION_100_REGISTRADA');
  });
});

describe('Buscador de emergencias en Rubros y topes', () => {
  it('el Coordinador busca por descripción y fechas, vincula el registro y queda listo para configurar sus rubros', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    const http = TestBed.inject(HttpTestingController);

    expect(html.querySelector('app-buscador-emergencias')).not.toBeNull();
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
    expect(html.textContent).toContain('FIDUCIARIA LA PREVISORA');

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
    // Sigue en la misma pantalla, con el registro seleccionado y sin rubros todavía.
    expect(store.seleccionada()!.id).toBe(e.id);
    expect(html.textContent).toContain('Trabajando sobre');
    expect(html.querySelector<HTMLSelectElement>('#sel-emergencia')!.value).toBe(e.id);
    expect(html.textContent).toContain('Esta emergencia aún no tiene rubros asociados');
    http.verify();
  });

  it('un registro ya vinculado aparece marcado y se puede usar sin vincularlo otra vez', async () => {
    await preparar('coordinador');
    const store = TestBed.inject(EmergenciasStore);
    await store.vincular(procesoInundacion(), null, { texto: 'inundacion', fechaDesde: null, fechaHasta: null }, {
      nombre: 'Inundación Dosquebradas 2026',
      tipo: 'INUNDACION',
      justificacion: 'Mitigación por inundación en el marco del PAE',
    });
    store.seleccionar('EMG-2026-001');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;

    escribir(html, '#b-texto', 'inundacion');
    html.querySelector('app-buscador-emergencias form')!.dispatchEvent(new Event('submit'));
    TestBed.inject(HttpTestingController).expectOne((r) => r.url === '/api/emergencia/procesos').flush(listadoInundacion());
    await fixture.whenStable();

    expect(html.querySelector('[aria-label="Vincular secop_ii:CO1.REQ.11430005"]')).toBeNull();
    html.querySelector<HTMLButtonElement>('[aria-label="Usar secop_ii:CO1.REQ.11430005"]')!.click();
    await fixture.whenStable();
    expect(store.seleccionada()!.id).toBe('secop_ii:CO1.REQ.11430005');
    expect(store.emergencias()).toHaveLength(2);
  });

  it('no llama a la API si la descripción es muy corta', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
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
    expect((fixture.nativeElement as HTMLElement).querySelector('#b-texto')).toBeNull();
  });
});

describe('Pantalla Emergencias', () => {
  it('solo consulta las emergencias vinculadas y no tiene buscador', async () => {
    await preparar('coordinador');
    const fixture = TestBed.createComponent(EmergenciasPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;
    expect(html.querySelector('#b-texto')).toBeNull();
    expect(html.textContent).toContain('Rubros y topes');
    expect(html.textContent).toContain('Sismo del 10 de agosto de 2026');
  });
});
describe('Rubros y topes de un registro vinculado', () => {
  it('muestra el registro de la API y propone el rubro sugerido al asociar', async () => {
    await preparar('coordinador');
    await TestBed.inject(EmergenciasStore).vincular(procesoInundacion(), null, { texto: 'inundacion', fechaDesde: null, fechaHasta: null }, {
      nombre: 'Inundación Dosquebradas 2026',
      tipo: 'INUNDACION',
      justificacion: 'Mitigación por inundación en el marco del PAE',
    });
    const fixture = TestBed.createComponent(RubrosPage);
    await fixture.whenStable();
    const html = fixture.nativeElement as HTMLElement;

    expect(html.textContent).toContain('secop_ii:CO1.REQ.11430005');
    expect(html.textContent).toContain('La API sugiere');
    boton(html, 'Asociar rubro').click();
    await fixture.whenStable();
    expect(html.querySelector<HTMLSelectElement>('#l-codigo')!.value).toBe('RUB-ALOJ');
  });
});