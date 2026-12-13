import { provideHttpClient, withFetch, withInterceptors } from '@angular/common/http';
import { ApplicationConfig, inject, provideAppInitializer, provideBrowserGlobalErrorListeners } from '@angular/core';
import { provideRouter, withComponentInputBinding } from '@angular/router';
import { routes } from './app.routes';
import { cromaAuthInterceptor } from './croma/croma-auth.interceptor';
import { DatosIniciales } from './datos-iniciales';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideRouter(routes, withComponentInputBinding()),
    provideHttpClient(withFetch(), withInterceptors([cromaAuthInterceptor])),
    provideAppInitializer(() => inject(DatosIniciales).cargar()),
  ],
};
