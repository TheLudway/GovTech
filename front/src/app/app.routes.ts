import { Routes } from '@angular/router';
import { invitadoGuard, perfilGuard, sesionGuard } from './auth/auth.guards';
import { BitacoraPage } from './bitacora/bitacora.page';
import { FacturasPage } from './facturas/facturas.page';
import { ITEMS_MENU } from './layout/menu';
import { Shell } from './layout/shell';
import { ConfiguracionPage } from './pages/configuracion/configuracion';
import { EmpresasPage } from './pages/empresas/empresas';
import { LoginPage } from './pages/login/login';
import { PanelPage } from './pages/panel/panel';
import { ProximamentePage } from './pages/proximamente/proximamente';
import { CatalogoPage } from './rubros/catalogo.page';
import { RubrosPage } from './rubros/rubros.page';

const APP = 'Control Previo';

/** Módulos ya construidos. El resto del menú muestra ProximamentePage. */
const PAGINAS = {
  panel: PanelPage,
  empresas: EmpresasPage,
  configuracion: ConfiguracionPage,
  rubros: RubrosPage,
  'catalogo-rubros': CatalogoPage,
  bitacora: BitacoraPage,
  facturas: FacturasPage,
} as const;

export const routes: Routes = [
  { path: 'login', component: LoginPage, canActivate: [invitadoGuard], title: `Ingresar · ${APP}` },
  {
    path: '',
    component: Shell,
    canActivate: [sesionGuard],
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'panel' },
      ...ITEMS_MENU.map((item) => ({
        path: item.ruta,
        component: PAGINAS[item.ruta as keyof typeof PAGINAS] ?? ProximamentePage,
        canActivate: [perfilGuard],
        data: { item },
        title: `${item.titulo} · ${APP}`,
      })),
    ],
  },
  { path: '**', redirectTo: '' },
];
