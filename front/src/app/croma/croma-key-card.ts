import { Component, computed, inject, output, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { CromaKeyService, pareceLlaveCroma } from './croma-key.service';

/** Tarjeta para ingresar, ver enmascarada o cambiar la CROMA_API_KEY. */
@Component({
  selector: 'app-croma-key-card',
  imports: [ReactiveFormsModule],
  template: `
    <section class="card mb-4">
      <div class="card-body">
        <div class="d-flex align-items-center gap-2 mb-2">
          <i class="bi bi-key text-primary"></i>
          <h2 class="h6 mb-0">CROMA_API_KEY</h2>
        </div>

        @if (enmascarada(); as mascara) {
          <div class="d-flex flex-wrap align-items-center gap-2">
            <span class="badge rounded-pill bg-success-subtle text-success-emphasis">
              <i class="bi bi-check2-circle"></i> Llave configurada
            </span>
            <code>{{ mascara }}</code>
            <button type="button" class="btn btn-outline-danger btn-sm ms-auto" (click)="cambiar()">
              Cambiar llave
            </button>
          </div>
        } @else {
          <form class="row g-2 align-items-center" [formGroup]="form" (ngSubmit)="guardar()">
            <div class="col-12 col-md">
              <div class="input-group">
                <input
                  class="form-control font-monospace"
                  [type]="mostrar() ? 'text' : 'password'"
                  formControlName="key"
                  placeholder="croma_live_..."
                  autocomplete="off"
                  spellcheck="false"
                  aria-label="CROMA_API_KEY"
                />
                <button type="button" class="btn btn-outline-secondary" (click)="mostrar.set(!mostrar())">
                  <i class="bi" [class.bi-eye]="!mostrar()" [class.bi-eye-slash]="mostrar()"></i>
                  {{ mostrar() ? 'Ocultar' : 'Mostrar' }}
                </button>
              </div>
            </div>
            <div class="col-12 col-md-auto">
              <button type="submit" class="btn btn-primary w-100" [disabled]="!form.controls.key.value.trim()">
                Usar llave
              </button>
            </div>
          </form>
          @if (formatoDudoso()) {
            <p class="form-text text-warning-emphasis mb-0 mt-2">
              No parece una llave de Croma. Debe empezar por <code>croma_live_</code> o <code>croma_test_</code>.
            </p>
          }
          <p class="form-text mb-0 mt-2">
            Se guarda solo en esta pestaña (sessionStorage) y se borra al cerrarla o al cerrar sesión. Si la
            dejas vacía se usa la de <code>front/.env</code>, si existe.
          </p>
        }
      </div>
    </section>
  `,
})
export class CromaKeyCard {
  private readonly llave = inject(CromaKeyService);

  /** Se emite al guardar una llave nueva. */
  readonly guardada = output<void>();
  /** Se emite al borrar la llave para cambiarla. */
  readonly olvidada = output<void>();

  protected readonly form = inject(FormBuilder).nonNullable.group({ key: '' });
  protected readonly mostrar = signal(false);
  protected readonly enmascarada = computed(() => {
    const k = this.llave.key();
    return k ? `${k.slice(0, 11)}…${k.slice(-4)}` : null;
  });

  protected formatoDudoso(): boolean {
    const v = this.form.controls.key.value;
    return v.trim() !== '' && !pareceLlaveCroma(v);
  }

  protected guardar(): void {
    this.llave.guardar(this.form.controls.key.value);
    this.form.reset();
    this.mostrar.set(false);
    this.guardada.emit();
  }

  protected cambiar(): void {
    this.llave.olvidar();
    this.olvidada.emit();
  }
}
