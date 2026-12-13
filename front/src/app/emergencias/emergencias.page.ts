import { DatePipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { NIVELES } from './buscador-emergencias';
import { Emergencia, TIPOS_ACTO, TIPOS_EMERGENCIA } from './emergencias.domain';
import { EmergenciasStore } from './emergencias.store';

/** Consulta de las emergencias de trabajo. El buscador y la vinculación están en Rubros y topes. */
@Component({
  selector: 'app-emergencias',
  imports: [DatePipe, RouterLink],
  templateUrl: './emergencias.page.html',
})
export class EmergenciasPage {
  protected readonly store = inject(EmergenciasStore);
  private readonly router = inject(Router);

  protected readonly TIPOS_EMERGENCIA = TIPOS_EMERGENCIA;
  protected readonly TIPOS_ACTO = TIPOS_ACTO;
  protected readonly NIVELES = NIVELES;

  protected irARubros(e: Emergencia): void {
    this.store.seleccionar(e.id);
    void this.router.navigateByUrl('/rubros');
  }
}
