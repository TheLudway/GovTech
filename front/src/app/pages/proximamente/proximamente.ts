import { Component, computed, input } from '@angular/core';
import { PERFILES } from '../../auth/perfiles';
import { ItemMenu } from '../../layout/menu';

/** Página de un módulo aún en construcción: explica qué hará y qué validará. */
@Component({
  selector: 'app-proximamente',
  template: `
    <section class="card proximamente">
      <div class="card-body p-4 p-lg-5">
        <div class="d-flex flex-wrap align-items-center gap-3 mb-3">
          <span class="tarjeta-modulo-icono tarjeta-modulo-icono-lg"><i class="bi {{ item().icono }}"></i></span>
          <div>
            <span class="badge rounded-pill bg-warning-subtle text-warning-emphasis mb-1">
              <i class="bi bi-tools"></i> En construcción
            </span>
            <h2 class="h4 mb-0">{{ item().titulo }}</h2>
          </div>
          @if (item().pieza) {
            <span class="badge rounded-pill bg-primary-subtle text-primary-emphasis ms-auto">
              Pieza {{ item().pieza }} del reto
            </span>
          }
        </div>

        <p class="lead">{{ item().descripcion }}</p>

        <div class="row g-4 mt-1">
          @if (item().validaciones?.length) {
            <div class="col-12 col-lg-7">
              <h3 class="titulo-seccion">Validaciones previstas</h3>
              <ul class="lista-validaciones">
                @for (v of item().validaciones; track v) {
                  <li><i class="bi bi-check2-circle"></i> {{ v }}</li>
                }
              </ul>
            </div>
          }
          <div class="col-12 col-lg-5">
            <h3 class="titulo-seccion">Perfiles con acceso</h3>
            <div class="d-flex flex-wrap gap-2 mb-4">
              @for (p of perfiles(); track p.nombre) {
                <span class="badge rounded-pill text-bg-light border"><i class="bi {{ p.icono }}"></i> {{ p.nombre }}</span>
              }
            </div>
            @if (item().fuente) {
              <h3 class="titulo-seccion">Fuente de datos</h3>
              <p class="mb-0"><i class="bi bi-database"></i> {{ item().fuente }}</p>
            }
          </div>
        </div>
      </div>
    </section>
  `,
})
export class ProximamentePage {
  /** Llega desde la propiedad `data.item` de la ruta. */
  readonly item = input.required<ItemMenu>();
  protected readonly perfiles = computed(() => this.item().perfiles.map((p) => PERFILES[p]));
}
