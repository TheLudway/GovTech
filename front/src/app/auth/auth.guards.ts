import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { ItemMenu } from '../layout/menu';
import { AuthService } from './auth.service';

/** Exige sesión iniciada. */
export const sesionGuard: CanActivateFn = () =>
  inject(AuthService).usuario() ? true : inject(Router).parseUrl('/login');

/** La pantalla de ingreso solo es para quien no tiene sesión. */
export const invitadoGuard: CanActivateFn = () =>
  inject(AuthService).usuario() ? inject(Router).parseUrl('/panel') : true;

/** Solo deja entrar a los perfiles que el ítem del menú permite. */
export const perfilGuard: CanActivateFn = (route) => {
  const item = route.data['item'] as ItemMenu | undefined;
  const perfil = inject(AuthService).usuario()?.perfil;
  if (!item || (perfil && item.perfiles.includes(perfil))) return true;
  return inject(Router).parseUrl('/panel');
};
