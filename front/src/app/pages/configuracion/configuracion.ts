import { Component, computed, inject } from '@angular/core';
import { AuthService } from '../../auth/auth.service';
import { PERFILES } from '../../auth/perfiles';
import { CromaKeyCard } from '../../croma/croma-key-card';

@Component({
  selector: 'app-configuracion',
  imports: [CromaKeyCard],
  template: `
    <div class="row g-4">
      <div class="col-12 col-xl-7">
        <app-croma-key-card></app-croma-key-card>
      </div>
      <div class="col-12 col-xl-5">
        @if (auth.usuario(); as u) {
          <section class="card">
            <div class="card-body">
              <div class="d-flex align-items-center gap-2 mb-3">
                <i class="bi bi-person-badge text-primary"></i>
                <h2 class="h6 mb-0">Sesión</h2>
              </div>
              <dl class="row mb-0 small">
                <dt class="col-4">Nombre</dt>
                <dd class="col-8">{{ u.nombre }}</dd>
                <dt class="col-4">Correo</dt>
                <dd class="col-8">{{ u.correo }}</dd>
                <dt class="col-4">Organización</dt>
                <dd class="col-8">{{ u.organizacion }}</dd>
                <dt class="col-4">Perfil</dt>
                <dd class="col-8"><i class="bi {{ perfil()?.icono }}"></i> {{ perfil()?.nombre }}</dd>
              </dl>
            </div>
          </section>
        }
      </div>
    </div>
  `,
})
export class ConfiguracionPage {
  protected readonly auth = inject(AuthService);
  protected readonly perfil = computed(() => {
    const u = this.auth.usuario();
    return u ? PERFILES[u.perfil] : null;
  });
}
