import { Type } from '@angular/core';
import { Route, Routes } from '@angular/router';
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
const PAGINAS: Record<string, Type<unknown>> = {
  panel: PanelPage,
  empresas: EmpresasPage,
  configuracion: ConfiguracionPage,
  rubros: RubrosPage,
  'catalogo-rubros': CatalogoPage,
  bitacora: BitacoraPage,
  facturas: FacturasPage,
};

/** Módulos que se cargan al abrirlos, para no crecer el paquete inicial. */
const PAGINAS_DIFERIDAS: Record<string, () => Promise<Type<unknown>>> = {
  procesos: () => import('./procesos/procesos.page').then((m) => m.ProcesosPage),
  proveedores: () => import('./proveedores/proveedores.page').then((m) => m.ProveedoresPage),
  revision: () => import('./proveedores/revision.page').then((m) => m.RevisionPage),
  cuadre: () => import('./cuadre/cuadre.page').then((m) => m.CuadrePage),
};

function pagina(ruta: string): Pick<Route, 'component' | 'loadComponent'> {
  const diferida = PAGINAS_DIFERIDAS[ruta];
  return diferida ? { loadComponent: diferida } : { component: PAGINAS[ruta] ?? ProximamentePage };
}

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
        ...pagina(item.ruta),
        canActivate: [perfilGuard],
        data: { item },
        title: `${item.titulo} · ${APP}`,
      })),
    ],
  },
  { path: '**', redirectTo: '' },
];
