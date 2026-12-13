import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { CromaKeyService } from './croma-key.service';
import { CROMA_BASE } from './empresas.service';

/** Agrega la llave ingresada en la interfaz solo a las peticiones hacia Croma. */
export const cromaAuthInterceptor: HttpInterceptorFn = (req, next) => {
  const key = inject(CromaKeyService).key();
  if (!key || !req.url.startsWith(`${CROMA_BASE}/`)) {
    return next(req);
  }
  return next(req.clone({ setHeaders: { Authorization: `Bearer ${key}` } }));
};
