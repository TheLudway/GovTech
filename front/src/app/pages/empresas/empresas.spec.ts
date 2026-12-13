import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { EmpresasPage } from './empresas';
import { cromaAuthInterceptor } from '../../croma/croma-auth.interceptor';
import { normalizarLlave } from '../../croma/croma-key.service';
import { Empresa, PaginaCroma } from '../../croma/empresa.model';

const URL = '/croma/co/supersociedades/companies-search/v1';

function pagina(page: number, extra: Partial<PaginaCroma<Empresa>> = {}): PaginaCroma<Empresa> {
  return {
    as_of: '2026-01-01T00:00:00Z',
    results: [
      {
        id: `f-${page}`,
        filing_id: null,
        document_number: '900123456',
        name: `EMPRESA PAGINA ${page}`,
        fiscal_year: 2024,
        cutoff_date: '2024-12-31',
        ciiu_code: '4220',
        sector: null,
        macrosector: 'construccion',
        department: 'ANTIOQUIA',
        city: 'MEDELLIN',
        supervision_status: 'VIGILANCIA',
        revenue: 1500000,
        net_income: 1000,
        total_assets: 2000,
      },
    ],
    count: 1,
    page,
    per_page: 20,
    total: 45,
    total_is_exact: true,
    total_pages: 3,
    ...extra,
  };
}

describe('EmpresasPage', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    sessionStorage.clear();
    await TestBed.configureTestingModule({
      imports: [EmpresasPage],
      providers: [
        provideHttpClient(withInterceptors([cromaAuthInterceptor])),
        provideHttpClientTesting(),
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('carga la primera página por POST y muestra los resultados', async () => {
    const fixture = TestBed.createComponent(EmpresasPage);
    const req = http.expectOne(URL);
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({ macrosector: 'any', per_page: 20, page: 1 });
    req.flush({ data: pagina(1) });
    await fixture.whenStable();

    const html = fixture.nativeElement as HTMLElement;
    expect(html.textContent).toContain('EMPRESA PAGINA 1');
    expect(html.textContent).toContain('Página 1 de 3');
  });

  it('pide la siguiente página con los filtros del formulario', async () => {
    const fixture = TestBed.createComponent(EmpresasPage);
    http.expectOne(URL).flush({ data: pagina(1) });
    await fixture.whenStable();

    const html = fixture.nativeElement as HTMLElement;
    const query = html.querySelector<HTMLInputElement>('input[formcontrolname="query"]')!;
    query.value = '  constructora ';
    query.dispatchEvent(new Event('input'));

    const siguiente = [...html.querySelectorAll('button')].find((b) =>
      b.textContent?.includes('Siguiente'),
    )!;
    siguiente.click();

    const req = http.expectOne(URL);
    expect(req.request.body).toEqual({
      query: 'constructora',
      macrosector: 'any',
      per_page: 20,
      page: 2,
    });
    req.flush({ data: pagina(2) });
    await fixture.whenStable();
    expect(html.textContent).toContain('EMPRESA PAGINA 2');
  });

  it('deshabilita "Siguiente" en la última página exacta', async () => {
    const fixture = TestBed.createComponent(EmpresasPage);
    http.expectOne(URL).flush({ data: pagina(3) });
    await fixture.whenStable();

    const html = fixture.nativeElement as HTMLElement;
    const siguiente = [...html.querySelectorAll('button')].find((b) =>
      b.textContent?.includes('Siguiente'),
    )!;
    expect(siguiente.disabled).toBe(true);
  });

  it('sin llave en la interfaz no manda Authorization (la pone el proxy desde .env)', () => {
    TestBed.createComponent(EmpresasPage);
    const req = http.expectOne(URL);
    expect(req.request.headers.has('Authorization')).toBe(false);
    req.flush({ data: pagina(1) });
  });

  it('usa la llave ingresada en el campo, la enmascara y la guarda en sessionStorage', async () => {
    const fixture = TestBed.createComponent(EmpresasPage);
    http.expectOne(URL).flush({ data: pagina(1) });
    await fixture.whenStable();

    const html = fixture.nativeElement as HTMLElement;
    const input = html.querySelector<HTMLInputElement>('input[aria-label="CROMA_API_KEY"]')!;
    expect(input.type).toBe('password');
    input.value = '  croma_live_abcdefghij1234  ';
    input.dispatchEvent(new Event('input'));
    await fixture.whenStable();

    input.form!.dispatchEvent(new Event('submit'));

    const req = http.expectOne(URL);
    expect(req.request.headers.get('Authorization')).toBe('Bearer croma_live_abcdefghij1234');
    expect(req.request.body.page).toBe(1);
    req.flush({ data: pagina(1) });
    await fixture.whenStable();

    expect(sessionStorage.getItem('croma_api_key')).toBe('croma_live_abcdefghij1234');
    expect(html.textContent).toContain('croma_live_…1234');
    expect(html.textContent).not.toContain('croma_live_abcdefghij1234');

    const olvidar = [...html.querySelectorAll('button')].find((b) => b.textContent?.includes('Cambiar llave'))!;
    olvidar.click();
    await fixture.whenStable();
    expect(sessionStorage.getItem('croma_api_key')).toBeNull();
    expect(html.querySelector('input[aria-label="CROMA_API_KEY"]')).not.toBeNull();
  });

  it('muestra un mensaje claro cuando la llave es inválida', async () => {
    const fixture = TestBed.createComponent(EmpresasPage);
    http.expectOne(URL).flush(
      { error: { type: 'authentication_error', code: 'invalid_api_key', message: 'x' } },
      { status: 401, statusText: 'Unauthorized' },
    );
    await fixture.whenStable();

    const alerta = (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]');
    expect(alerta?.textContent).toContain('CROMA_API_KEY');
  });

  it('muestra el código real de Croma cuando la llave es personal', async () => {
    const fixture = TestBed.createComponent(EmpresasPage);
    http.expectOne(URL).flush(
      {
        error: {
          type: 'authentication_error',
          code: 'personal_api_key_not_allowed',
          message: 'Personal API keys are not allowed. Use an organization key.',
        },
      },
      { status: 401, statusText: 'Unauthorized' },
    );
    await fixture.whenStable();

    const alerta = (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]');
    expect(alerta?.textContent).toContain('llave es personal');
    expect(alerta?.textContent).toContain('personal_api_key_not_allowed');
  });
});

describe('normalizarLlave', () => {
  it.each([
    ['croma_live_abc123', 'croma_live_abc123'],
    ['  croma_live_abc123\n', 'croma_live_abc123'],
    ['Bearer croma_live_abc123', 'croma_live_abc123'],
    ['Authorization: Bearer croma_live_abc123', 'croma_live_abc123'],
    ['CROMA_API_KEY=croma_live_abc123', 'croma_live_abc123'],
    ['"croma_live_abc123"', 'croma_live_abc123'],
    ['croma_live_abc 123', 'croma_live_abc123'],
  ])('%j → %j', (entrada, esperado) => {
    expect(normalizarLlave(entrada)).toBe(esperado);
  });
});