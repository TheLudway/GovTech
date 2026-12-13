import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { DatosIniciales } from '../datos-iniciales';
import { CatalogoCard } from './catalogo-card';

/** Sección propia del catálogo global de rubros. Se asocian a cada emergencia desde Rubros y topes. */
@Component({
  selector: 'app-catalogo-rubros',
  imports: [CatalogoCard, RouterLink],
  template: `
    <div class="alert alert-demo d-flex align-items-start gap-2 mb-4" role="note">
      <i class="bi bi-info-circle"></i>
      <div>
        El catálogo es <strong>global</strong>: define qué rubros existen, sin porcentajes ni valores. Cada emergencia
        asocia los que necesita y les fija su porcentaje y tope en <a routerLink="/rubros">Rubros y topes</a>.
      </div>
    </div>
    <app-catalogo-card></app-catalogo-card>
  `,
})
export class CatalogoPage {
  constructor() {
    void inject(DatosIniciales).cargar();
  }
}
