import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter, withComponentInputBinding } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { routes } from './app.routes';
import { AuthService, Usuario } from './auth/auth.service';
import { CromaKeyService } from './croma/croma-key.service';
import { menuPara } from './layout/menu';

const coordinadora: Usuario = {
  nombre: 'Ana Gómez',
  correo: 'ana@ungrd.gov.co',
  organizacion: 'UNGRD',
  perfil: 'coordinador',
};

function boton(html: HTMLElement, texto: string): HTMLButtonElement {
  const b = [...html.querySelectorAll('button')].find((x) => x.textContent?.includes(texto));
  if (!b) throw new Error(`No hay botón "${texto}"`);
  return b;
}

describe('Marco de la aplicación', () => {
  let harness: RouterTestingHarness;
  let auth: AuthService;

  beforeEach(async () => {
    sessionStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideRouter(routes, withComponentInputBinding()),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
    auth = TestBed.inject(AuthService);
    harness = await RouterTestingHarness.create();
  });

  it('sin sesión redirige al ingreso', async () => {
    await harness.navigateByUrl('/panel');
    expect(TestBed.inject(Router).url).toBe('/login');
    expect(harness.routeNativeElement?.textContent).toContain('Ingresar');
  });

  it('el ingreso crea la sesión con el perfil elegido y abre el panel', async () => {
    await harness.navigateByUrl('/login');
    const html = harness.routeNativeElement!;

    const escribir = (id: string, valor: string) => {
      const input = html.querySelector<HTMLInputElement>(`#${id}`)!;
      input.value = valor;
      input.dispatchEvent(new Event('input'));
    };
    escribir('l-nombre', 'Luis Pérez');
    escribir('l-correo', 'luis@alcaldia.gov.co');
    const actor = [...html.querySelectorAll('label.opcion-perfil')]
      .find((l) => l.querySelector('strong')?.textContent === 'Actor')!
      .querySelector<HTMLInputElement>('input[type="radio"]')!;
    actor.click();
    html.querySelector('form')!.dispatchEvent(new Event('submit'));
    await harness.fixture.whenStable();

    expect(auth.usuario()).toEqual({
      nombre: 'Luis Pérez',
      correo: 'luis@alcaldia.gov.co',
      organizacion: 'Sin organización',
      perfil: 'actor',
    });
    expect(TestBed.inject(Router).url).toBe('/panel');
  });

  it('no deja ingresar sin nombre ni correo válido', async () => {
    await harness.navigateByUrl('/login');
    const html = harness.routeNativeElement!;
    html.querySelector('form')!.dispatchEvent(new Event('submit'));
    await harness.fixture.whenStable();

    expect(auth.usuario()).toBeNull();
    expect(html.querySelectorAll('.is-invalid').length).toBe(2);
  });

  it('muestra el menú según el perfil', async () => {
    auth.iniciarSesion({ ...coordinadora, perfil: 'proveedor' });
    await harness.navigateByUrl('/panel');
    const menu = harness.fixture.nativeElement.querySelector('.sidebar-nav') as HTMLElement;

    expect(menu.textContent).toContain('Proveedores');
    expect(menu.textContent).toContain('Facturas y recibidos');
    expect(menu.textContent).not.toContain('Rubros y topes');
    expect(menu.textContent).not.toContain('Revisión humana');
  });

  it('no deja entrar por URL a un módulo fuera del perfil', async () => {
    auth.iniciarSesion({ ...coordinadora, perfil: 'proveedor' });
    await harness.navigateByUrl('/rubros');
    expect(TestBed.inject(Router).url).toBe('/panel');
  });

  it('un módulo en construcción explica sus validaciones', async () => {
    auth.iniciarSesion(coordinadora);
    await harness.navigateByUrl('/asignaciones');
    const texto = harness.routeNativeElement!.textContent;

    expect(texto).toContain('En construcción');
    expect(texto).toContain('Pieza 4 del reto');
    expect(texto).toContain('No supera el cupo disponible del rubro');
  });

  it('cerrar sesión borra la sesión y la llave de Croma y vuelve al ingreso', async () => {
    auth.iniciarSesion(coordinadora);
    TestBed.inject(CromaKeyService).guardar('croma_live_abc123');
    await harness.navigateByUrl('/panel');
    const html = harness.fixture.nativeElement as HTMLElement;

    expect(html.querySelector('.avatar')?.textContent).toBe('AG');
    html.querySelector<HTMLButtonElement>('.btn-usuario')!.click();
    await harness.fixture.whenStable();
    boton(html, 'Cerrar sesión').click();
    await harness.fixture.whenStable();

    expect(auth.usuario()).toBeNull();
    expect(sessionStorage.getItem('govtech_sesion')).toBeNull();
    expect(sessionStorage.getItem('croma_api_key')).toBeNull();
    expect(TestBed.inject(Router).url).toBe('/login');
  });

  it('explorar empresas sigue consultando Croma dentro del marco', async () => {
    auth.iniciarSesion(coordinadora);
    await harness.navigateByUrl('/empresas');
    const req = TestBed.inject(HttpTestingController).expectOne(
      '/croma/co/supersociedades/companies-search/v1',
    );
    expect(req.request.method).toBe('POST');
    req.flush({ data: { as_of: null, results: [], count: 0, page: 1, per_page: 20, total: 0, total_is_exact: true, total_pages: 0 } });
  });
});

describe('menuPara', () => {
  it('el coordinador ve todos los módulos y el auditor no ve asignaciones', () => {
    const rutas = (p: Parameters<typeof menuPara>[0]) => menuPara(p).flatMap((s) => s.items.map((i) => i.ruta));
    expect(rutas('coordinador')).toContain('revision');
    expect(rutas('auditor')).toContain('bitacora');
    expect(rutas('auditor')).not.toContain('asignaciones');
  });
});
